from __future__ import annotations

import math
from itertools import product
from pathlib import Path
from typing import Iterable

from react_agent.app.settings import AppSettings
from react_agent.blackboard.store import EventStore
from react_agent.schemas import ArtifactKind, EventType, FormulaCandidate
from react_agent.tools.artifact_tool import ArtifactTool
from react_agent.tools.spectrum import SpectrumDataset, cie_from_spectrum, data_quality_score, load_standard_spectrum, mix_spectrum
from react_agent.utils import to_plain, write_json


def compositions(n: int, step: float = 0.1) -> Iterable[list[float]]:
    units = round(1.0 / step)
    if n == 1:
        yield [1.0]
        return
    for values in product(range(units + 1), repeat=n - 1):
        used = sum(values)
        if used <= units:
            yield [value / units for value in values] + [(units - used) / units]


class FormulaOptimizer:
    def __init__(self, settings: AppSettings, events: EventStore):
        self.settings = settings
        self.events = events
        self.artifacts = ArtifactTool(settings, events)

    def recommend(self, case_id: str, top_k: int | None = None) -> list[FormulaCandidate]:
        top_k = top_k or self.settings.formula_top_k
        board = self.events.replay(case_id)
        normalized = self._latest_normalized_path(case_id)
        dataset = load_standard_spectrum(normalized)
        quality_score, quality_warnings = data_quality_score(dataset, board.case.dyes, self.settings.default_wavelength_range_nm)
        missing = [dye for dye in board.case.dyes if dye not in dataset.dyes]
        if missing:
            raise ValueError(f"normalized data missing dyes: {', '.join(missing)}")
        candidates = self._search(board.case.dyes, board.case.target_cie, dataset, top_k, quality_score)
        candidates = self._least_squares_refine(board.case.dyes, board.case.target_cie, dataset, candidates, quality_score, top_k)

        root = self.settings.cases_dir / case_id / "artifacts"
        output_path = root / "outputs" / "formula_candidates.json"
        report_path = root / "reports" / "formula_report.md"
        write_json(
            output_path,
            {
                "data_quality_score": quality_score,
                "quality_warnings": quality_warnings,
                "candidates": [to_plain(candidate) for candidate in candidates],
            },
        )
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(self._render_report(candidates, quality_score, quality_warnings), encoding="utf-8")
        output_artifact = self.artifacts.register_existing(case_id, output_path, ArtifactKind.OUTPUT)
        report_artifact = self.artifacts.register_existing(case_id, report_path, ArtifactKind.REPORT)
        for candidate in candidates:
            candidate.evidence_artifact_ids.extend([output_artifact.artifact_id, report_artifact.artifact_id])
        self.events.append_type(
            case_id,
            EventType.FORMULA_RECOMMENDED,
            {
                "candidates": [to_plain(candidate) for candidate in candidates],
                "error_metrics": {"best_error": candidates[0].target_cie_error if candidates else None, "data_quality_score": quality_score},
                "quality_warnings": quality_warnings,
            },
            actor="mixture_optimizer",
        )
        return candidates

    def _latest_normalized_path(self, case_id: str) -> Path:
        board = self.events.replay(case_id)
        artifacts = [item for item in board.artifacts if item["kind"] == ArtifactKind.NORMALIZED_DATA.value]
        if not artifacts:
            raise ValueError("no normalized data artifact found")
        return self.settings.cases_dir / case_id / "artifacts" / artifacts[-1]["path"]

    def _search(
        self,
        dyes: list[str],
        target: tuple[float, float],
        dataset: SpectrumDataset,
        top_k: int,
        quality_score: float,
    ) -> list[FormulaCandidate]:
        scored: list[FormulaCandidate] = []
        step = 0.05 if len(dyes) <= 3 else 0.1
        max_total_concentration = max(dataset.max_concentration_by_dye.values() or [1.0])
        for ratios in compositions(len(dyes), step=step):
            if all(value == 0 for value in ratios):
                continue
            concentrations = {
                dye: round(max_total_concentration * ratio, 6)
                for dye, ratio in zip(dyes, ratios)
            }
            predicted = cie_from_spectrum(mix_spectrum(dataset, concentrations))
            error = math.dist(predicted, target)
            scored.append(self._candidate(dyes, ratios, concentrations, predicted, target, error, quality_score, "grid_search", {"grid_step": step}))
        return sorted(scored, key=lambda candidate: candidate.target_cie_error)[:top_k]

    def _least_squares_refine(
        self,
        dyes: list[str],
        target: tuple[float, float],
        dataset: SpectrumDataset,
        seeds: list[FormulaCandidate],
        quality_score: float,
        top_k: int,
    ) -> list[FormulaCandidate]:
        try:
            import numpy as np  # type: ignore
            from scipy.optimize import minimize  # type: ignore
        except Exception:
            return seeds

        refined: list[FormulaCandidate] = list(seeds)
        max_total = max(dataset.max_concentration_by_dye.values() or [1.0])

        def objective(values):
            values = np.clip(np.asarray(values, dtype=float), 0, max_total)
            concentrations = {dye: float(value) for dye, value in zip(dyes, values)}
            predicted = cie_from_spectrum(mix_spectrum(dataset, concentrations))
            ratio_sum = float(np.sum(values))
            penalty = 0.0 if ratio_sum > 0 else 1.0
            return math.dist(predicted, target) + penalty

        for seed in seeds[: min(3, len(seeds))]:
            x0 = [seed.dye_concentrations_mg_ml[dye] for dye in dyes]
            result = minimize(objective, x0=x0, bounds=[(0.0, max_total) for _ in dyes], method="L-BFGS-B")
            values = [float(max(0.0, value)) for value in result.x]
            total = sum(values) or 1.0
            ratios = [value / total for value in values]
            concentrations = {dye: round(value, 6) for dye, value in zip(dyes, values)}
            predicted = cie_from_spectrum(mix_spectrum(dataset, concentrations))
            error = math.dist(predicted, target)
            refined.append(
                self._candidate(
                    dyes,
                    ratios,
                    concentrations,
                    predicted,
                    target,
                    error,
                    quality_score,
                    "least_squares_refinement",
                    {"seed_candidate_id": seed.candidate_id, "success": bool(result.success), "fun": float(result.fun)},
                )
            )
        unique: dict[tuple[tuple[str, float], ...], FormulaCandidate] = {}
        for candidate in sorted(refined, key=lambda item: item.target_cie_error):
            key = tuple(sorted((dye, round(value, 3)) for dye, value in candidate.dye_concentrations_mg_ml.items()))
            unique.setdefault(key, candidate)
        return list(unique.values())[:top_k]

    def _candidate(
        self,
        dyes: list[str],
        ratios: list[float],
        concentrations: dict[str, float],
        predicted: tuple[float, float],
        target: tuple[float, float],
        error: float,
        quality_score: float,
        model_name: str,
        model_params: dict,
    ) -> FormulaCandidate:
        confidence = max(0.03, min(0.98, (1.0 - error * 4.0) * (0.65 + 0.35 * quality_score)))
        ratio_map = {dye: round(ratio, 4) for dye, ratio in zip(dyes, ratios)}
        needs_validation = error > self.settings.formula_acceptance_error or quality_score < 0.75
        return FormulaCandidate(
            dye_concentrations_mg_ml={dye: round(concentrations.get(dye, 0.0), 6) for dye in dyes},
            mixing_ratio=ratio_map,
            predicted_cie_xy=(round(predicted[0], 5), round(predicted[1], 5)),
            target_cie_xy=target,
            target_cie_error=round(error, 6),
            confidence=round(confidence, 4),
            model_name=model_name,
            model_params=model_params,
            evidence_artifact_ids=[],
            recommended_validation_experiment={
                "type": "mix_candidate_validation" if needs_validation else "confirmatory_validation",
                "priority": "high" if needs_validation else "normal",
                "measure": "UV/Vis spectrum and CIE xy under the requested polarization condition",
            },
        )

    @staticmethod
    def _render_report(candidates: list[FormulaCandidate], quality_score: float, warnings: list[str]) -> str:
        lines = [
            "# Formula Recommendation",
            "",
            f"- Data quality score: {quality_score:.3f}",
        ]
        for warning in warnings:
            lines.append(f"- Warning: {warning}")
        lines.extend(
            [
                "",
                "| Rank | Ratio | Concentrations mg/ml | Predicted xy | Error | Confidence | Model |",
                "|---:|---|---|---|---:|---:|---|",
            ]
        )
        for index, candidate in enumerate(candidates, start=1):
            lines.append(
                f"| {index} | {candidate.mixing_ratio} | {candidate.dye_concentrations_mg_ml} | "
                f"{candidate.predicted_cie_xy} | {candidate.target_cie_error:.6f} | {candidate.confidence:.3f} | {candidate.model_name} |"
            )
        return "\n".join(lines) + "\n"
