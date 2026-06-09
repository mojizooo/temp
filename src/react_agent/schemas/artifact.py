from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from react_agent.utils import new_id, utc_now


class ArtifactKind(str, Enum):
    RAW_DATA = "raw_data"
    SCRIPT = "script"
    NORMALIZED_DATA = "normalized_data"
    OUTPUT = "output"
    LOG = "log"
    REPORT = "report"
    MEMORY = "memory"
    GENOME = "genome"


@dataclass(slots=True)
class Artifact:
    artifact_id: str
    case_id: str
    path: str
    kind: ArtifactKind
    checksum: str
    created_by_event_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        if isinstance(self.kind, str):
            self.kind = ArtifactKind(self.kind)

    @classmethod
    def create(
        cls,
        case_id: str,
        path: Path,
        kind: ArtifactKind,
        checksum: str,
        created_by_event_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> "Artifact":
        return cls(
            artifact_id=new_id("art"),
            case_id=case_id,
            path=str(path),
            kind=kind,
            checksum=checksum,
            created_by_event_id=created_by_event_id,
            metadata=metadata or {},
        )

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "Artifact":
        return cls(
            artifact_id=payload["artifact_id"],
            case_id=payload["case_id"],
            path=payload["path"],
            kind=payload["kind"],
            checksum=payload["checksum"],
            created_by_event_id=payload.get("created_by_event_id"),
            metadata=dict(payload.get("metadata", {})),
            created_at=payload.get("created_at", utc_now()),
        )
