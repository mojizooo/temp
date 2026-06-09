from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

from react_agent.intake.natural_language import DYE_ALIASES


CONCENTRATION_COLUMNS = [0.05, 0.045, 0.04, 0.035, 0.03, 0.025, 0.02, 0.015, 0.01, 0.005]
RATIO_COLUMNS = [0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1]

FILENAME_DYE_MAP = {
    "rhodamine_b": "rhodamine_b",
    "rhodamine_6g": "rhodamine_6g",
    "coumarin6": "coumarin6",
    "dpa": "dpa",
    "7-amino-4-methylcoumarin": "7-amino-4-methylcoumarin",
}


@dataclass(slots=True)
class AdaptedDataset:
    output_path: Path
    report_path: Path
    rows: int
    source_files: list[str] = field(default_factory=list)
    skipped_files: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def canonical_dye_name(value: str) -> str:
    text = value.strip()
    if text in DYE_ALIASES:
        return DYE_ALIASES[text]
    lowered = text.lower().replace(" ", "_").replace("-", "_")
    return FILENAME_DYE_MAP.get(lowered, lowered)


def infer_single_dye_from_filename(path: Path) -> str | None:
    stem = path.stem.lower()
    if not stem.endswith("-conc") and not stem.endswith("_conc") and "conc" not in stem:
        return None
    prefix = stem.replace("-conc", "").replace("_conc", "")
    if "mixture" in prefix or "ratios" in prefix or "ratio" in prefix:
        return None
    return canonical_dye_name(prefix)


def find_real_abs_files(root: Path) -> list[Path]:
    if root.is_file() and root.suffix.lower() == ".csv":
        return [root]
    candidates: list[Path] = []
    for base in [root, root / "splited-data", root / "data" / "splited-data", root / "usr_input" / "data" / "splited-data"]:
        abs_dir = base / "abs"
        if abs_dir.exists():
            candidates.extend(sorted(abs_dir.glob("*conc.csv")))
    if not candidates:
        candidates.extend(sorted(root.rglob("abs/*conc.csv")))
    return candidates


def adapt_real_spectral_directory(root: Path, output_dir: Path, expected_dyes: list[str] | None = None) -> AdaptedDataset:
    expected = {canonical_dye_name(dye) for dye in (expected_dyes or [])}
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "measurements_standard.csv"
    report_path = output_dir.parent / "reports" / "real_data_adapter_report.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    rows = 0
    source_files: list[str] = []
    skipped: list[str] = []
    warnings: list[str] = []
    files = find_real_abs_files(root)
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "case_id",
                "dye_id",
                "concentration_mg_ml",
                "wavelength_nm",
                "absorbance",
                "polarization_angle_deg",
                "replicate_id",
                "source_artifact_id",
            ],
        )
        writer.writeheader()
        for path in files:
            dye = infer_single_dye_from_filename(path)
            if not dye:
                skipped.append(str(path))
                continue
            if expected and dye not in expected:
                skipped.append(str(path))
                continue
            source_files.append(str(path))
            with path.open("r", encoding="utf-8-sig", newline="") as data:
                reader = csv.reader(data)
                for raw in reader:
                    if not raw or len(raw) < 2:
                        continue
                    try:
                        wavelength = float(raw[0])
                    except ValueError:
                        continue
                    for index, value in enumerate(raw[1:]):
                        if index >= len(CONCENTRATION_COLUMNS):
                            break
                        try:
                            absorbance = float(value)
                        except ValueError:
                            continue
                        if wavelength < 380 or wavelength > 780:
                            continue
                        writer.writerow(
                            {
                                "case_id": "",
                                "dye_id": dye,
                                "concentration_mg_ml": CONCENTRATION_COLUMNS[index],
                                "wavelength_nm": wavelength,
                                "absorbance": max(0.0, absorbance),
                                "polarization_angle_deg": "",
                                "replicate_id": "",
                                "source_artifact_id": path.name,
                            }
                        )
                        rows += 1
    missing = sorted(expected - {infer_single_dye_from_filename(Path(item)) or "" for item in source_files})
    if missing:
        warnings.append(f"missing expected dye files: {', '.join(missing)}")
    if rows == 0:
        warnings.append("adapter produced no rows; check data directory and filename conventions")
    report_path.write_text(
        "\n".join(
            [
                "# Real Data Adapter Report",
                "",
                f"- Source root: `{root}`",
                f"- Output rows: `{rows}`",
                f"- Source files: `{len(source_files)}`",
                f"- Skipped files: `{len(skipped)}`",
                "",
                "## Source Files",
                *[f"- {item}" for item in source_files],
                "",
                "## Warnings",
                *[f"- {item}" for item in warnings],
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return AdaptedDataset(output_path, report_path, rows, source_files, skipped, warnings)
