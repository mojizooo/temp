from __future__ import annotations

import unittest
from pathlib import Path

from react_agent.tools.validator import load_measurements, validate_measurements


class ValidatorTests(unittest.TestCase):
    def test_missing_column_is_reported(self) -> None:
        path = Path(__file__).resolve().parents[1] / "examples" / "golden_cases" / "bad_schema.csv"
        data_format, rows = load_measurements(path)
        report, _ = validate_measurements(rows, ["A"], data_format=data_format)
        self.assertFalse(report.ok)
        self.assertIn("wavelength_nm", report.missing_columns)


if __name__ == "__main__":
    unittest.main()
