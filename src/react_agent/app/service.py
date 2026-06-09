from __future__ import annotations

from pathlib import Path

from react_agent.app.settings import AppSettings
from react_agent.blackboard.store import EventStore
from react_agent.communication.folder import CommunicationFolder
from react_agent.council.orchestrator import CouncilOrchestrator
from react_agent.evolution.lab import EvolutionLab
from react_agent.formula.optimizer import FormulaOptimizer
from react_agent.human_loop.resume import HumanLoopService
from react_agent.intake.natural_language import NaturalLanguageIntake, ParsedUserTask
from react_agent.memory.store import MemoryStore
from react_agent.sandbox.pipeline import DataPipeline
from react_agent.schemas import ArtifactKind, Case, EventType
from react_agent.tools.artifact_tool import ArtifactTool
from react_agent.tools.general import discover_files, summarize_knowledge_files
from react_agent.tools.real_data_adapter import adapt_real_spectral_directory
from react_agent.utils import to_plain


class HarnessService:
    def __init__(self, settings: AppSettings):
        self.settings = settings
        self.settings.init_workspace()
        self.events = EventStore(settings)
        self.council = CouncilOrchestrator(settings, self.events)
        self.human_loop = HumanLoopService(settings, self.events)
        self.pipeline = DataPipeline(settings, self.events)
        self.optimizer = FormulaOptimizer(settings, self.events)
        self.memory = MemoryStore(settings, self.events)
        self.communications = CommunicationFolder(settings)
        self.artifacts = ArtifactTool(settings, self.events)

    def create_case(
        self,
        target_cie: tuple[float, float],
        dyes: list[str],
        user_knowledge: str | None = None,
        auto_plan: bool = True,
    ):
        case = Case.create(target_cie=target_cie, dyes=dyes, user_knowledge=user_knowledge)
        self.events.create_case(case)
        request = None
        if auto_plan:
            _, request = self.council.run_experiment_design(case.case_id)
            self.human_loop.suspend_case(case.case_id, request)
        return case, request

    def resume_case(self, case_or_token: str, data_path: Path) -> dict:
        report, normalized, artifact = self.human_loop.resume_case(case_or_token, data_path)
        case_id = artifact.case_id
        result: dict = {
            "case_id": case_id,
            "validation_report": report,
            "artifact": artifact,
            "normalized_rows": len(normalized),
        }
        if not report.ok:
            result["status"] = "awaiting_user_data"
            return result
        validation_meeting = self.council.run_data_validation_meeting(case_id)
        result["data_validation_decision"] = validation_meeting.decision
        if validation_meeting.decision.next_action in {"request_user_data", "needs_more_data"}:
            result["status"] = self.events.replay(case_id).case.status.value
            return result
        sandbox_result, output_artifacts = self.pipeline.normalize_latest_raw(case_id)
        result["sandbox_result"] = sandbox_result
        result["normalized_artifacts"] = output_artifacts
        if sandbox_result.status != "ok":
            result["status"] = "sandbox_failed"
            return result
        modeling_meeting = self.council.run_modeling_meeting(case_id)
        result["modeling_decision"] = modeling_meeting.decision
        candidates = self.optimizer.recommend(case_id, top_k=self.settings.formula_top_k)
        decision = self.council.run_formula_review(case_id)
        memory = self.memory.write_case_summary(case_id)
        self.council.run_reflection_meeting(case_id)
        result.update(
            {
                "status": self.events.replay(case_id).case.status.value,
                "candidates": candidates,
                "decision": decision,
                "memory": memory,
            }
        )
        return result

    def create_case_from_text(self, text: str, communication_id: str | None = None) -> dict:
        parsed = NaturalLanguageIntake(Path.cwd()).parse(text)
        if parsed.missing:
            return {
                "status": "needs_clarification",
                "parsed": to_plain(parsed),
                "message": f"缺少必要信息：{', '.join(parsed.missing)}",
            }
        knowledge_text = parsed.original_text
        knowledge_files = self._knowledge_files(parsed)
        if knowledge_files:
            knowledge_text += "\n\n[knowledge_summary]\n" + summarize_knowledge_files(knowledge_files)
        discovered_files = [
            to_plain(item)
            for path in parsed.data_paths + parsed.knowledge_paths
            for item in discover_files(Path(path))[:20]
        ]
        case, _ = self.create_case(parsed.target_cie, parsed.dyes, knowledge_text, auto_plan=False)  # type: ignore[arg-type]
        self._write_intake_slots(case.case_id, parsed, discovered_files)
        _, request = self.council.run_experiment_design(case.case_id)
        self.human_loop.suspend_case(case.case_id, request)
        record = self.communications.create(
            case_id=case.case_id,
            resume_token=request.resume_token if request else None,
            communication_id=communication_id or parsed.communication_id,
        )
        self.communications.update_index(record)
        self.communications.write_message(
            record.communication_id,
            "request.md",
            request.human_instructions if request else "任务已创建。",
        )
        payload: dict = {
            "status": "awaiting_user_data",
            "case": case,
            "parsed": parsed,
            "communication": record,
            "human_data_request": request,
            "discovered_files": discovered_files,
        }
        if parsed.data_paths and self.settings.auto_process_discovered_data:
            payload["auto_processed"] = self.process_real_data_directory(case.case_id, Path(parsed.data_paths[0]))
            payload["status"] = payload["auto_processed"].get("status", "processed")
        return payload

    def process_real_data_directory(self, case_id: str, data_root: Path) -> dict:
        board = self.events.replay(case_id)
        artifact_root = self.settings.cases_dir / case_id / "artifacts"
        adapted = adapt_real_spectral_directory(data_root, artifact_root / "normalized", expected_dyes=board.case.dyes)
        normalized_artifact = self.artifacts.register_existing(
            case_id,
            adapted.output_path,
            ArtifactKind.NORMALIZED_DATA,
            metadata={"source_root": str(data_root), "adapter": "real_data_adapter", "rows": adapted.rows},
        )
        report_artifact = self.artifacts.register_existing(
            case_id,
            adapted.report_path,
            ArtifactKind.REPORT,
            metadata={"source_root": str(data_root), "adapter": "real_data_adapter"},
        )
        accepted = adapted.rows > 0 and not any(item.startswith("missing expected") for item in adapted.warnings)
        self.events.append_type(
            case_id,
            EventType.USER_DATA_RECEIVED,
            {
                "artifact_ids": [normalized_artifact.artifact_id, report_artifact.artifact_id],
                "checksum": normalized_artifact.checksum,
                "format": "real_spectral_directory",
                "accepted": accepted,
                "validation_report": {
                    "status": "ok" if accepted else "partial",
                    "format": "real_spectral_directory",
                    "rows": adapted.rows,
                    "warnings": adapted.warnings,
                    "source_files": adapted.source_files,
                    "skipped_files": adapted.skipped_files,
                },
            },
            actor="real_data_adapter",
        )
        self.events.append_type(
            case_id,
            EventType.SANDBOX_RUN_COMPLETED,
            {
                "script_plan_ref": None,
                "script_ref": "real_data_adapter",
                "output_refs": [normalized_artifact.artifact_id],
                "report_ref": report_artifact.artifact_id,
                "log_refs": [],
                "status": "ok" if adapted.rows else "error",
                "returncode": 0 if adapted.rows else 1,
                "warnings": adapted.warnings,
                "error": None if adapted.rows else "no rows produced",
            },
            actor="real_data_adapter",
        )
        if not accepted:
            return {"status": "awaiting_user_data", "adapter": to_plain(adapted)}
        data_validation = self.council.run_data_validation_meeting(case_id)
        modeling = self.council.run_modeling_meeting(case_id)
        candidates = self.optimizer.recommend(case_id, top_k=self.settings.formula_top_k)
        decision = self.council.run_formula_review(case_id)
        memory = self.memory.write_case_summary(case_id)
        self.council.run_reflection_meeting(case_id)
        return {
            "status": self.events.replay(case_id).case.status.value,
            "adapter": to_plain(adapted),
            "normalized_artifact": normalized_artifact,
            "report_artifact": report_artifact,
            "data_validation_decision": data_validation.decision,
            "modeling_decision": modeling.decision,
            "candidates": candidates,
            "decision": decision,
            "memory": memory,
        }

    def resume_communication(self, communication_id: str) -> dict:
        record = self.communications.load(communication_id)
        if not record.case_id:
            raise ValueError(f"communication {communication_id} is not bound to a case")
        inbox_files = self.communications.inbox_files(communication_id)
        if not inbox_files:
            return {
                "status": "awaiting_user_data",
                "communication": record,
                "message": "inbox 中没有可处理文件。",
            }
        root = self.communications.root(communication_id) / "inbox"
        csv_files = [path for path in inbox_files if path.suffix.lower() == ".csv"]
        if len(csv_files) == 1 and self._looks_like_standard_csv(csv_files[0]):
            return self.resume_case(record.resume_token or record.case_id, csv_files[0])
        return self.process_real_data_directory(record.case_id, root)

    def evolve(self):
        return EvolutionLab(self.settings, self.events).evolve()

    def _write_intake_slots(self, case_id: str, parsed: ParsedUserTask, discovered_files: list[dict]) -> None:
        updates = {
            "intake.raw_user_input": parsed.original_text,
            "intake.task_envelope": to_plain(parsed),
            "intake.data_paths": parsed.data_paths,
            "intake.knowledge_paths": parsed.knowledge_paths,
            "intake.communication_id": parsed.communication_id,
            "intake.dye_labels": parsed.dye_labels,
            "intake.discovered_files": discovered_files,
        }
        for slot_path, value in updates.items():
            self.events.append_type(
                case_id,
                EventType.BLACKBOARD_SLOT_UPDATED,
                {"slot_path": slot_path, "new_value": value},
                actor="natural_language_intake",
            )

    def _knowledge_files(self, parsed: ParsedUserTask) -> list[Path]:
        files: list[Path] = []
        for item in parsed.knowledge_paths:
            path = Path(item)
            if path.is_file():
                files.append(path)
            elif path.is_dir():
                files.extend([p for p in path.rglob("*") if p.suffix.lower() in {".md", ".txt", ".json"}][:10])
        return files

    @staticmethod
    def _looks_like_standard_csv(path: Path) -> bool:
        try:
            first = path.read_text(encoding="utf-8-sig").splitlines()[0].lower()
        except Exception:
            return False
        return all(column in first for column in ["dye_id", "concentration_mg_ml", "wavelength_nm", "absorbance"])
