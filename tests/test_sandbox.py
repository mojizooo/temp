from __future__ import annotations

import unittest
from pathlib import Path

from react_agent.sandbox.runner import SandboxRunner
from tests.helpers import make_settings, temporary_workspace


class SandboxTests(unittest.TestCase):
    def test_dangerous_import_is_rejected(self) -> None:
        with temporary_workspace() as temp:
            settings = make_settings(Path(temp))
            script = settings.cases_dir / "case_test" / "artifacts" / "scripts" / "bad.py"
            script.parent.mkdir(parents=True)
            script.write_text("import os\nos.system('echo unsafe')\n", encoding="utf-8")
            result = SandboxRunner(settings).run("case_test", script)
            self.assertEqual(result.status, "rejected")


if __name__ == "__main__":
    unittest.main()
