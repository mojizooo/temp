from __future__ import annotations

import unittest
from pathlib import Path

from react_agent.app.settings import AppSettings
from react_agent.intake.prompt_hook import PromptHookInput, PromptPreHook
from react_agent.schemas import Case, CaseBlackboard


RAW_PROMPT = (
    "\u6211\u6709\u4e09\u79cd\u67d3\u6599\uff0c\u5206\u522b\u662f\u7f57\u4e39\u660eB\uff0c"
    "9,10-\u4e8c\u82ef\u57fa\u84bd\uff0c\u9999\u8c46\u7d206\u3002"
    "\u76ee\u6807 CIE(0.33,0.33)\u3002"
)


class PromptHookTests(unittest.TestCase):
    def test_pre_prompt_hook_adds_non_authoritative_task_context(self) -> None:
        settings = AppSettings(
            workspace_root=Path.cwd(),
            cases_dir=Path("cases"),
            memories_dir=Path("memories"),
            genomes_dir=Path("genomes"),
            communications_dir=Path("communications"),
            default_genome_path=Path("configs/genome.yaml"),
            env_file=Path(".env"),
        )
        case = Case.create(target_cie=(0.33, 0.33), dyes=["rhodamine_b", "coumarin6", "dpa"], user_knowledge=RAW_PROMPT)
        board = CaseBlackboard.empty(case)
        board.slots["intake"] = {"raw_user_input": RAW_PROMPT}
        context = PromptPreHook(settings).apply(
            PromptHookInput(
                agent_id="spectral_modeling",
                output_kind="proposal",
                meeting_type="modeling_meeting",
                board=board,
                schema={"content": "object"},
                context={"role_tools": ["optimizer_tool"], "role_skills": ["mixture_formula_search"]},
            )
        )
        self.assertTrue(context["prompt_pre_hook"]["non_authoritative"])
        task_context = context["agent_task_context"]
        self.assertEqual(task_context["raw_user_input"], RAW_PROMPT)
        self.assertEqual(set(task_context["candidate_envelope"]["dyes"]), {"rhodamine_b", "coumarin6", "dpa"})
        self.assertEqual(task_context["candidate_envelope"]["target_cie"], [0.33, 0.33])
        self.assertEqual(task_context["role_profile"]["tools"], ["optimizer_tool"])
        self.assertEqual(task_context["role_profile"]["skills"], ["mixture_formula_search"])


if __name__ == "__main__":
    unittest.main()
