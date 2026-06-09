from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


def load_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", maxsplit=1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


@dataclass(slots=True)
class LLMSettings:
    mode: str = "auto"
    base_url: str | None = None
    api_key: str | None = None
    model: str | None = None
    timeout_seconds: int = 60
    max_retries: int = 2
    max_tokens: int = 900
    temperature: float = 0.2
    json_mode: bool = True

    @property
    def enabled(self) -> bool:
        return self.mode != "offline" and bool(self.api_key and self.model)


@dataclass(slots=True)
class AppSettings:
    workspace_root: Path
    cases_dir: Path
    memories_dir: Path
    genomes_dir: Path
    communications_dir: Path
    default_genome_path: Path
    env_file: Path
    llm: LLMSettings = field(default_factory=LLMSettings)
    sandbox_timeout_seconds: int = 10
    allowed_script_imports: list[str] = field(default_factory=lambda: ["csv", "json", "math", "statistics", "pathlib", "sys"])
    default_wavelength_range_nm: tuple[int, int] = (380, 700)
    default_wavelength_step_nm: int = 20
    default_concentration_range_mg_ml: tuple[float, float] = (0.1, 0.9)
    default_concentration_step_mg_ml: float = 0.1
    formula_top_k: int = 8
    formula_acceptance_error: float = 0.06
    memory_backend: str = "hybrid_jsonl_sqlite"
    memory_retrieval_top_k: int = 8
    evolution_auto_promote: bool = True
    evolution_report_dir: Path | None = None
    council_llm_strategy: str = "batch"
    natural_language_intake: bool = True
    auto_process_discovered_data: bool = True

    @classmethod
    def load(cls, config_path: Path | str = "configs/app.yaml", workspace: Path | str | None = None) -> "AppSettings":
        path = Path(config_path)
        if not path.exists():
            raise FileNotFoundError(f"config file not found: {path}")
        raw = path.read_text(encoding="utf-8")
        try:
            payload: dict[str, Any] = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"{path} must be JSON-compatible YAML in the stdlib runtime; install PyYAML for richer YAML"
            ) from exc
        root = Path(workspace) if workspace else Path(payload.get("workspace_root", "."))
        root = root.resolve()

        def under_root(value: str) -> Path:
            p = Path(value)
            return p if p.is_absolute() else root / p

        genome_config = Path(payload.get("default_genome_path", "configs/genome.yaml"))
        if not genome_config.is_absolute():
            genome_config = (Path.cwd() / genome_config).resolve()
        env_file = Path(payload.get("env_file", ".env"))
        if not env_file.is_absolute():
            env_file = (Path.cwd() / env_file).resolve()
        env_values = load_env_file(env_file)

        def env_lookup(name: str, default: str | None = None) -> str | None:
            return os.environ.get(name) or env_values.get(name) or default

        llm = LLMSettings(
            mode=str(payload.get("llm_mode", "auto")),
            base_url=env_lookup(str(payload.get("llm_base_url_env", "BASE_URL"))),
            api_key=env_lookup(str(payload.get("llm_api_key_env", "OPENAI_API_KEY"))),
            model=env_lookup(str(payload.get("llm_model_env", "MODEL"))),
            timeout_seconds=int(payload.get("llm_timeout_seconds", 60)),
            max_retries=int(payload.get("llm_max_retries", 2)),
            max_tokens=int(payload.get("llm_max_tokens", 900)),
            temperature=float(payload.get("llm_temperature", 0.2)),
            json_mode=bool(payload.get("llm_json_mode", True)),
        )
        wavelength_range = tuple(payload.get("default_wavelength_range_nm", [380, 700]))
        concentration_range = tuple(payload.get("default_concentration_range_mg_ml", [0.1, 0.9]))
        report_dir = under_root(payload.get("evolution_report_dir", "reports/evolution"))
        return cls(
            workspace_root=root,
            cases_dir=under_root(payload.get("cases_dir", "cases")),
            memories_dir=under_root(payload.get("memories_dir", "memories")),
            genomes_dir=under_root(payload.get("genomes_dir", "genomes")),
            communications_dir=under_root(payload.get("communications_dir", "communications")),
            default_genome_path=genome_config,
            env_file=env_file,
            llm=llm,
            sandbox_timeout_seconds=int(payload.get("sandbox_timeout_seconds", 10)),
            allowed_script_imports=list(payload.get("allowed_script_imports", [])),
            default_wavelength_range_nm=(int(wavelength_range[0]), int(wavelength_range[1])),
            default_wavelength_step_nm=int(payload.get("default_wavelength_step_nm", 20)),
            default_concentration_range_mg_ml=(float(concentration_range[0]), float(concentration_range[1])),
            default_concentration_step_mg_ml=float(payload.get("default_concentration_step_mg_ml", 0.1)),
            formula_top_k=int(payload.get("formula_top_k", 8)),
            formula_acceptance_error=float(payload.get("formula_acceptance_error", 0.06)),
            memory_backend=str(payload.get("memory_backend", "hybrid_jsonl_sqlite")),
            memory_retrieval_top_k=int(payload.get("memory_retrieval_top_k", 8)),
            evolution_auto_promote=bool(payload.get("evolution_auto_promote", True)),
            evolution_report_dir=report_dir,
            council_llm_strategy=str(payload.get("council_llm_strategy", "batch")),
            natural_language_intake=bool(payload.get("natural_language_intake", True)),
            auto_process_discovered_data=bool(payload.get("auto_process_discovered_data", True)),
        )

    def init_workspace(self) -> None:
        for directory in [self.cases_dir, self.memories_dir, self.genomes_dir, self.communications_dir]:
            directory.mkdir(parents=True, exist_ok=True)
        if self.evolution_report_dir:
            self.evolution_report_dir.mkdir(parents=True, exist_ok=True)
