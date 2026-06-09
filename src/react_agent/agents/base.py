from __future__ import annotations

from dataclasses import dataclass

from react_agent.schemas import AgentProposal, CaseBlackboard, Critique


@dataclass(slots=True)
class BaseAgent:
    agent_id: str
    role: str

    def propose(self, board: CaseBlackboard) -> AgentProposal:
        raise NotImplementedError

    def critique(self, board: CaseBlackboard, target_ref: str) -> Critique:
        raise NotImplementedError
