from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from react_agent.utils import new_id, utc_now


MemoryType = Literal["episodic", "semantic", "procedural", "reflective", "evolution"]


@dataclass(slots=True)
class MemoryRecord:
    memory_type: MemoryType
    case_id: str | None
    title: str
    summary: str
    content: dict[str, Any]
    tags: list[str]
    evidence_refs: list[str]
    quality_score: float
    memory_id: str = field(default_factory=lambda: new_id("mem"))
    created_at: str = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        if not 0 <= self.quality_score <= 1:
            raise ValueError("memory quality_score must be between 0 and 1")

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "MemoryRecord":
        return cls(
            memory_type=payload["memory_type"],
            case_id=payload.get("case_id"),
            title=payload["title"],
            summary=payload["summary"],
            content=dict(payload.get("content", {})),
            tags=list(payload.get("tags", [])),
            evidence_refs=list(payload.get("evidence_refs", [])),
            quality_score=float(payload.get("quality_score", 0.5)),
            memory_id=payload.get("memory_id", new_id("mem")),
            created_at=payload.get("created_at", utc_now()),
        )


@dataclass(slots=True)
class EvolutionSignal:
    signal_id: str
    trigger: str
    recommendation: str
    severity: str
    metrics: dict[str, Any]
    evidence_refs: list[str] = field(default_factory=list)

    @classmethod
    def create(
        cls,
        trigger: str,
        recommendation: str,
        severity: str,
        metrics: dict[str, Any],
        evidence_refs: list[str] | None = None,
    ) -> "EvolutionSignal":
        return cls(new_id("sig"), trigger, recommendation, severity, metrics, evidence_refs or [])
