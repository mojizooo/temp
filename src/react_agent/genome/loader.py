from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from react_agent.app.settings import AppSettings
from react_agent.schemas import Genome, GenomeMutation
from react_agent.utils import to_plain, write_json


class GenomeStore:
    def __init__(self, settings: AppSettings):
        self.settings = settings

    @property
    def current_pointer(self) -> Path:
        self.settings.genomes_dir.mkdir(parents=True, exist_ok=True)
        return self.settings.genomes_dir / "current.txt"

    @property
    def previous_pointer(self) -> Path:
        self.settings.genomes_dir.mkdir(parents=True, exist_ok=True)
        return self.settings.genomes_dir / "previous.txt"

    def load_current(self) -> Genome:
        pointer = self.current_pointer
        if pointer.exists():
            path = self.settings.genomes_dir / pointer.read_text(encoding="utf-8").strip() / "genome.yaml"
            if path.exists():
                return self.load(path)
        return self.load(self.settings.default_genome_path)

    def load(self, path: Path) -> Genome:
        return Genome.from_dict(json.loads(path.read_text(encoding="utf-8")))

    def write_version(self, genome: Genome) -> Path:
        directory = self.settings.genomes_dir / genome.version
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "genome.yaml"
        write_json(path, genome)
        return path

    def apply_mutation(self, base: Genome, mutation: GenomeMutation, candidate_version: str) -> Genome:
        payload = deepcopy(to_plain(base))
        self._deep_update(payload, mutation.diff)
        payload["version"] = candidate_version
        return Genome.from_dict(payload)

    def promote(self, version: str) -> None:
        if not (self.settings.genomes_dir / version / "genome.yaml").exists():
            raise FileNotFoundError(f"candidate genome version not found: {version}")
        self.current_pointer.write_text(version, encoding="utf-8")

    def mark_previous(self, version: str) -> None:
        self.previous_pointer.write_text(version, encoding="utf-8")

    def rollback(self) -> str:
        if not self.previous_pointer.exists():
            raise FileNotFoundError("no previous genome version pointer is available")
        version = self.previous_pointer.read_text(encoding="utf-8").strip()
        if version and (self.settings.genomes_dir / version / "genome.yaml").exists():
            self.promote(version)
            return version
        if version == self.load(self.settings.default_genome_path).version:
            self.current_pointer.unlink(missing_ok=True)
            return version
        raise FileNotFoundError(f"previous genome version not found: {version}")

    @staticmethod
    def _deep_update(target: dict[str, Any], diff: dict[str, Any]) -> None:
        for key, value in diff.items():
            if isinstance(value, dict) and isinstance(target.get(key), dict):
                GenomeStore._deep_update(target[key], value)
            else:
                target[key] = value
