from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from react_agent.app.settings import AppSettings
from react_agent.blackboard.store import EventStore
from react_agent.schemas import EventType, MemoryRecord
from react_agent.utils import to_plain


def tokenize(text: str) -> set[str]:
    return {item.lower() for item in re.findall(r"[A-Za-z0-9_]+", text)}


class MemoryStore:
    def __init__(self, settings: AppSettings, events: EventStore | None = None):
        self.settings = settings
        self.events = events

    @property
    def path(self) -> Path:
        self.settings.memories_dir.mkdir(parents=True, exist_ok=True)
        return self.settings.memories_dir / "memories.jsonl"

    @property
    def db_path(self) -> Path:
        self.settings.memories_dir.mkdir(parents=True, exist_ok=True)
        return self.settings.memories_dir / "memory_index.sqlite"

    def init_db(self) -> None:
        with closing(sqlite3.connect(self.db_path)) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    memory_id TEXT PRIMARY KEY,
                    memory_type TEXT NOT NULL,
                    case_id TEXT,
                    title TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    content_json TEXT NOT NULL,
                    tags_json TEXT NOT NULL,
                    evidence_json TEXT NOT NULL,
                    quality_score REAL NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_type ON memories(memory_type)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_case ON memories(case_id)")
            conn.commit()

    def write(self, record: MemoryRecord) -> MemoryRecord:
        with self.path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(to_plain(record), ensure_ascii=False, sort_keys=True) + "\n")
        self.init_db()
        with closing(sqlite3.connect(self.db_path)) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO memories
                (memory_id, memory_type, case_id, title, summary, content_json, tags_json, evidence_json, quality_score, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.memory_id,
                    record.memory_type,
                    record.case_id,
                    record.title,
                    record.summary,
                    json.dumps(record.content, ensure_ascii=False, sort_keys=True),
                    json.dumps(record.tags, ensure_ascii=False),
                    json.dumps(record.evidence_refs, ensure_ascii=False),
                    record.quality_score,
                    record.created_at,
                ),
            )
            conn.commit()
        if self.events and record.case_id:
            self.events.append_type(
                record.case_id,
                EventType.MEMORY_WRITTEN,
                {"memory_ids": [record.memory_id], "tags": record.tags, "memory_type": record.memory_type},
                actor="memory_store",
            )
        return record

    def list(self) -> list[MemoryRecord]:
        if self.db_path.exists():
            with closing(sqlite3.connect(self.db_path)) as conn:
                rows = conn.execute(
                    """
                    SELECT memory_id, memory_type, case_id, title, summary, content_json, tags_json, evidence_json, quality_score, created_at
                    FROM memories ORDER BY created_at ASC
                    """
                ).fetchall()
            if rows:
                return [
                    MemoryRecord.from_dict(
                        {
                            "memory_id": row[0],
                            "memory_type": row[1],
                            "case_id": row[2],
                            "title": row[3],
                            "summary": row[4],
                            "content": json.loads(row[5]),
                            "tags": json.loads(row[6]),
                            "evidence_refs": json.loads(row[7]),
                            "quality_score": row[8],
                            "created_at": row[9],
                        }
                    )
                    for row in rows
                ]
        if self.path.exists():
            records = [MemoryRecord.from_dict(json.loads(line)) for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()]
            for record in records:
                self.write(record)
            return records
        return []

    def search(self, query: str, top_k: int = 5, memory_type: str | None = None) -> list[tuple[MemoryRecord, float]]:
        query_terms = tokenize(query)
        scored: list[tuple[MemoryRecord, float]] = []
        for record in self.list():
            if memory_type and record.memory_type != memory_type:
                continue
            haystack = f"{record.title} {record.summary} {' '.join(record.tags)} {json.dumps(record.content, ensure_ascii=False)}"
            terms = tokenize(haystack)
            if not query_terms or not terms:
                score = 0.0
            else:
                score = len(query_terms & terms) / len(query_terms | terms)
            if score > 0:
                scored.append((record, score))
        return sorted(scored, key=lambda item: item[1], reverse=True)[:top_k]

    def case_memories(self, case_id: str) -> list[MemoryRecord]:
        return [record for record in self.list() if record.case_id == case_id]

    def write_case_summary(self, case_id: str) -> MemoryRecord:
        if not self.events:
            raise ValueError("EventStore is required to summarize a case")
        board = self.events.replay(case_id)
        candidates = board.slots.get("formula_candidates", [])
        best = candidates[0] if candidates else None
        record = MemoryRecord(
            memory_type="episodic",
            case_id=case_id,
            title=f"Case {case_id} dye formulation",
            summary=(
                f"Target CIE {board.case.target_cie} with dyes {', '.join(board.case.dyes)}; "
                f"status={board.case.status.value}; best_error={best.get('target_cie_error') if best else 'n/a'}."
            ),
            content={
                "target_cie": list(board.case.target_cie),
                "dyes": board.case.dyes,
                "status": board.case.status.value,
                "best_candidate": best,
                "metrics": board.metrics,
            },
            tags=["case", "formula", *board.case.dyes],
            evidence_refs=[case_id],
            quality_score=0.82 if best else 0.55,
        )
        return self.write(record)
