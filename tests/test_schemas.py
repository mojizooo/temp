from __future__ import annotations

import unittest

from react_agent.schemas import Case


class CaseSchemaTests(unittest.TestCase):
    def test_case_rejects_invalid_target(self) -> None:
        with self.assertRaises(ValueError):
            Case.create((1.4, 0.2), ["A"])

    def test_case_rejects_duplicate_dyes(self) -> None:
        with self.assertRaises(ValueError):
            Case.create((0.3, 0.3), ["A", "A"])


if __name__ == "__main__":
    unittest.main()
