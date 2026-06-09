from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from react_agent.app.settings import AppSettings
from react_agent.schemas import (
    AgentProposal,
    Artifact,
    Case,
    CaseBlackboard,
    CasePhase,
    CaseStatus,
    CouncilDecision,
    Critique,
    Event,
    EventReceipt,
    EventType,
    VerificationReport,
)
from react_agent.utils import stable_hash, to_plain, write_json


class BlackboardStore:
    def __init__(self, settings: AppSettings):
        self.settings = settings

    def case_dir(self, case_id: str) -> Path:
        return self.settings.cases_dir / case_id

    def artifact_dir(self, case_id: str) -> Path:
        return self.case_dir(case_id) / "artifacts"

    def snapshot_path(self, case_id: str) -> Path:
        return self.case_dir(case_id) / "blackboard.json"

    def ensure_case_workspace(self, case_id: str) -> None:
        for child in ["raw", "scripts", "normalized", "outputs", "logs", "reports"]:
            (self.artifact_dir(case_id) / child).mkdir(parents=True, exist_ok=True)

    def load(self, case_id: str) -> CaseBlackboard:
        path = self.snapshot_path(case_id)
        if not path.exists():
            raise FileNotFoundError(f"blackboard snapshot not found for {case_id}")
        return CaseBlackboard.from_dict(json.loads(path.read_text(encoding="utf-8")))

    def save_snapshot(self, board: CaseBlackboard) -> str:
        payload = to_plain(board)
        payload["snapshot_hash"] = None
        snapshot_hash = stable_hash(payload)
        board.snapshot_hash = snapshot_hash
        write_json(self.snapshot_path(board.case.case_id), board)
        return snapshot_hash

    def replay(self, events: list[Event]) -> CaseBlackboard:
        board: CaseBlackboard | None = None
        for event in sorted(events, key=lambda evt: (evt.sequence, evt.timestamp)):
            board = self.apply_event(board, event)
        if board is None:
            raise ValueError("cannot replay an empty event stream")
        self.save_snapshot(board)
        return board

    def apply_event(self, board: CaseBlackboard | None, event: Event) -> CaseBlackboard:
        payload = event.payload
        if event.type == EventType.CASE_CREATED:
            case = Case.from_dict(payload["case"])
            board = CaseBlackboard.empty(case)
            board.phase = CasePhase.NEEDS_EXPERIMENT_PLAN
            board.slots["intake"] = {
                "target_cie": list(case.target_cie),
                "dyes": case.dyes,
                "knowledge_refs": case.knowledge_refs,
            }
            return board
        if board is None:
            raise ValueError(f"first event must be CASE_CREATED, got {event.type.value}")

        if event.type == EventType.BLACKBOARD_SLOT_UPDATED:
            self._set_slot(board.slots, payload["slot_path"], payload.get("new_value"))
        elif event.type == EventType.AGENT_PROPOSAL_ADDED:
            board.proposals.append(to_plain(AgentProposal.from_dict(payload["proposal"])))
        elif event.type == EventType.CRITIQUE_ADDED:
            board.critiques.append(to_plain(Critique.from_dict(payload["critique"])))
        elif event.type == EventType.COUNCIL_DECISION_MADE:
            decision = CouncilDecision.from_dict(payload["decision"])
            board.decisions.append(to_plain(decision))
            self._advance_from_decision(board, decision.next_action)
        elif event.type == EventType.USER_DATA_REQUESTED:
            board.slots["human_data_request"] = payload["request"]
            board.case.status = CaseStatus.AWAITING_USER_DATA
            board.phase = CasePhase.AWAITING_USER_DATA
        elif event.type == EventType.CASE_SUSPENDED:
            board.slots["resume_token"] = payload["resume_token"]
            board.case.status = CaseStatus.AWAITING_USER_DATA
            board.phase = CasePhase.AWAITING_USER_DATA
        elif event.type == EventType.USER_DATA_RECEIVED:
            board.slots["latest_validation_report"] = payload.get("validation_report", {})
            board.metrics["user_submission_rounds"] = int(board.metrics.get("user_submission_rounds", 0)) + 1
            if payload.get("accepted", False):
                board.case.status = CaseStatus.ANALYZING
                board.phase = CasePhase.DATA_RECEIVED
            else:
                board.case.status = CaseStatus.AWAITING_USER_DATA
                board.phase = CasePhase.AWAITING_USER_DATA
        elif event.type == EventType.ARTIFACT_REGISTERED:
            board.artifacts.append(to_plain(Artifact.from_dict(payload["artifact"])))
        elif event.type == EventType.SANDBOX_RUN_COMPLETED:
            board.slots.setdefault("sandbox_runs", []).append(payload)
            if payload.get("status") == "ok":
                board.phase = CasePhase.READY_FOR_MODELING
        elif event.type == EventType.FORMULA_RECOMMENDED:
            board.slots["formula_candidates"] = payload["candidates"]
            board.phase = CasePhase.FORMULA_CANDIDATES_READY
        elif event.type == EventType.MEMORY_WRITTEN:
            board.slots.setdefault("memory_ids", []).extend(payload.get("memory_ids", []))
        elif event.type in {EventType.GENOME_MUTATION_PROPOSED, EventType.GENOME_PROMOTED}:
            board.slots.setdefault("evolution", []).append(payload)
        return board

    @staticmethod
    def _set_slot(slots: dict[str, Any], slot_path: str, value: Any) -> None:
        current = slots
        parts = slot_path.split(".")
        for part in parts[:-1]:
            current = current.setdefault(part, {})
        current[parts[-1]] = value

    @staticmethod
    def _advance_from_decision(board: CaseBlackboard, next_action: str) -> None:
        if next_action == "request_user_data":
            board.phase = CasePhase.AWAITING_USER_DATA
            board.case.status = CaseStatus.AWAITING_USER_DATA
        elif next_action == "run_modeling":
            board.phase = CasePhase.READY_FOR_MODELING
            board.case.status = CaseStatus.ANALYZING
        elif next_action == "finalize":
            board.phase = CasePhase.FINALIZED
            board.case.status = CaseStatus.FINALIZED
        elif next_action == "needs_more_data":
            board.case.status = CaseStatus.NEEDS_MORE_DATA
            board.phase = CasePhase.NEEDS_EXPERIMENT_PLAN


class EventStore:
    def __init__(self, settings: AppSettings):
        self.settings = settings
        self.blackboard = BlackboardStore(settings)

    def events_path(self, case_id: str) -> Path:
        return self.settings.cases_dir / case_id / "events.jsonl"

    def append(self, event: Event) -> EventReceipt:
        self.blackboard.ensure_case_workspace(event.case_id)
        existing = self.list_events(event.case_id)
        event.sequence = (existing[-1].sequence + 1) if existing else 1
        event.prev_event_hash = existing[-1].event_hash if existing else None
        event.payload_hash = stable_hash(event.payload)
        event.event_hash = stable_hash(event.hash_material())
        path = self.events_path(event.case_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(to_plain(event), ensure_ascii=False, sort_keys=True) + "\n")
        board = self.blackboard.replay(self.list_events(event.case_id))
        self.blackboard.save_snapshot(board)
        return EventReceipt(event.event_id, event.sequence, event.event_hash or "")

    def append_type(self, case_id: str, event_type: EventType, payload: dict[str, Any], actor: str = "system") -> EventReceipt:
        return self.append(Event(case_id=case_id, type=event_type, payload=payload, actor=actor))

    def create_case(self, case: Case) -> EventReceipt:
        return self.append_type(case.case_id, EventType.CASE_CREATED, {"case": to_plain(case)}, actor="user")

    def list_events(self, case_id: str) -> list[Event]:
        path = self.events_path(case_id)
        if not path.exists():
            return []
        events = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                events.append(Event.from_dict(json.loads(line)))
        return sorted(events, key=lambda evt: evt.sequence)

    def replay(self, case_id: str) -> CaseBlackboard:
        return self.blackboard.replay(self.list_events(case_id))

    def verify_chain(self, case_id: str) -> VerificationReport:
        issues: list[str] = []
        previous: str | None = None
        events = self.list_events(case_id)
        for event in events:
            if event.prev_event_hash != previous:
                issues.append(f"sequence {event.sequence}: prev hash mismatch")
            if not event.verify_hash():
                issues.append(f"sequence {event.sequence}: event hash mismatch")
            previous = event.event_hash
        return VerificationReport(case_id=case_id, ok=not issues, checked_events=len(events), issues=issues)
