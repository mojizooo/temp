from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from react_agent.utils import new_id, utc_now


class CaseStatus(str, Enum):
    CREATED = "created"
    AWAITING_USER_DATA = "awaiting_user_data"
    ANALYZING = "analyzing"
    NEEDS_MORE_DATA = "needs_more_data"
    FINALIZED = "finalized"


class CasePhase(str, Enum):
    CASE_CREATED = "case_created"
    NEEDS_EXPERIMENT_PLAN = "needs_experiment_plan"
    AWAITING_USER_DATA = "awaiting_user_data"
    DATA_RECEIVED = "data_received"
    READY_FOR_MODELING = "ready_for_modeling"
    FORMULA_CANDIDATES_READY = "formula_candidates_ready"
    FINALIZED = "finalized"


@dataclass(slots=True)
class Case:
    case_id: str
    target_cie: tuple[float, float]
    dyes: list[str]
    status: CaseStatus = CaseStatus.CREATED
    knowledge_refs: list[str] = field(default_factory=list)
    user_knowledge: str | None = None
    created_at: str = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        x, y = self.target_cie
        if not (0 <= x <= 1 and 0 <= y <= 1 and x + y <= 1.2):
            raise ValueError("target CIE xy must be in a plausible 0..1 range")
        cleaned = [dye.strip() for dye in self.dyes if dye.strip()]
        if not cleaned:
            raise ValueError("at least one dye is required")
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("dye ids must be unique")
        self.dyes = cleaned
        if isinstance(self.status, str):
            self.status = CaseStatus(self.status)

    @classmethod
    def create(
        cls,
        target_cie: tuple[float, float],
        dyes: list[str],
        user_knowledge: str | None = None,
        knowledge_refs: list[str] | None = None,
        case_id: str | None = None,
    ) -> "Case":
        return cls(
            case_id=case_id or new_id("case"),
            target_cie=target_cie,
            dyes=dyes,
            user_knowledge=user_knowledge,
            knowledge_refs=knowledge_refs or [],
        )

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "Case":
        return cls(
            case_id=payload["case_id"],
            target_cie=tuple(payload["target_cie"]),  # type: ignore[arg-type]
            dyes=list(payload["dyes"]),
            status=payload.get("status", CaseStatus.CREATED),
            knowledge_refs=list(payload.get("knowledge_refs", [])),
            user_knowledge=payload.get("user_knowledge"),
            created_at=payload.get("created_at", utc_now()),
        )


@dataclass(slots=True)
class CaseBlackboard:
    case: Case
    phase: CasePhase = CasePhase.CASE_CREATED
    slots: dict[str, Any] = field(default_factory=dict)
    proposals: list[dict[str, Any]] = field(default_factory=list)
    critiques: list[dict[str, Any]] = field(default_factory=list)
    decisions: list[dict[str, Any]] = field(default_factory=list)
    artifacts: list[dict[str, Any]] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)
    snapshot_hash: str | None = None

    def __post_init__(self) -> None:
        if isinstance(self.phase, str):
            self.phase = CasePhase(self.phase)

    @classmethod
    def empty(cls, case: Case) -> "CaseBlackboard":
        return cls(case=case)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "CaseBlackboard":
        return cls(
            case=Case.from_dict(payload["case"]),
            phase=payload.get("phase", CasePhase.CASE_CREATED),
            slots=dict(payload.get("slots", {})),
            proposals=list(payload.get("proposals", [])),
            critiques=list(payload.get("critiques", [])),
            decisions=list(payload.get("decisions", [])),
            artifacts=list(payload.get("artifacts", [])),
            metrics=dict(payload.get("metrics", {})),
            snapshot_hash=payload.get("snapshot_hash"),
        )
