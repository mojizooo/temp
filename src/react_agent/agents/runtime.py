from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from react_agent.app.settings import AppSettings
from react_agent.intake.prompt_hook import PromptHookInput, PromptPreHook
from react_agent.llm.client import LLMClient, LLMError
from react_agent.schemas import AgentProposal, CaseBlackboard, CouncilDecision, Critique
from react_agent.utils import new_id, to_plain


@dataclass(slots=True)
class AgentRuntimeResult:
    value: AgentProposal | Critique | CouncilDecision
    source: str
    llm_metadata: dict[str, Any]


class LLMAgentRuntime:
    def __init__(self, settings: AppSettings, prompts_root: Path | None = None):
        self.settings = settings
        self.prompts_root = prompts_root or Path(__file__).resolve().parent / "prompts"
        self.client = LLMClient(settings.llm)
        self.prompt_hook = PromptPreHook(settings)

    def proposal(
        self,
        agent_id: str,
        board: CaseBlackboard,
        meeting_type: str,
        proposal_type: str,
        prompt_template: str,
        context: dict[str, Any],
    ) -> AgentRuntimeResult:
        schema = {
            "proposal_type": proposal_type,
            "content": "object with concrete plan, constraints, or recommendation",
            "evidence_refs": ["artifact/memory/case ids"],
            "assumptions": ["explicit assumptions"],
            "risks": ["risks or failure modes"],
            "confidence": "0..1 number",
        }
        payload = self._call_or_fallback(agent_id, "proposal", prompt_template, board, meeting_type, schema, context)
        proposal = AgentProposal(
            case_id=board.case.case_id,
            agent_id=agent_id,
            proposal_type=proposal_type,  # type: ignore[arg-type]
            content=dict(payload.get("content", {})),
            evidence_refs=list(payload.get("evidence_refs", [])),
            assumptions=list(payload.get("assumptions", [])),
            risks=list(payload.get("risks", [])),
            confidence=float(payload.get("confidence", 0.55)),
        )
        return AgentRuntimeResult(proposal, payload.get("_source", "llm"), payload.get("_metadata", {}))

    def critique(
        self,
        agent_id: str,
        board: CaseBlackboard,
        meeting_type: str,
        target_ref: str,
        prompt_template: str,
        context: dict[str, Any],
    ) -> AgentRuntimeResult:
        schema = {
            "target_ref": target_ref,
            "issues": [{"severity": "low|medium|high", "message": "actionable issue"}],
            "blocking": "boolean",
            "recommendation": "accept|revise|reject",
        }
        payload = self._call_or_fallback(agent_id, "critique", prompt_template, board, meeting_type, schema, context)
        critique = Critique(
            target_ref=str(payload.get("target_ref", target_ref)),
            issues=list(payload.get("issues", [])),
            blocking=bool(payload.get("blocking", False)),
            recommendation=payload.get("recommendation", "accept"),
        )
        return AgentRuntimeResult(critique, payload.get("_source", "llm"), payload.get("_metadata", {}))

    def decision(
        self,
        board: CaseBlackboard,
        meeting_type: str,
        selected_refs: list[str],
        prompt_template: str,
        context: dict[str, Any],
    ) -> AgentRuntimeResult:
        schema = {
            "phase": meeting_type,
            "selected_proposal_ids": selected_refs,
            "rationale": "why these proposals win",
            "next_action": "request_user_data|run_modeling|finalize|needs_more_data",
            "user_visible_message": "null or concise Chinese user-facing message",
        }
        payload = self._call_or_fallback("chair", "decision", prompt_template, board, meeting_type, schema, context)
        decision = CouncilDecision(
            phase=str(payload.get("phase", meeting_type)),
            selected_proposal_ids=list(payload.get("selected_proposal_ids", selected_refs)),
            rationale=str(payload.get("rationale", "Chair merged the highest scoring proposals.")),
            next_action=str(payload.get("next_action", "request_user_data")),
            user_visible_message=payload.get("user_visible_message"),
        )
        return AgentRuntimeResult(decision, payload.get("_source", "llm"), payload.get("_metadata", {}))

    def _call_or_fallback(
        self,
        agent_id: str,
        output_kind: str,
        prompt_template: str,
        board: CaseBlackboard,
        meeting_type: str,
        schema: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        prompt = self._load_prompt(prompt_template)
        context = self.prompt_hook.apply(
            PromptHookInput(
                agent_id=agent_id,
                output_kind=output_kind,
                meeting_type=meeting_type,
                board=board,
                schema=schema,
                context=context,
            )
        )
        messages = [
            {"role": "system", "content": prompt},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "agent_id": agent_id,
                        "output_kind": output_kind,
                        "meeting_type": meeting_type,
                        "required_json_schema": schema,
                        "blackboard_summary": self._summarize_board(board),
                        "context": context,
                    },
                    ensure_ascii=False,
                    sort_keys=True,
                ),
            },
        ]
        if self.client.available:
            try:
                payload, response = self.client.chat_json(messages, max_tokens=self.settings.llm.max_tokens)
                payload["_source"] = "llm"
                payload["_metadata"] = {
                    "model": response.model,
                    "attempts": response.attempts,
                    "latency_seconds": response.latency_seconds,
                    "usage": response.usage,
                }
                return payload
            except LLMError as exc:
                return self._fallback(agent_id, output_kind, schema, context, reason=str(exc))
        return self._fallback(agent_id, output_kind, schema, context, reason="llm_unavailable")

    def _load_prompt(self, prompt_template: str) -> str:
        path = self.prompts_root / Path(prompt_template).name
        if not path.exists():
            return "You are a rigorous scientific agent. Return only valid JSON matching the requested schema."
        return path.read_text(encoding="utf-8")

    @staticmethod
    def _summarize_board(board: CaseBlackboard) -> dict[str, Any]:
        return {
            "case_id": board.case.case_id,
            "target_cie": list(board.case.target_cie),
            "dyes": board.case.dyes,
            "status": board.case.status.value,
            "phase": board.phase.value,
            "slots": board.slots,
            "proposal_count": len(board.proposals),
            "artifact_count": len(board.artifacts),
            "metrics": board.metrics,
        }

    @staticmethod
    def _fallback(agent_id: str, output_kind: str, schema: dict[str, Any], context: dict[str, Any], reason: str) -> dict[str, Any]:
        if output_kind == "critique":
            return {
                "target_ref": schema.get("target_ref", "unknown"),
                "issues": [{"severity": "medium", "message": f"LLM fallback used: {reason}; verify assumptions manually."}],
                "blocking": False,
                "recommendation": "accept",
                "_source": "fallback",
                "_metadata": {"reason": reason},
            }
        if output_kind == "decision":
            return {
                "phase": schema.get("phase", "meeting"),
                "selected_proposal_ids": schema.get("selected_proposal_ids", []),
                "rationale": f"Fallback chair decision because {reason}.",
                "next_action": context.get("default_next_action", "request_user_data"),
                "user_visible_message": context.get("default_user_message"),
                "_source": "fallback",
                "_metadata": {"reason": reason},
            }
        return {
            "content": {
                "summary": f"{agent_id} generated deterministic fallback because {reason}.",
                "plan": context.get("fallback_plan", {}),
                "trace_id": new_id("fallback"),
            },
            "evidence_refs": list(context.get("evidence_refs", [])),
            "assumptions": ["Fallback output should be reviewed when LLM connectivity is restored."],
            "risks": [f"LLM unavailable or invalid: {reason}"],
            "confidence": 0.52,
            "_source": "fallback",
            "_metadata": {"reason": reason},
        }
