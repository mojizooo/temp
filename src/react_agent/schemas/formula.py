from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from react_agent.utils import new_id


@dataclass(slots=True)
class FormulaCandidate:
    dye_concentrations_mg_ml: dict[str, float]
    mixing_ratio: dict[str, float]
    predicted_cie_xy: tuple[float, float]
    target_cie_xy: tuple[float, float]
    target_cie_error: float
    confidence: float
    model_name: str
    model_params: dict[str, Any]
    evidence_artifact_ids: list[str]
    candidate_id: str = field(default_factory=lambda: new_id("cand"))
    recommended_validation_experiment: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        if not 0 <= self.confidence <= 1:
            raise ValueError("candidate confidence must be between 0 and 1")

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "FormulaCandidate":
        return cls(
            dye_concentrations_mg_ml=dict(payload["dye_concentrations_mg_ml"]),
            mixing_ratio=dict(payload["mixing_ratio"]),
            predicted_cie_xy=tuple(payload["predicted_cie_xy"]),  # type: ignore[arg-type]
            target_cie_xy=tuple(payload["target_cie_xy"]),  # type: ignore[arg-type]
            target_cie_error=float(payload["target_cie_error"]),
            confidence=float(payload["confidence"]),
            model_name=payload["model_name"],
            model_params=dict(payload.get("model_params", {})),
            evidence_artifact_ids=list(payload.get("evidence_artifact_ids", [])),
            candidate_id=payload.get("candidate_id", new_id("cand")),
            recommended_validation_experiment=payload.get("recommended_validation_experiment"),
        )
