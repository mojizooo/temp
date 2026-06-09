from __future__ import annotations

import unittest
from pathlib import Path

from react_agent.app.service import HarnessService
from tests.helpers import make_settings, temporary_workspace


class EndToEndTests(unittest.TestCase):
    def test_create_suspend_resume_model_memory_and_evolve(self) -> None:
        repository = Path(__file__).resolve().parents[1]
        source = repository / "examples" / "golden_cases" / "linear_uv_vis.csv"
        with temporary_workspace() as temp:
            service = HarnessService(make_settings(Path(temp)))
            case, request = service.create_case((0.36, 0.33), ["A", "B"])
            self.assertIsNotNone(request)
            suspended = service.events.replay(case.case_id)
            self.assertEqual(suspended.case.status.value, "awaiting_user_data")
            result = service.resume_case(request.resume_token, source)  # type: ignore[union-attr]
            self.assertIn(result["status"], {"finalized", "awaiting_user_data"})
            self.assertTrue(result["candidates"])
            replay = service.events.verify_chain(case.case_id)
            self.assertTrue(replay.ok)
            self.assertTrue(service.memory.search("A B formula"))
            mutation, score, promoted = service.evolve()
            self.assertTrue(mutation.diff)
            self.assertGreaterEqual(score.score, 0.0)
            self.assertIsInstance(promoted, str)


if __name__ == "__main__":
    unittest.main()
