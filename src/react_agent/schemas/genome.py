from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from react_agent.utils import new_id


@dataclass(slots=True)
class Genome:
    version: str
    agents: dict[str, Any]
    council: dict[str, Any]
    tools: dict[str, Any]
    skills: dict[str, Any]
    memory: dict[str, Any]
    evolution: dict[str, Any]

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "Genome":
        required = ["version", "agents", "council", "tools", "skills", "memory", "evolution"]
        missing = [key for key in required if key not in payload]
        if missing:
            raise ValueError(f"genome missing required keys: {', '.join(missing)}")
        return cls(
            version=str(payload["version"]),
            agents=dict(payload["agents"]),
            council=dict(payload["council"]),
            tools=dict(payload["tools"]),
            skills=dict(payload["skills"]),
            memory=dict(payload["memory"]),
            evolution=dict(payload["evolution"]),
        )


@dataclass(slots=True)
class GenomeMutation:
    base_version: str
    target_area: Literal["prompt", "tools", "skills", "memory", "council", "agents"]
    diff: dict[str, Any]
    evidence_refs: list[str]
    expected_benefit: str
    risk_level: Literal["low", "medium", "high"]
    replay_case_ids: list[str]
    mutation_id: str = field(default_factory=lambda: new_id("mut"))

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "GenomeMutation":
        return cls(
            base_version=payload["base_version"],
            target_area=payload["target_area"],
            diff=dict(payload.get("diff", {})),
            evidence_refs=list(payload.get("evidence_refs", [])),
            expected_benefit=payload.get("expected_benefit", ""),
            risk_level=payload.get("risk_level", "low"),
            replay_case_ids=list(payload.get("replay_case_ids", [])),
            mutation_id=payload.get("mutation_id", new_id("mut")),
        )


@dataclass(slots=True)
class ReplayScore:
    genome_version: str
    score: float
    metrics: dict[str, float]
    passed: bool
