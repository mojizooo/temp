from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from react_agent.app.settings import AppSettings
from react_agent.utils import new_id, read_json, write_json


@dataclass(slots=True)
class CommunicationRecord:
    communication_id: str
    case_id: str | None = None
    resume_token: str | None = None
    notes: list[str] = field(default_factory=list)


class CommunicationFolder:
    def __init__(self, settings: AppSettings):
        self.settings = settings

    def root(self, communication_id: str) -> Path:
        return self.settings.communications_dir / communication_id

    def create(self, case_id: str | None = None, resume_token: str | None = None, communication_id: str | None = None) -> CommunicationRecord:
        comm_id = communication_id or new_id("comm")
        root = self.root(comm_id)
        for child in ["inbox", "outbox", "processed"]:
            (root / child).mkdir(parents=True, exist_ok=True)
        record = CommunicationRecord(comm_id, case_id, resume_token)
        self.save(record)
        return record

    def save(self, record: CommunicationRecord) -> None:
        write_json(self.root(record.communication_id) / "metadata.json", record)

    def load(self, communication_id: str) -> CommunicationRecord:
        payload = read_json(self.root(communication_id) / "metadata.json")
        if not payload:
            raise FileNotFoundError(f"communication id not found: {communication_id}")
        return CommunicationRecord(
            communication_id=payload["communication_id"],
            case_id=payload.get("case_id"),
            resume_token=payload.get("resume_token"),
            notes=list(payload.get("notes", [])),
        )

    def inbox_files(self, communication_id: str) -> list[Path]:
        inbox = self.root(communication_id) / "inbox"
        if not inbox.exists():
            return []
        return [path for path in inbox.rglob("*") if path.is_file()]

    def write_message(self, communication_id: str, name: str, content: str) -> Path:
        outbox = self.root(communication_id) / "outbox"
        outbox.mkdir(parents=True, exist_ok=True)
        path = outbox / name
        path.write_text(content, encoding="utf-8")
        return path

    def copy_to_inbox(self, communication_id: str, source: Path) -> Path:
        target = self.root(communication_id) / "inbox" / source.name
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(source, target)
        else:
            shutil.copy2(source, target)
        return target

    def index_path(self) -> Path:
        self.settings.communications_dir.mkdir(parents=True, exist_ok=True)
        return self.settings.communications_dir / "index.json"

    def update_index(self, record: CommunicationRecord) -> None:
        index = read_json(self.index_path(), default={}) or {}
        index[record.communication_id] = {"case_id": record.case_id, "resume_token": record.resume_token}
        write_json(self.index_path(), index)
