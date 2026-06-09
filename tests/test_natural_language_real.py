from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from react_agent.app.service import HarnessService
from react_agent.intake.natural_language import NaturalLanguageIntake
from react_agent.tools.real_data_adapter import adapt_real_spectral_directory
from tests.helpers import make_settings, temporary_workspace


REAL_PROMPT = (
    "\u6211\u6709\u4e09\u79cd\u67d3\u6599\uff0c\u5206\u522b\u662f\u7f57\u4e39\u660eB\uff0c9,10-\u4e8c\u82ef\u57fa\u84bd\uff0c\u9999\u8c46\u7d206\u3002\u9664\u6b64\u4e4b\u5916\uff0c"
    "\u5728./tests/test_real\u4e2d\u6709\u672c\u6b21\u5b9e\u9a8c\u6240\u80fd\u591f\u63d0\u4f9b\u7684\u5168\u90e8\u6570\u636e\uff0c\u540c\u65f6\u63d0\u4f9b\u4e86\u6570\u636e\u8bf4\u660e\u548c\u76f8\u5173\u7684\u8bba\u6587\u7528\u4f5c\u53ef\u6307\u5bfc\u77e5\u8bc6\u5e93\u3002"
    "\u8bf7\u5e2e\u6211\u7ed9\u51fa\u80fd\u591f\u8fbe\u5230CIE(0.33,0.33)\u7684\u67d3\u6599\u914d\u7f6e\u3002"
)

MISSING_DATA_PROMPT = (
    "\u6211\u6709\u4e94\u79cd\u67d3\u6599\uff1a\u7f57\u4e39\u660eb\u3001\u7f57\u4e39\u660e6G\u3001\u9999\u8c46\u7d206\u30019,10-\u4e8c\u82ef\u57fa\u84bd\u30017-\u6c28\u57fa-4-\u7532\u57fa\u9999\u8c46\u7d20\uff0c"
    "\u76ee\u6807 CIE(0.33,0.35)\u3002\u5982\u679c\u5f53\u524d\u6ca1\u6709\u8db3\u591f\u6570\u636e\uff0c\u8bf7\u5411\u6211\u8bf7\u6c42\u9700\u8981\u8865\u5145\u7684\u6587\u4ef6\u3002"
)


class NaturalLanguageRealTests(unittest.TestCase):
    def test_parse_real_prompt(self) -> None:
        parsed = NaturalLanguageIntake(Path.cwd()).parse(REAL_PROMPT)
        self.assertEqual(parsed.target_cie, (0.33, 0.33))
        self.assertEqual(set(parsed.dyes), {"rhodamine_b", "coumarin6", "dpa"})
        self.assertTrue(any("tests" in item and "data" in item for item in parsed.data_paths))
        self.assertTrue(any("thesis" in item for item in parsed.knowledge_paths))

    def test_parse_missing_data_prompt(self) -> None:
        parsed = NaturalLanguageIntake(Path.cwd()).parse(MISSING_DATA_PROMPT)
        self.assertEqual(parsed.target_cie, (0.33, 0.35))
        self.assertEqual(
            set(parsed.dyes),
            {"rhodamine_b", "rhodamine_6g", "coumarin6", "dpa", "7-amino-4-methylcoumarin"},
        )
        self.assertFalse(parsed.data_paths)
        self.assertFalse(parsed.missing)

    def test_real_data_adapter_outputs_standard_table(self) -> None:
        root = Path("tests/test_real/usr_input/data")
        with tempfile.TemporaryDirectory(dir=Path(".test_runs")) as temp:
            adapted = adapt_real_spectral_directory(
                root,
                Path(temp) / "artifacts" / "normalized",
                expected_dyes=["rhodamine_b", "dpa", "coumarin6"],
            )
            self.assertGreater(adapted.rows, 100)
            header = adapted.output_path.read_text(encoding="utf-8").splitlines()[0]
            self.assertIn("dye_id", header)
            self.assertIn("concentration_mg_ml", header)

    def test_chat_service_handles_real_prompt_offline(self) -> None:
        with temporary_workspace() as temp:
            service = HarnessService(make_settings(Path(temp)))
            result = service.create_case_from_text(REAL_PROMPT, communication_id="real_case_test")
            self.assertIn(result["status"], {"finalized", "awaiting_user_data", "processed"})
            self.assertEqual(result["case"].target_cie, (0.33, 0.33))
            self.assertTrue((Path(temp) / "communications" / "real_case_test" / "inbox").exists())
            if result["status"] == "finalized":
                self.assertTrue(result["auto_processed"]["candidates"])

    def test_chat_service_requests_data_when_prompt_has_no_paths(self) -> None:
        with temporary_workspace() as temp:
            service = HarnessService(make_settings(Path(temp)))
            result = service.create_case_from_text(MISSING_DATA_PROMPT, communication_id="need_data_test")
            self.assertEqual(result["status"], "awaiting_user_data")
            self.assertEqual(set(result["case"].dyes), {"rhodamine_b", "rhodamine_6g", "coumarin6", "dpa", "7-amino-4-methylcoumarin"})
            self.assertTrue((Path(temp) / "communications" / "need_data_test" / "outbox" / "request.md").exists())


if __name__ == "__main__":
    unittest.main()
