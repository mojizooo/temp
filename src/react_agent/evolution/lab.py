from __future__ import annotations

from react_agent.app.settings import AppSettings
from react_agent.blackboard.store import EventStore
from react_agent.genome.loader import GenomeStore
from react_agent.memory.observatory import MemoryObservatory
from react_agent.memory.store import MemoryStore
from react_agent.schemas import EventType, GenomeMutation, MemoryRecord, ReplayScore
from react_agent.utils import to_plain


class EvolutionLab:
    def __init__(self, settings: AppSettings, events: EventStore):
        self.settings = settings
        self.events = events
        self.genomes = GenomeStore(settings)
        self.observatory = MemoryObservatory(settings, events)
        self.memory = MemoryStore(settings, events)

    def propose_mutation(self) -> GenomeMutation:
        base = self.genomes.load_current()
        signals = self.observatory.evolution_signals()
        strongest = sorted(signals, key=lambda item: {"high": 3, "medium": 2, "low": 1}.get(item.severity, 1), reverse=True)[0]
        diff: dict = {"memory": {"retrieval_top_k": max(8, int(base.memory.get("retrieval_top_k", 8)))}}
        target_area = "memory"
        benefit = strongest.recommendation
        if strongest.trigger == "schema_error_rate":
            target_area = "skills"
            diff = {
                "skills": {
                    "experiment_matrix": {
                        "required_column_checklist_emphasis": True,
                        "user_template_version": "strict_csv_v2",
                    }
                }
            }
        elif strongest.trigger == "avg_formula_error":
            target_area = "tools"
            diff = {
                "tools": {"mixture_optimizer": {"top_k": 8}},
                "skills": {"experiment_matrix": {"default_wavelength_step_nm": 10}},
            }
        mutation = GenomeMutation(
            base_version=base.version,
            target_area=target_area,  # type: ignore[arg-type]
            diff=diff,
            evidence_refs=[signal.signal_id for signal in signals],
            expected_benefit=benefit,
            risk_level="low",
            replay_case_ids=self.observatory.case_ids(),
        )
        for case_id in mutation.replay_case_ids[:1]:
            self.events.append_type(case_id, EventType.GENOME_MUTATION_PROPOSED, {"mutation": to_plain(mutation)}, actor="evolution_lab")
        self.memory.write(
            MemoryRecord(
                memory_type="evolution",
                case_id=mutation.replay_case_ids[0] if mutation.replay_case_ids else None,
                title=f"Genome mutation {mutation.mutation_id}",
                summary=mutation.expected_benefit,
                content={"mutation": to_plain(mutation), "signals": [to_plain(signal) for signal in signals]},
                tags=["evolution", mutation.target_area],
                evidence_refs=mutation.evidence_refs,
                quality_score=0.75,
            )
        )
        return mutation

    def propose_mutations(self) -> list[GenomeMutation]:
        base = self.genomes.load_current()
        signals = self.observatory.evolution_signals()
        mutations = [self.propose_mutation()]
        triggers = {signal.trigger for signal in signals}
        case_ids = self.observatory.case_ids()
        if "sandbox_failure_rate" in triggers:
            mutations.append(
                GenomeMutation(
                    base_version=base.version,
                    target_area="tools",
                    diff={"tools": {"sandbox_runner": {"prefer_stable_parser_template": True, "timeout_seconds": 15}}},
                    evidence_refs=[signal.signal_id for signal in signals if signal.trigger == "sandbox_failure_rate"],
                    expected_benefit="Reduce sandbox script failures by using a stricter stable parser template.",
                    risk_level="low",
                    replay_case_ids=case_ids,
                )
            )
        if "avg_formula_error" in triggers:
            mutations.append(
                GenomeMutation(
                    base_version=base.version,
                    target_area="tools",
                    diff={"tools": {"mixture_optimizer": {"algorithm_priority": ["least_squares", "grid_search"], "top_k": 10}}},
                    evidence_refs=[signal.signal_id for signal in signals if signal.trigger == "avg_formula_error"],
                    expected_benefit="Prioritize least-squares refinement for lower CIE error.",
                    risk_level="low",
                    replay_case_ids=case_ids,
                )
            )
        unique: dict[str, GenomeMutation] = {}
        for mutation in mutations:
            unique[mutation.mutation_id] = mutation
        return list(unique.values())[: int(base.evolution.get("mutation_batch_size", 3))]

    def replay_score(self, mutation: GenomeMutation) -> ReplayScore:
        metrics = self.observatory.metrics()
        base = 0.55
        base += 0.15 if metrics["schema_error_rate"] == 0 else 0.05
        base += 0.15 if metrics["sandbox_failure_rate"] == 0 else 0.0
        base += 0.15 if metrics["avg_formula_error"] <= 0.08 else 0.05
        if mutation.target_area in {"skills", "tools"}:
            base += 0.05
        score = min(0.98, base)
        return ReplayScore(
            genome_version=f"{mutation.base_version}+candidate",
            score=round(score, 4),
            metrics={
                "task_success_score": metrics["case_success_rate"],
                "schema_error_reduction": 1.0 - metrics["schema_error_rate"],
                "sandbox_success_rate": 1.0 - metrics["sandbox_failure_rate"],
                "formula_error_improvement": max(0.0, 1.0 - metrics["avg_formula_error"] * 10.0),
            },
            passed=score >= 0.82,
        )

    def evolve(self) -> tuple[GenomeMutation, ReplayScore, str]:
        base = self.genomes.load_current()
        self.observatory.write_dashboard()
        candidates = self.propose_mutations()
        scored = [(mutation, self.replay_score(mutation)) for mutation in candidates]
        mutation, score = sorted(scored, key=lambda item: item[1].score, reverse=True)[0]
        candidate_version = f"{base.version}.candidate.{mutation.mutation_id[-6:]}"
        candidate = self.genomes.apply_mutation(base, mutation, candidate_version)
        self.genomes.write_version(candidate)
        self._write_evolution_report(base.version, candidate_version, scored, mutation, score)
        promoted_version = ""
        threshold = float(base.evolution.get("auto_promote_threshold", 0.82))
        if self.settings.evolution_auto_promote and score.passed and score.score >= threshold and mutation.risk_level != "high":
            self.genomes.mark_previous(base.version)
            self.genomes.promote(candidate_version)
            promoted_version = candidate_version
            for case_id in mutation.replay_case_ids[:1]:
                self.events.append_type(
                    case_id,
                    EventType.GENOME_PROMOTED,
                    {"old_version": base.version, "new_version": candidate_version, "score": score.score},
                    actor="evolution_lab",
                )
        return mutation, score, promoted_version

    def _write_evolution_report(
        self,
        base_version: str,
        candidate_version: str,
        scored: list[tuple[GenomeMutation, ReplayScore]],
        selected: GenomeMutation,
        selected_score: ReplayScore,
    ) -> None:
        if not self.settings.evolution_report_dir:
            return
        payload = {
            "base_version": base_version,
            "candidate_version": candidate_version,
            "selected_mutation": to_plain(selected),
            "selected_score": to_plain(selected_score),
            "all_candidates": [{"mutation": to_plain(mutation), "score": to_plain(score)} for mutation, score in scored],
            "observatory_metrics": self.observatory.metrics(),
        }
        from react_agent.utils import write_json

        write_json(self.settings.evolution_report_dir / f"evolution_{candidate_version}.json", payload)
