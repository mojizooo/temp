from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from react_agent.utils import new_id


ProposalType = Literal[
    "chemical_constraints",
    "experiment_plan",
    "data_schema",
    "modeling_plan",
    "formula_candidate",
    "memory_reflection",
    "genome_mutation",
]


@dataclass(slots=True)
class AgentProposal:
    case_id: str
    agent_id: str
    proposal_type: ProposalType
    content: dict[str, Any]
    confidence: float
    proposal_id: str = field(default_factory=lambda: new_id("prop"))
    evidence_refs: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    risks: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not 0 <= self.confidence <= 1:
            raise ValueError("proposal confidence must be between 0 and 1")

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "AgentProposal":
        return cls(
            case_id=payload["case_id"],
            agent_id=payload["agent_id"],
            proposal_type=payload["proposal_type"],
            content=dict(payload["content"]),
            confidence=float(payload["confidence"]),
            proposal_id=payload.get("proposal_id", new_id("prop")),
            evidence_refs=list(payload.get("evidence_refs", [])),
            assumptions=list(payload.get("assumptions", [])),
            risks=list(payload.get("risks", [])),
        )


@dataclass(slots=True)
class Critique:
    target_ref: str
    issues: list[dict[str, Any]]
    blocking: bool
    recommendation: Literal["accept", "revise", "reject"]
    critique_id: str = field(default_factory=lambda: new_id("crit"))

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "Critique":
        return cls(
            target_ref=payload["target_ref"],
            issues=list(payload.get("issues", [])),
            blocking=bool(payload.get("blocking", False)),
            recommendation=payload.get("recommendation", "accept"),
            critique_id=payload.get("critique_id", new_id("crit")),
        )


@dataclass(slots=True)
class CouncilDecision:
    phase: str
    selected_proposal_ids: list[str]
    rationale: str
    next_action: str
    decision_id: str = field(default_factory=lambda: new_id("dec"))
    user_visible_message: str | None = None

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "CouncilDecision":
        return cls(
            phase=payload["phase"],
            selected_proposal_ids=list(payload.get("selected_proposal_ids", [])),
            rationale=payload["rationale"],
            next_action=payload["next_action"],
            decision_id=payload.get("decision_id", new_id("dec")),
            user_visible_message=payload.get("user_visible_message"),
        )


@dataclass(slots=True)
class CouncilVote:
    voter_agent_id: str
    target_ref: str
    score: float
    rationale: str
    evidence_strength: float = 0.5
    experimental_cost: float = 0.5
    risk: float = 0.5
    historical_success: float = 0.5
    reproducibility: float = 0.5
    vote_id: str = field(default_factory=lambda: new_id("vote"))

    def __post_init__(self) -> None:
        for attr in ["score", "evidence_strength", "experimental_cost", "risk", "historical_success", "reproducibility"]:
            value = float(getattr(self, attr))
            if not 0 <= value <= 1:
                raise ValueError(f"{attr} must be between 0 and 1")

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "CouncilVote":
        return cls(
            voter_agent_id=payload["voter_agent_id"],
            target_ref=payload["target_ref"],
            score=float(payload["score"]),
            rationale=payload["rationale"],
            evidence_strength=float(payload.get("evidence_strength", 0.5)),
            experimental_cost=float(payload.get("experimental_cost", 0.5)),
            risk=float(payload.get("risk", 0.5)),
            historical_success=float(payload.get("historical_success", 0.5)),
            reproducibility=float(payload.get("reproducibility", 0.5)),
            vote_id=payload.get("vote_id", new_id("vote")),
        )
