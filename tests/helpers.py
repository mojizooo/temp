from __future__ import annotations

from pathlib import Path

from react_agent.app.settings import AppSettings


def temporary_workspace():
    import tempfile

    repository = Path(__file__).resolve().parents[1]
    root = repository / ".test_runs"
    root.mkdir(exist_ok=True)
    return tempfile.TemporaryDirectory(dir=root)


def make_settings(root: Path) -> AppSettings:
    repository = Path(__file__).resolve().parents[1]
    return AppSettings(
        workspace_root=root,
        cases_dir=root / "cases",
        memories_dir=root / "memories",
        genomes_dir=root / "genomes",
        communications_dir=root / "communications",
        default_genome_path=repository / "configs" / "genome.yaml",
        env_file=repository / ".env",
        sandbox_timeout_seconds=5,
        allowed_script_imports=["csv", "json", "math", "statistics", "pathlib", "sys"],
        default_wavelength_range_nm=(380, 700),
        default_wavelength_step_nm=20,
        default_concentration_range_mg_ml=(0.1, 0.9),
        default_concentration_step_mg_ml=0.1,
        formula_top_k=8,
        formula_acceptance_error=0.06,
        evolution_report_dir=root / "reports" / "evolution",
    )
