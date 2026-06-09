from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


DYE_ALIASES = {
    "\u7f57\u4e39\u660eb": "rhodamine_b",
    "\u7f57\u4e39\u660eB": "rhodamine_b",
    "rhodamine b": "rhodamine_b",
    "rhodamine_b": "rhodamine_b",
    "\u7f57\u4e39\u660e6g": "rhodamine_6g",
    "\u7f57\u4e39\u660e6G": "rhodamine_6g",
    "rhodamine 6g": "rhodamine_6g",
    "rhodamine_6g": "rhodamine_6g",
    "\u9999\u8c46\u7d206": "coumarin6",
    "\u9999\u8c46\u7d20 6": "coumarin6",
    "coumarin6": "coumarin6",
    "coumarin 6": "coumarin6",
    "9,10-\u4e8c\u82ef\u57fa\u84bd": "dpa",
    "9\uff0c10-\u4e8c\u82ef\u57fa\u84bd": "dpa",
    "9, 10-\u4e8c\u82ef\u57fa\u84bd": "dpa",
    "9\uff0c10 \u4e8c\u82ef\u57fa\u84bd": "dpa",
    "\u4e8c\u82ef\u57fa\u84bd": "dpa",
    "dpa": "dpa",
    "7-\u6c28\u57fa-4-\u7532\u57fa\u9999\u8c46\u7d20": "7-amino-4-methylcoumarin",
    "7 \u6c28\u57fa 4 \u7532\u57fa\u9999\u8c46\u7d20": "7-amino-4-methylcoumarin",
    "7-amino-4-methylcoumarin": "7-amino-4-methylcoumarin",
}


@dataclass(slots=True)
class ParsedUserTask:
    original_text: str
    target_cie: tuple[float, float] | None
    dyes: list[str]
    dye_labels: dict[str, str] = field(default_factory=dict)
    data_paths: list[str] = field(default_factory=list)
    knowledge_paths: list[str] = field(default_factory=list)
    communication_id: str | None = None
    intent: str = "create_or_resume_case"
    missing: list[str] = field(default_factory=list)


class NaturalLanguageIntake:
    """Parse free-form user requests into the internal task envelope."""

    def __init__(self, cwd: Path):
        self.cwd = cwd

    def parse(self, text: str) -> ParsedUserTask:
        target = self._target(text)
        dyes, labels = self._dyes(text)
        data_paths: list[str] = []
        knowledge_paths: list[str] = []
        for item in self._paths(text):
            data, knowledge = self._classify_path(self._resolve(item))
            data_paths.extend(data)
            knowledge_paths.extend(knowledge)

        missing: list[str] = []
        if target is None:
            missing.append("target_cie")
        if not dyes:
            missing.append("dyes")
        return ParsedUserTask(
            original_text=text,
            target_cie=target,
            dyes=dyes,
            dye_labels=labels,
            data_paths=self._unique(data_paths),
            knowledge_paths=self._unique(knowledge_paths),
            communication_id=self._communication_id(text),
            missing=missing,
        )

    @staticmethod
    def _target(text: str) -> tuple[float, float] | None:
        match = re.search(
            r"CIE\s*[\(\uff08]\s*([+-]?\d+(?:\.\d+)?)\s*[,\uff0c]\s*([+-]?\d+(?:\.\d+)?)\s*[\)\uff09]",
            text,
            re.IGNORECASE,
        )
        if not match:
            return None
        return float(match.group(1)), float(match.group(2))

    @staticmethod
    def _dyes(text: str) -> tuple[list[str], dict[str, str]]:
        found: list[str] = []
        labels: dict[str, str] = {}
        lowered = text.lower()
        for label, canonical in DYE_ALIASES.items():
            if label.lower() in lowered and canonical not in found:
                found.append(canonical)
                labels[canonical] = label
        if found:
            return found, labels

        match = re.search(
            r"(?:\u67d3\u6599|dyes?)[:\uff1a\s]*(?:\u5206\u522b\u662f|\u5305\u62ec|\u4e3a|\u662f)?\s*(.+?)(?:\u3002|\.|\n|\u76ee\u6807|CIE|$)",
            text,
            re.IGNORECASE,
        )
        if not match:
            return [], {}
        parts = [part.strip() for part in re.split(r"[,\uff0c\u3001\u548c/;\uff1b]", match.group(1)) if part.strip()]
        for part in parts:
            canonical = DYE_ALIASES.get(part, part.strip().lower().replace(" ", "_"))
            if canonical and canonical not in found:
                found.append(canonical)
                labels[canonical] = part
        return found, labels

    @staticmethod
    def _paths(text: str) -> list[str]:
        pattern = r"(?:\.{1,2}/|\.{1,2}\\|[A-Za-z]:\\)[A-Za-z0-9_./\\:\-]+"
        return [item.rstrip(".,;\uff0c\u3002\uff1b") for item in re.findall(pattern, text)]

    @staticmethod
    def _communication_id(text: str) -> str | None:
        match = re.search(
            r"(?:\u901a\u4fe1\s*id|communication\s*id|comm(?:unication)?[_\-\s]*id|comm|id)\s*[:\uff1a=]\s*([A-Za-z0-9_\-]{4,64})",
            text,
            re.IGNORECASE,
        )
        return match.group(1) if match else None

    def _resolve(self, value: str) -> Path:
        path = Path(value.replace("/", "\\"))
        if path.is_absolute():
            return path
        return (self.cwd / path).resolve()

    def _classify_path(self, resolved: Path) -> tuple[list[str], list[str]]:
        if not resolved.exists():
            return [], []
        if resolved.is_file():
            if resolved.suffix.lower() == ".csv":
                return [str(resolved)], []
            if resolved.suffix.lower() in {".json", ".md", ".txt", ".pdf"}:
                return [], [str(resolved)]
            return [], []

        data_paths: list[str] = []
        knowledge_paths: list[str] = []
        if (resolved / "usr_input").exists():
            usr_input = resolved / "usr_input"
            data_root = usr_input / "data"
            knowledge_root = usr_input / "thesis"
            if data_root.exists():
                data_paths.append(str(data_root))
            if knowledge_root.exists():
                knowledge_paths.append(str(knowledge_root))
            return data_paths, knowledge_paths

        lowered_parts = {part.lower() for part in resolved.parts}
        name = resolved.name.lower()
        if "data" in lowered_parts or "data" in name or "splited-data" in name or "split-data" in name:
            data_paths.append(str(resolved))
        if any(item in lowered_parts or item in name for item in ["thesis", "paper", "papers", "knowledge", "docs"]):
            knowledge_paths.append(str(resolved))
        return data_paths, knowledge_paths

    @staticmethod
    def _unique(values: list[str]) -> list[str]:
        seen: set[str] = set()
        unique: list[str] = []
        for value in values:
            if value not in seen:
                seen.add(value)
                unique.append(value)
        return unique
