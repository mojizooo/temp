from __future__ import annotations

import shutil
from pathlib import Path

from react_agent.app.settings import AppSettings
from react_agent.blackboard.store import EventStore
from react_agent.schemas import Artifact, ArtifactKind, EventType
from react_agent.utils import ensure_inside, file_checksum, to_plain


class ArtifactTool:
    def __init__(self, settings: AppSettings, events: EventStore):
        self.settings = settings
        self.events = events

    def case_artifact_root(self, case_id: str) -> Path:
        root = self.settings.cases_dir / case_id / "artifacts"
        root.mkdir(parents=True, exist_ok=True)
        return root

    def register_existing(
        self,
        case_id: str,
        path: Path,
        kind: ArtifactKind,
        created_by_event_id: str | None = None,
        metadata: dict | None = None,
    ) -> Artifact:
        root = self.case_artifact_root(case_id)
        resolved = ensure_inside(path, root)
        artifact = Artifact.create(
            case_id=case_id,
            path=resolved.relative_to(root),
            kind=kind,
            checksum=file_checksum(resolved),
            created_by_event_id=created_by_event_id,
            metadata=metadata,
        )
        self.events.append_type(case_id, EventType.ARTIFACT_REGISTERED, {"artifact": to_plain(artifact)}, actor="artifact_tool")
        return artifact

    def ingest_user_file(self, case_id: str, source_path: Path) -> Artifact:
        if not source_path.exists():
            raise FileNotFoundError(source_path)
        root = self.case_artifact_root(case_id)
        raw_dir = root / "raw"
        raw_dir.mkdir(parents=True, exist_ok=True)
        target = raw_dir / source_path.name
        if target.exists():
            target = raw_dir / f"{source_path.stem}_{file_checksum(source_path)[:8]}{source_path.suffix}"
        shutil.copy2(source_path, target)
        return self.register_existing(
            case_id,
            target,
            ArtifactKind.RAW_DATA,
            metadata={"source_path": str(source_path), "ingested_by": "user"},
        )
