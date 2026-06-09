from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from react_agent.utils import new_id, stable_hash, utc_now


class EventType(str, Enum):
    CASE_CREATED = "CASE_CREATED"
    BLACKBOARD_SLOT_UPDATED = "BLACKBOARD_SLOT_UPDATED"
    AGENT_PROPOSAL_ADDED = "AGENT_PROPOSAL_ADDED"
    CRITIQUE_ADDED = "CRITIQUE_ADDED"
    COUNCIL_DECISION_MADE = "COUNCIL_DECISION_MADE"
    USER_DATA_REQUESTED = "USER_DATA_REQUESTED"
    CASE_SUSPENDED = "CASE_SUSPENDED"
    USER_DATA_RECEIVED = "USER_DATA_RECEIVED"
    ARTIFACT_REGISTERED = "ARTIFACT_REGISTERED"
    SANDBOX_RUN_COMPLETED = "SANDBOX_RUN_COMPLETED"
    FORMULA_RECOMMENDED = "FORMULA_RECOMMENDED"
    MEMORY_WRITTEN = "MEMORY_WRITTEN"
    GENOME_MUTATION_PROPOSED = "GENOME_MUTATION_PROPOSED"
    GENOME_PROMOTED = "GENOME_PROMOTED"
    TOOL_CALL_STARTED = "TOOL_CALL_STARTED"
    TOOL_CALL_COMPLETED = "TOOL_CALL_COMPLETED"
    TOOL_CALL_FAILED = "TOOL_CALL_FAILED"


@dataclass(slots=True)
class Event:
    case_id: str
    type: EventType
    payload: dict[str, Any]
    actor: str = "system"
    sequence: int = 0
    prev_event_hash: str | None = None
    event_id: str = field(default_factory=lambda: new_id("evt"))
    timestamp: str = field(default_factory=utc_now)
    payload_hash: str | None = None
    event_hash: str | None = None
    schema_version: str = "1.0"

    def __post_init__(self) -> None:
        if isinstance(self.type, str):
            self.type = EventType(self.type)
        self.payload_hash = self.payload_hash or stable_hash(self.payload)
        self.event_hash = self.event_hash or stable_hash(self.hash_material())

    def hash_material(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "case_id": self.case_id,
            "type": self.type.value,
            "payload": self.payload,
            "actor": self.actor,
            "sequence": self.sequence,
            "prev_event_hash": self.prev_event_hash,
            "timestamp": self.timestamp,
            "payload_hash": self.payload_hash,
            "schema_version": self.schema_version,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "Event":
        return cls(
            case_id=payload["case_id"],
            type=payload["type"],
            payload=dict(payload.get("payload", {})),
            actor=payload.get("actor", "system"),
            sequence=int(payload.get("sequence", 0)),
            prev_event_hash=payload.get("prev_event_hash"),
            event_id=payload.get("event_id", new_id("evt")),
            timestamp=payload.get("timestamp", utc_now()),
            payload_hash=payload.get("payload_hash"),
            event_hash=payload.get("event_hash"),
            schema_version=payload.get("schema_version", "1.0"),
        )

    def verify_hash(self) -> bool:
        return self.payload_hash == stable_hash(self.payload) and self.event_hash == stable_hash(self.hash_material())


@dataclass(slots=True)
class EventReceipt:
    event_id: str
    sequence: int
    event_hash: str


@dataclass(slots=True)
class VerificationReport:
    case_id: str
    ok: bool
    checked_events: int
    issues: list[str] = field(default_factory=list)
