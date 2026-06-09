from __future__ import annotations


def frange(start: float, stop: float, step: float) -> list[float]:
    values: list[float] = []
    current = start
    while current <= stop + 1e-9:
        values.append(round(current, 6))
        current += step
    return values


def build_experiment_matrix(
    dyes: list[str],
    concentration_range: tuple[float, float] = (0.1, 0.9),
    concentration_step: float = 0.1,
    wavelength_range: tuple[int, int] = (380, 700),
    wavelength_step: int = 20,
    polarization_angles: list[int] | None = None,
    include_rows: bool = False,
) -> dict[str, object]:
    concentrations = frange(concentration_range[0], concentration_range[1], concentration_step)
    wavelengths = list(range(wavelength_range[0], wavelength_range[1] + 1, wavelength_step))
    angles = polarization_angles or [0]
    rows = [
        {
            "dye_id": dye,
            "concentration_mg_ml": concentration,
            "wavelength_nm": wavelength,
            "polarization_angle_deg": angle,
        }
        for dye in dyes
        for concentration in concentrations
        for wavelength in wavelengths
        for angle in angles
    ]
    result: dict[str, object] = {
        "dyes": dyes,
        "concentrations_mg_ml": concentrations,
        "wavelengths_nm": wavelengths,
        "polarization_angles_deg": angles,
        "row_count": len(rows),
    }
    if include_rows:
        result["rows"] = rows
    return result
