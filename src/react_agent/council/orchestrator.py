from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from react_agent.agents.runtime import LLMAgentRuntime
from react_agent.app.settings import AppSettings
from react_agent.blackboard.store import EventStore
from react_agent.genome.loader import GenomeStore
from react_agent.human_loop.resume import HumanLoopService
from react_agent.memory.store import MemoryStore
from react_agent.schemas import AgentProposal, CouncilDecision, CouncilVote, Critique, EventType
from react_agent.tools import build_experiment_matrix
from react_agent.utils import to_plain


@dataclass(slots=True)
class MeetingResult:
    decision: CouncilDecision
    proposals: list[AgentProposal]
    critiques: list[Critique]
    votes: list[CouncilVote]
    llm_sources: dict[str, str]
    user_request: Any | None = None


class CouncilOrchestrator:
    """Full council orchestration with 7 roles, structured LLM output, voting and audit."""

    def __init__(self, settings: AppSettings, events: EventStore):
        self.settings = settings
        self.events = events
        self.runtime = LLMAgentRuntime(settings)
        self.memory = MemoryStore(settings, events)

    def run_experiment_design(self, case_id: str) -> tuple[CouncilDecision, Any]:
        result = self.run_meeting(case_id, "experiment_design_meeting")
        request = result.user_request or HumanLoopService(self.settings, self.events).create_request(case_id)
        return result.decision, request

    def run_data_validation_meeting(self, case_id: str) -> MeetingResult:
        return self.run_meeting(case_id, "data_validation_meeting")

    def run_modeling_meeting(self, case_id: str) -> MeetingResult:
        return self.run_meeting(case_id, "modeling_meeting")

    def run_formula_review(self, case_id: str) -> CouncilDecision:
        return self.run_meeting(case_id, "formula_review_meeting").decision

    def run_reflection_meeting(self, case_id: str) -> MeetingResult:
        return self.run_meeting(case_id, "reflection_meeting")

    def run_meeting(self, case_id: str, meeting_type: str) -> MeetingResult:
        board = self.events.replay(case_id)
        genome = GenomeStore(self.settings).load_current()
        if self.settings.council_llm_strategy == "batch" and self.runtime.client.available:
            batch = self._run_batch_llm_meeting(case_id, meeting_type, board, genome)
            if batch:
                return batch
        agents = genome.agents
        memories = self.memory.search(
            f"{board.case.target_cie} {' '.join(board.case.dyes)} {meeting_type}",
            top_k=int(genome.memory.get("retrieval_top_k", self.settings.memory_retrieval_top_k)),
        )
        memory_context = [
            {"memory_id": record.memory_id, "summary": record.summary, "score": score, "tags": record.tags}
            for record, score in memories
        ]
        matrix = build_experiment_matrix(
            board.case.dyes,
            concentration_range=self.settings.default_concentration_range_mg_ml,
            concentration_step=self.settings.default_concentration_step_mg_ml,
            wavelength_range=self.settings.default_wavelength_range_nm,
            wavelength_step=self.settings.default_wavelength_step_nm,
        )
        base_context = {
            "similar_memories": memory_context,
            "experiment_matrix": matrix,
            "default_next_action": self._default_next_action(meeting_type),
            "default_user_message": "请按系统给出的 CSV/JSON schema 补交 UV/Vis 实验数据。" if meeting_type == "experiment_design_meeting" else None,
        }
        if meeting_type == "experiment_design_meeting":
            base_context["default_user_message"] = "请按系统给出的 CSV/JSON schema 补交 UV/Vis 实验数据。"
        proposals: list[AgentProposal] = []
        llm_sources: dict[str, str] = {}
        for agent_id, proposal_type in self._meeting_agents(meeting_type):
            config = agents.get(agent_id, {})
            if not config.get("enabled", True):
                continue
            context = dict(base_context)
            context["role_tools"] = list(config.get("tools", []))
            context["role_skills"] = list(config.get("skills", []))
            context["fallback_plan"] = self._fallback_plan(agent_id, meeting_type, matrix)
            output = self.runtime.proposal(
                agent_id=agent_id,
                board=board,
                meeting_type=meeting_type,
                proposal_type=proposal_type,
                prompt_template=str(config.get("prompt_template", f"prompts/{agent_id}_v1.md")),
                context=context,
            )
            proposal = output.value
            assert isinstance(proposal, AgentProposal)
            proposals.append(proposal)
            llm_sources[proposal.proposal_id] = output.source
            self.events.append_type(
                case_id,
                EventType.AGENT_PROPOSAL_ADDED,
                {"proposal": to_plain(proposal), "source": output.source, "llm_metadata": output.llm_metadata},
                actor=agent_id,
            )
            self.events.append_type(
                case_id,
                EventType.TOOL_CALL_COMPLETED,
                {"tool_name": "llm_agent", "agent_id": agent_id, "status": output.source, "metadata": output.llm_metadata},
                actor="council",
            )

        critiques = self._run_critic(case_id, meeting_type, proposals, base_context, agents.get("critic", {}))
        votes = self._vote(proposals, critiques, agents)
        selected = self._select_proposals(proposals, critiques, votes, genome.council)
        request = None
        if meeting_type == "experiment_design_meeting":
            request = HumanLoopService(self.settings, self.events).create_request(case_id)
            base_context["default_user_message"] = request.human_instructions
        decision_output = self.runtime.decision(
            board=self.events.replay(case_id),
            meeting_type=meeting_type,
            selected_refs=[proposal.proposal_id for proposal in selected],
            prompt_template=str(agents.get("chair", {}).get("prompt_template", "prompts/chair_v1.md")),
            context={
                **base_context,
                "role_tools": list(agents.get("chair", {}).get("tools", [])),
                "role_skills": list(agents.get("chair", {}).get("skills", [])),
                "votes": [to_plain(vote) for vote in votes],
                "critiques": [to_plain(item) for item in critiques],
            },
        )
        decision = decision_output.value
        assert isinstance(decision, CouncilDecision)
        decision.next_action = self._guard_next_action(meeting_type, decision.next_action, critiques)
        if meeting_type == "formula_review_meeting" and decision.next_action == "finalize":
            decision.user_visible_message = decision.user_visible_message or "已生成候选染料浓度与比例，并建议用首选候选做验证实验。"
            decision.user_visible_message = "已生成候选染料浓度与比例，并建议使用首选候选进行验证实验。"
        self.events.append_type(
            case_id,
            EventType.COUNCIL_DECISION_MADE,
            {"decision": to_plain(decision), "source": decision_output.source, "llm_metadata": decision_output.llm_metadata},
            actor="chair",
        )
        return MeetingResult(decision, proposals, critiques, votes, llm_sources, request)

    def _run_batch_llm_meeting(self, case_id: str, meeting_type: str, board, genome) -> MeetingResult | None:
        agents_for_meeting = self._meeting_agents(meeting_type)
        matrix = build_experiment_matrix(
            board.case.dyes,
            concentration_range=self.settings.default_concentration_range_mg_ml,
            concentration_step=self.settings.default_concentration_step_mg_ml,
            wavelength_range=self.settings.default_wavelength_range_nm,
            wavelength_step=self.settings.default_wavelength_step_nm,
        )
        memories = self.memory.search(
            f"{board.case.target_cie} {' '.join(board.case.dyes)} {meeting_type}",
            top_k=int(genome.memory.get("retrieval_top_k", self.settings.memory_retrieval_top_k)),
        )
        request = HumanLoopService(self.settings, self.events).create_request(case_id) if meeting_type == "experiment_design_meeting" else None
        prompt = (
            "You are a 7-role scientific agent council. Simulate the listed roles independently, "
            "then produce one critic review and one chair decision. Return only compact valid JSON."
        )
        payload = {
            "meeting_type": meeting_type,
            "roles": [
                {
                    "agent_id": agent_id,
                    "proposal_type": proposal_type,
                    "prompt_template": genome.agents.get(agent_id, {}).get("prompt_template"),
                    "tools": genome.agents.get(agent_id, {}).get("tools", []),
                    "skills": genome.agents.get(agent_id, {}).get("skills", []),
                }
                for agent_id, proposal_type in agents_for_meeting
            ],
            "required_json_schema": {
                "proposals": [
                    {
                        "agent_id": "role id",
                        "proposal_type": "matching role proposal_type",
                        "content": "one short string or compact object",
                        "evidence_refs": ["refs"],
                        "assumptions": ["short"],
                        "risks": ["short"],
                        "confidence": 0.0,
                    }
                ],
                "critique": {"target_ref": f"meeting:{meeting_type}", "issues": [{"severity": "low|medium|high", "message": "short"}], "blocking": False, "recommendation": "accept|revise|reject"},
                "decision": {"rationale": "short", "next_action": self._default_next_action(meeting_type), "user_visible_message": "Chinese message or null"},
            },
            "blackboard_summary": self.runtime._summarize_board(board),
            "context": {
                "experiment_matrix_axes": matrix,
                "similar_memories": [
                    {"memory_id": record.memory_id, "summary": record.summary, "score": score}
                    for record, score in memories
                ],
                "default_user_message": request.human_instructions if request else None,
            },
        }
        try:
            data, response = self.runtime.client.chat_json(
                [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": __import__("json").dumps(payload, ensure_ascii=False, sort_keys=True)},
                ],
                max_tokens=max(self.settings.llm.max_tokens, 1200),
            )
        except Exception as exc:
            self.events.append_type(
                case_id,
                EventType.TOOL_CALL_FAILED,
                {"tool_name": "batch_llm_council", "status": "fallback", "error": str(exc)},
                actor="council",
            )
            return self._run_deterministic_meeting(case_id, meeting_type, board, genome, request)

        proposals: list[AgentProposal] = []
        expected_types = dict(agents_for_meeting)
        for item in data.get("proposals", []):
            agent_id = str(item.get("agent_id", "memory_evolution"))
            proposal_type = str(item.get("proposal_type", expected_types.get(agent_id, "memory_reflection")))
            if proposal_type not in {"chemical_constraints", "experiment_plan", "data_schema", "modeling_plan", "formula_candidate", "memory_reflection", "genome_mutation"}:
                proposal_type = expected_types.get(agent_id, "memory_reflection")
            raw_content = item.get("content", {})
            content = raw_content if isinstance(raw_content, dict) else {"summary": str(raw_content)}
            proposal = AgentProposal(
                case_id=case_id,
                agent_id=agent_id,
                proposal_type=proposal_type,  # type: ignore[arg-type]
                content=content,
                evidence_refs=list(item.get("evidence_refs", [case_id])),
                assumptions=list(item.get("assumptions", [])),
                risks=list(item.get("risks", [])),
                confidence=float(item.get("confidence", 0.65)),
            )
            proposals.append(proposal)
            self.events.append_type(
                case_id,
                EventType.AGENT_PROPOSAL_ADDED,
                {"proposal": to_plain(proposal), "source": "batch_llm", "llm_metadata": {"model": response.model, "latency_seconds": response.latency_seconds, "usage": response.usage}},
                actor=proposal.agent_id,
            )
        if not proposals:
            return self._run_deterministic_meeting(case_id, meeting_type, board, genome, request)
        critique_payload = dict(data.get("critique", {}))
        critique = Critique(
            target_ref=str(critique_payload.get("target_ref", f"meeting:{meeting_type}")),
            issues=list(critique_payload.get("issues", [])),
            blocking=bool(critique_payload.get("blocking", False)),
            recommendation=critique_payload.get("recommendation", "accept"),
        )
        self.events.append_type(case_id, EventType.CRITIQUE_ADDED, {"critique": to_plain(critique), "source": "batch_llm"}, actor="critic")
        votes = self._vote(proposals, [critique], genome.agents)
        selected = self._select_proposals(proposals, [critique], votes, genome.council)
        decision_payload = dict(data.get("decision", {}))
        decision = CouncilDecision(
            phase=meeting_type,
            selected_proposal_ids=[proposal.proposal_id for proposal in selected],
            rationale=str(decision_payload.get("rationale", "Batch LLM council merged the selected role proposals.")),
            next_action=self._guard_next_action(meeting_type, str(decision_payload.get("next_action", self._default_next_action(meeting_type))), [critique]),
            user_visible_message=decision_payload.get("user_visible_message") or (request.human_instructions if request else None),
        )
        self.events.append_type(case_id, EventType.COUNCIL_DECISION_MADE, {"decision": to_plain(decision), "source": "batch_llm"}, actor="chair")
        self.events.append_type(
            case_id,
            EventType.TOOL_CALL_COMPLETED,
            {"tool_name": "batch_llm_council", "status": "llm", "model": response.model, "latency_seconds": response.latency_seconds, "usage": response.usage},
            actor="council",
        )
        return MeetingResult(decision, proposals, [critique], votes, {proposal.proposal_id: "batch_llm" for proposal in proposals}, request)

    def _run_deterministic_meeting(self, case_id: str, meeting_type: str, board, genome, request=None) -> MeetingResult:
        matrix = build_experiment_matrix(
            board.case.dyes,
            concentration_range=self.settings.default_concentration_range_mg_ml,
            concentration_step=self.settings.default_concentration_step_mg_ml,
            wavelength_range=self.settings.default_wavelength_range_nm,
            wavelength_step=self.settings.default_wavelength_step_nm,
        )
        if request is None and meeting_type == "experiment_design_meeting":
            request = HumanLoopService(self.settings, self.events).create_request(case_id)
        proposals: list[AgentProposal] = []
        for agent_id, proposal_type in self._meeting_agents(meeting_type):
            proposal = AgentProposal(
                case_id=case_id,
                agent_id=agent_id,
                proposal_type=proposal_type,  # type: ignore[arg-type]
                content=self._fallback_plan(agent_id, meeting_type, matrix),
                evidence_refs=[case_id],
                assumptions=["Deterministic meeting fallback used after LLM batch failure or timeout."],
                risks=["Review LLM connectivity and prompt strictness if this repeats."],
                confidence=0.58,
            )
            proposals.append(proposal)
            self.events.append_type(case_id, EventType.AGENT_PROPOSAL_ADDED, {"proposal": to_plain(proposal), "source": "deterministic_meeting"}, actor=agent_id)
        critique = Critique(
            target_ref=f"meeting:{meeting_type}",
            issues=[{"severity": "medium", "message": "Deterministic fallback used; outputs remain reproducible but less context-sensitive."}],
            blocking=False,
            recommendation="accept",
        )
        self.events.append_type(case_id, EventType.CRITIQUE_ADDED, {"critique": to_plain(critique), "source": "deterministic_meeting"}, actor="critic")
        votes = self._vote(proposals, [critique], genome.agents)
        selected = self._select_proposals(proposals, [critique], votes, genome.council)
        decision = CouncilDecision(
            phase=meeting_type,
            selected_proposal_ids=[proposal.proposal_id for proposal in selected],
            rationale="Deterministic council fallback selected reproducible proposals after LLM batch failure.",
            next_action=self._default_next_action(meeting_type),
            user_visible_message=request.human_instructions if request else None,
        )
        self.events.append_type(case_id, EventType.COUNCIL_DECISION_MADE, {"decision": to_plain(decision), "source": "deterministic_meeting"}, actor="chair")
        return MeetingResult(decision, proposals, [critique], votes, {proposal.proposal_id: "deterministic_meeting" for proposal in proposals}, request)

    def _run_critic(
        self,
        case_id: str,
        meeting_type: str,
        proposals: list[AgentProposal],
        context: dict[str, Any],
        critic_config: dict[str, Any],
    ) -> list[Critique]:
        board = self.events.replay(case_id)
        critiques: list[Critique] = []
        output = self.runtime.critique(
            agent_id="critic",
            board=board,
            meeting_type=meeting_type,
            target_ref=f"meeting:{meeting_type}",
            prompt_template=str(critic_config.get("prompt_template", "prompts/critic_v1.md")),
            context={
                **context,
                "role_tools": list(critic_config.get("tools", [])),
                "role_skills": list(critic_config.get("skills", [])),
                "target_proposals": [to_plain(proposal) for proposal in proposals],
            },
        )
        critique = output.value
        assert isinstance(critique, Critique)
        critiques.append(critique)
        self.events.append_type(
            case_id,
            EventType.CRITIQUE_ADDED,
            {"critique": to_plain(critique), "source": output.source, "llm_metadata": output.llm_metadata},
            actor="critic",
        )
        return critiques

    def _vote(self, proposals: list[AgentProposal], critiques: list[Critique], agents: dict[str, Any]) -> list[CouncilVote]:
        critique_by_target = {critique.target_ref: critique for critique in critiques}
        votes: list[CouncilVote] = []
        for proposal in proposals:
            critique = critique_by_target.get(proposal.proposal_id)
            risk = 0.85 if critique and critique.blocking else 0.25 + 0.35 * len(proposal.risks) / max(1, len(proposal.risks) + 2)
            evidence = min(1.0, 0.35 + 0.15 * len(proposal.evidence_refs) + proposal.confidence * 0.35)
            reproducibility = 0.8 if proposal.proposal_type in {"data_schema", "experiment_plan", "modeling_plan"} else 0.65
            cost = 0.55 if proposal.proposal_type == "experiment_plan" else 0.35
            historical = 0.55
            score = (0.30 * evidence) + (0.15 * (1 - cost)) + (0.20 * (1 - risk)) + (0.20 * historical) + (0.15 * reproducibility)
            score *= float(agents.get(proposal.agent_id, {}).get("weight", 0.85))
            votes.append(
                CouncilVote(
                    voter_agent_id="weighted_vote_policy",
                    target_ref=proposal.proposal_id,
                    score=round(max(0.0, min(1.0, score)), 4),
                    rationale="Weighted by evidence, cost, risk, historical prior and reproducibility.",
                    evidence_strength=round(evidence, 4),
                    experimental_cost=round(cost, 4),
                    risk=round(risk, 4),
                    historical_success=round(historical, 4),
                    reproducibility=round(reproducibility, 4),
                )
            )
        return votes

    @staticmethod
    def _select_proposals(
        proposals: list[AgentProposal],
        critiques: list[Critique],
        votes: list[CouncilVote],
        council_config: dict[str, Any],
    ) -> list[AgentProposal]:
        blocked = {critique.target_ref for critique in critiques if critique.blocking}
        floor = float(council_config.get("decision_score_threshold", 0.62))
        vote_map = {vote.target_ref: vote.score for vote in votes}
        selected = [
            proposal
            for proposal in proposals
            if proposal.proposal_id not in blocked and vote_map.get(proposal.proposal_id, 0.0) >= floor
        ]
        if selected:
            return sorted(selected, key=lambda proposal: vote_map.get(proposal.proposal_id, 0.0), reverse=True)
        return sorted([p for p in proposals if p.proposal_id not in blocked] or proposals, key=lambda p: vote_map.get(p.proposal_id, 0.0), reverse=True)[:2]

    @staticmethod
    def _meeting_agents(meeting_type: str) -> list[tuple[str, str]]:
        if meeting_type == "experiment_design_meeting":
            return [
                ("chemical_pi", "chemical_constraints"),
                ("experiment_strategist", "experiment_plan"),
                ("data_engineering", "data_schema"),
                ("memory_evolution", "memory_reflection"),
            ]
        if meeting_type == "data_validation_meeting":
            return [("data_engineering", "data_schema"), ("chemical_pi", "chemical_constraints"), ("memory_evolution", "memory_reflection")]
        if meeting_type == "modeling_meeting":
            return [("spectral_modeling", "modeling_plan"), ("data_engineering", "data_schema"), ("chemical_pi", "chemical_constraints")]
        if meeting_type == "formula_review_meeting":
            return [("spectral_modeling", "formula_candidate"), ("chemical_pi", "chemical_constraints"), ("memory_evolution", "memory_reflection")]
        if meeting_type == "reflection_meeting":
            return [("memory_evolution", "memory_reflection"), ("critic", "memory_reflection")]
        return [("memory_evolution", "memory_reflection")]

    @staticmethod
    def _default_next_action(meeting_type: str) -> str:
        return {
            "experiment_design_meeting": "request_user_data",
            "data_validation_meeting": "run_modeling",
            "modeling_meeting": "run_modeling",
            "formula_review_meeting": "finalize",
            "reflection_meeting": "finalize",
        }.get(meeting_type, "request_user_data")

    @staticmethod
    def _guard_next_action(meeting_type: str, requested: str, critiques: list[Critique]) -> str:
        if any(critique.blocking for critique in critiques):
            return "request_user_data" if meeting_type != "formula_review_meeting" else "needs_more_data"
        allowed = {"request_user_data", "run_modeling", "finalize", "needs_more_data"}
        return requested if requested in allowed else CouncilOrchestrator._default_next_action(meeting_type)

    @staticmethod
    def _fallback_plan(agent_id: str, meeting_type: str, matrix: dict[str, Any]) -> dict[str, Any]:
        if agent_id == "experiment_strategist":
            return {"experiment_matrix": matrix, "instructions": "collect UV/Vis single-dye spectra with explicit units"}
        if agent_id == "data_engineering":
            return {"schema": {"required_columns": ["dye_id", "concentration_mg_ml", "wavelength_nm", "absorbance"]}}
        if agent_id == "spectral_modeling":
            return {"model": "linear Beer-Lambert mixture with grid search and least-squares refinement"}
        if agent_id == "chemical_pi":
            return {"constraints": ["record solvent, pH, polarization angle, concentration units"]}
        return {"reflection": f"{meeting_type} should write memory and evolution signals"}
