from __future__ import annotations

import unittest
from pathlib import Path

from react_agent.blackboard.store import EventStore
from react_agent.schemas import Case
from tests.helpers import make_settings, temporary_workspace


class EventStoreTests(unittest.TestCase):
    def test_replay_and_chain_verification(self) -> None:
        with temporary_workspace() as temp:
            events = EventStore(make_settings(Path(temp)))
            case = Case.create((0.32, 0.34), ["A", "B"])
            events.create_case(case)
            snapshot = events.blackboard.snapshot_path(case.case_id)
            snapshot.unlink()
            board = events.replay(case.case_id)
            report = events.verify_chain(case.case_id)
            self.assertEqual(board.case.case_id, case.case_id)
            self.assertTrue(report.ok)
            self.assertEqual(report.checked_events, 1)


if __name__ == "__main__":
    unittest.main()
