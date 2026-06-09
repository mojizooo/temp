from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from react_agent.schemas.human import REQUIRED_MEASUREMENT_COLUMNS, DataValidationReport


def load_measurements(path: Path) -> tuple[str, list[dict[str, Any]]]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            return "csv", [dict(row) for row in csv.DictReader(handle)]
    if suffix == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows: list[dict[str, Any]] = []
        for measurement in payload.get("measurements", []):
            base = {
                "dye_id": measurement.get("dye_id"),
                "concentration_mg_ml": measurement.get("concentration_mg_ml"),
                "polarization_angle_deg": measurement.get("polarization_angle_deg"),
                "replicate_id": measurement.get("replicate_id"),
            }
            for point in measurement.get("spectrum", []):
                row = dict(base)
                row.update(point)
                rows.append(row)
        return "json", rows
    raise ValueError(f"unsupported data format: {suffix}")


def normalize_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "dye_id": str(row.get("dye_id", "")).strip(),
        "concentration_mg_ml": float(row["concentration_mg_ml"]),
        "wavelength_nm": float(row["wavelength_nm"]),
        "absorbance": float(row["absorbance"]),
        "polarization_angle_deg": None if row.get("polarization_angle_deg") in (None, "") else float(row["polarization_angle_deg"]),
        "replicate_id": None if row.get("replicate_id") in (None, "") else str(row["replicate_id"]),
    }


def validate_measurements(
    rows: list[dict[str, Any]],
    expected_dyes: list[str],
    expected_concentrations: list[float] | None = None,
    wavelength_range: tuple[int, int] = (380, 700),
    data_format: str = "csv",
) -> tuple[DataValidationReport, list[dict[str, Any]]]:
    if not rows:
        return DataValidationReport(status="error", format=data_format, rows=0, errors=["data file has no measurement rows"]), []
    columns = set().union(*(row.keys() for row in rows))
    missing_columns = [column for column in REQUIRED_MEASUREMENT_COLUMNS if column not in columns]
    if missing_columns:
        return DataValidationReport(
            status="error",
            format=data_format,
            rows=len(rows),
            missing_columns=missing_columns,
            errors=[f"missing required columns: {', '.join(missing_columns)}"],
        ), []

    normalized: list[dict[str, Any]] = []
    errors: list[str] = []
    for index, row in enumerate(rows, start=2):
        try:
            item = normalize_row(row)
            if item["concentration_mg_ml"] <= 0:
                raise ValueError("concentration must be > 0")
            if item["wavelength_nm"] <= 0:
                raise ValueError("wavelength must be > 0")
            if item["absorbance"] < 0:
                raise ValueError("absorbance must be >= 0")
            normalized.append(item)
        except (KeyError, TypeError, ValueError) as exc:
            errors.append(f"row {index}: {exc}")

    observed_dyes = {row["dye_id"] for row in normalized}
    missing_dyes = [dye for dye in expected_dyes if dye not in observed_dyes]
    missing_concentrations: dict[str, list[float]] = {}
    if expected_concentrations:
        for dye in expected_dyes:
            observed = {round(row["concentration_mg_ml"], 6) for row in normalized if row["dye_id"] == dye}
            missing = [value for value in expected_concentrations if round(value, 6) not in observed]
            if missing:
                missing_concentrations[dye] = missing

    wavelengths = [row["wavelength_nm"] for row in normalized]
    low = min(wavelengths) if wavelengths else None
    high = max(wavelengths) if wavelengths else None
    warnings: list[str] = []
    if low is not None and (low > wavelength_range[0] or high is not None and high < wavelength_range[1]):
        warnings.append(f"wavelength coverage is {low:g}-{high:g} nm, expected {wavelength_range[0]}-{wavelength_range[1]} nm")

    status = "ok" if not errors and not missing_dyes else "partial"
    return DataValidationReport(
        status=status,
        format=data_format,
        rows=len(rows),
        missing_dyes=missing_dyes,
        missing_concentrations=missing_concentrations,
        wavelength_range=(low, high),
        errors=errors,
        warnings=warnings,
    ), normalized
