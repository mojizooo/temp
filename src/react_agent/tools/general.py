from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class DiscoveredFile:
    path: str
    kind: str
    size_bytes: int


def discover_files(root: Path) -> list[DiscoveredFile]:
    if not root.exists():
        return []
    kinds = {
        ".csv": "csv_data",
        ".json": "json_knowledge",
        ".md": "markdown_knowledge",
        ".txt": "text_knowledge",
        ".pdf": "pdf_document",
    }
    files: list[DiscoveredFile] = []
    for path in root.rglob("*"):
        if path.is_file():
            files.append(DiscoveredFile(str(path), kinds.get(path.suffix.lower(), "file"), path.stat().st_size))
    return files


def summarize_knowledge_files(paths: list[Path], max_chars: int = 6000) -> str:
    chunks: list[str] = []
    for path in paths:
        if not path.exists() or path.suffix.lower() not in {".md", ".txt", ".json"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if path.suffix.lower() == ".json":
            try:
                payload = json.loads(text)
                title = payload.get("title") or payload.get("paper_id") or path.name
                abstract = payload.get("abstract") or payload.get("paper_abstract") or ""
                body = " ".join(str(section.get("text", "")) for section in payload.get("body_text", [])[:5] if isinstance(section, dict))
                text = f"{title}\n{abstract}\n{body}"
            except Exception:
                pass
        chunks.append(f"# {path.name}\n{text[:max_chars]}")
    return "\n\n".join(chunks)[:max_chars]


@dataclass(slots=True)
class ToolDescriptor:
    name: str
    description: str
    owner_agents: list[str] = field(default_factory=list)


GENERAL_TOOLS = [
    ToolDescriptor("file_discovery_tool", "Discover user-provided files and classify by extension.", ["data_engineering", "memory_evolution"]),
    ToolDescriptor("natural_language_intake_tool", "Parse free-form user task text into target CIE, dyes, paths and intent.", ["chair"]),
    ToolDescriptor("communication_folder_tool", "Create and scan local inbox/outbox folders tied to a communication id.", ["chair", "data_engineering"]),
    ToolDescriptor("knowledge_file_tool", "Read markdown/json/text knowledge files as compact guidance context.", ["chemical_pi", "memory_evolution"]),
    ToolDescriptor("unit_policy_tool", "Normalize CIE, wavelength, concentration and ratio units.", ["chemical_pi", "critic"]),
    ToolDescriptor("real_data_adapter", "Convert headerless real spectral CSV datasets into the internal measurement schema.", ["data_engineering", "spectral_modeling"]),
]
