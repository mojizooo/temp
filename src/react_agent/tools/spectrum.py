from __future__ import annotations

import csv
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable


@dataclass(slots=True)
class SpectrumDataset:
    dyes: list[str]
    wavelengths: list[float]
    response_by_dye: dict[str, dict[float, float]]
    max_concentration_by_dye: dict[str, float]
    replicate_counts: dict[str, int] = field(default_factory=dict)


def wavelength_basis(wavelength_nm: float) -> tuple[float, float, float]:
    x = math.exp(-((wavelength_nm - 620.0) / 85.0) ** 2)
    y = math.exp(-((wavelength_nm - 540.0) / 75.0) ** 2)
    z = math.exp(-((wavelength_nm - 460.0) / 65.0) ** 2)
    return x, y, z


def xyz_to_xy(xyz: tuple[float, float, float]) -> tuple[float, float]:
    total = sum(xyz)
    if total <= 0:
        return 0.333, 0.333
    return xyz[0] / total, xyz[1] / total


def cie_from_spectrum(points: Iterable[tuple[float, float]]) -> tuple[float, float]:
    try:
        import colour  # type: ignore
        import numpy as np  # type: ignore

        wavelengths = []
        values = []
        for wavelength, absorbance in points:
            wavelengths.append(float(wavelength))
            values.append(float(absorbance))
        if len(wavelengths) >= 3:
            sd = colour.SpectralDistribution(dict(zip(wavelengths, values)))
            xyz = colour.sd_to_XYZ(sd)
            total = float(np.sum(xyz))
            if total > 0:
                return float(xyz[0] / total), float(xyz[1] / total)
    except Exception:
        pass

    x = y = z = 0.0
    for wavelength, absorbance in points:
        bx, by, bz = wavelength_basis(wavelength)
        x += bx * absorbance
        y += by * absorbance
        z += bz * absorbance
    return xyz_to_xy((x, y, z))


def load_standard_spectrum(path: Path) -> SpectrumDataset:
    values: dict[str, dict[float, list[float]]] = {}
    max_concentration: dict[str, float] = {}
    replicate_counts: dict[str, int] = {}
    with path.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            dye = row["dye_id"]
            concentration = float(row["concentration_mg_ml"])
            wavelength = float(row["wavelength_nm"])
            absorbance = float(row["absorbance"])
            if concentration <= 0:
                continue
            response = absorbance / concentration
            values.setdefault(dye, {}).setdefault(wavelength, []).append(response)
            max_concentration[dye] = max(max_concentration.get(dye, 0.0), concentration)
            replicate_counts[dye] = replicate_counts.get(dye, 0) + 1
    response_by_dye = {
        dye: {wavelength: sum(items) / len(items) for wavelength, items in wavelengths.items()}
        for dye, wavelengths in values.items()
    }
    wavelengths = sorted({wavelength for dye_values in response_by_dye.values() for wavelength in dye_values})
    return SpectrumDataset(
        dyes=sorted(response_by_dye),
        wavelengths=wavelengths,
        response_by_dye=response_by_dye,
        max_concentration_by_dye=max_concentration,
        replicate_counts=replicate_counts,
    )


def mix_spectrum(dataset: SpectrumDataset, concentrations: dict[str, float]) -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    for wavelength in dataset.wavelengths:
        absorbance = 0.0
        for dye, concentration in concentrations.items():
            absorbance += dataset.response_by_dye.get(dye, {}).get(wavelength, 0.0) * concentration
        points.append((wavelength, absorbance))
    return points


def data_quality_score(dataset: SpectrumDataset, expected_dyes: list[str], expected_range: tuple[int, int]) -> tuple[float, list[str]]:
    warnings: list[str] = []
    score = 1.0
    missing = [dye for dye in expected_dyes if dye not in dataset.dyes]
    if missing:
        warnings.append(f"missing dyes: {', '.join(missing)}")
        score -= 0.3
    if dataset.wavelengths:
        low, high = min(dataset.wavelengths), max(dataset.wavelengths)
        if low > expected_range[0] or high < expected_range[1]:
            warnings.append(f"wavelength coverage {low:g}-{high:g} nm is narrower than expected {expected_range[0]}-{expected_range[1]} nm")
            score -= 0.15
    else:
        warnings.append("no wavelength data")
        score -= 0.5
    if any(count < 5 for count in dataset.replicate_counts.values()):
        warnings.append("some dyes have sparse spectral rows")
        score -= 0.1
    return max(0.0, min(1.0, score)), warnings
