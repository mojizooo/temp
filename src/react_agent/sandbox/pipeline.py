from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from react_agent.app.settings import AppSettings
from react_agent.blackboard.store import EventStore
from react_agent.memory.store import MemoryStore
from react_agent.sandbox.runner import SandboxRunner
from react_agent.schemas import ArtifactKind, EventType, MemoryRecord
from react_agent.tools.artifact_tool import ArtifactTool
from react_agent.utils import to_plain, write_json


@dataclass(slots=True)
class ScriptPlan:
    purpose: str
    input_artifact_ids: list[str]
    expected_output_files: list[str]
    allowed_imports: list[str]
    validation_checks: list[str]
    failure_handling: str
    dependencies: list[str] = field(default_factory=list)


PARSER_SCRIPT = r'''
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path


def load_rows(path: Path):
    if path.suffix.lower() == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            return [dict(row) for row in csv.DictReader(handle)]
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for measurement in payload.get("measurements", []):
        base = {
            "dye_id": measurement.get("dye_id"),
            "concentration_mg_ml": measurement.get("concentration_mg_ml"),
            "polarization_angle_deg": measurement.get("polarization_angle_deg"),
            "replicate_id": measurement.get("replicate_id"),
        }
        for point in measurement.get("spectrum", []):
            row = dict(base)
            row.update(point)
            rows.append(row)
    return rows


def main():
    raw_path = Path(sys.argv[1]).resolve()
    output_path = Path(sys.argv[2]).resolve()
    case_id = sys.argv[3]
    source_artifact_id = sys.argv[4]
    root = Path.cwd().resolve()
    if root not in raw_path.parents or root not in output_path.parents:
        raise SystemExit("path outside sandbox root")
    rows = load_rows(raw_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "case_id",
        "dye_id",
        "concentration_mg_ml",
        "wavelength_nm",
        "absorbance",
        "polarization_angle_deg",
        "replicate_id",
        "source_artifact_id",
    ]
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({
                "case_id": case_id,
                "dye_id": str(row.get("dye_id", "")).strip(),
                "concentration_mg_ml": float(row["concentration_mg_ml"]),
                "wavelength_nm": float(row["wavelength_nm"]),
                "absorbance": float(row["absorbance"]),
                "polarization_angle_deg": row.get("polarization_angle_deg") or "",
                "replicate_id": row.get("replicate_id") or "",
                "source_artifact_id": source_artifact_id,
            })
    print(f"normalized_rows={len(rows)}")


if __name__ == "__main__":
    main()
'''.lstrip()


class DataPipeline:
    def __init__(self, settings: AppSettings, events: EventStore):
        self.settings = settings
        self.events = events
        self.artifacts = ArtifactTool(settings, events)
        self.runner = SandboxRunner(settings)
        self.memory = MemoryStore(settings, events)

    def normalize_latest_raw(self, case_id: str):
        board = self.events.replay(case_id)
        raw_artifacts = [item for item in board.artifacts if item["kind"] == ArtifactKind.RAW_DATA.value]
        if not raw_artifacts:
            raise ValueError("no raw user data artifact registered")
        raw_artifact = raw_artifacts[-1]
        root = self.settings.cases_dir / case_id / "artifacts"
        raw_path = root / raw_artifact["path"]
        script_path = root / "scripts" / "parse_and_validate_001.py"
        output_path = root / "normalized" / "measurements_standard.csv"
        plan = ScriptPlan(
            purpose="Parse user CSV/JSON UV-Vis data and normalize to the internal measurement schema.",
            input_artifact_ids=[raw_artifact["artifact_id"]],
            expected_output_files=[str(output_path.relative_to(root))],
            allowed_imports=["csv", "json", "pathlib", "sys"],
            validation_checks=[
                "required columns or JSON measurements exist",
                "numeric fields can be parsed",
                "output stays inside case artifact root",
            ],
            failure_handling="Exit non-zero with stderr; do not modify raw data.",
            dependencies=["python-stdlib"],
        )
        plan_path = root / "scripts" / "parse_and_validate_001.plan.json"
        write_json(plan_path, plan)
        plan_artifact = self.artifacts.register_existing(case_id, plan_path, ArtifactKind.SCRIPT, metadata={"kind": "script_plan"})
        script_path.parent.mkdir(parents=True, exist_ok=True)
        script_path.write_text(PARSER_SCRIPT, encoding="utf-8")
        script_artifact = self.artifacts.register_existing(case_id, script_path, ArtifactKind.SCRIPT, metadata={"purpose": "standardize user UV/Vis data"})
        result = self.runner.run(
            case_id,
            script_path,
            [str(raw_path), str(output_path), case_id, raw_artifact["artifact_id"]],
        )
        log_artifacts = [
            self.artifacts.register_existing(case_id, result.stdout_path, ArtifactKind.LOG),
            self.artifacts.register_existing(case_id, result.stderr_path, ArtifactKind.LOG),
        ]
        output_artifacts = []
        if output_path.exists():
            output_artifacts.append(self.artifacts.register_existing(case_id, output_path, ArtifactKind.NORMALIZED_DATA))
        quality_report = root / "reports" / "sandbox_run_report.md"
        quality_report.parent.mkdir(parents=True, exist_ok=True)
        quality_report.write_text(
            self._render_run_report(case_id, plan, result.status, result.returncode, output_artifacts),
            encoding="utf-8",
        )
        report_artifact = self.artifacts.register_existing(case_id, quality_report, ArtifactKind.REPORT)
        self.events.append_type(
            case_id,
            EventType.SANDBOX_RUN_COMPLETED,
            {
                "script_plan_ref": plan_artifact.artifact_id,
                "script_ref": script_artifact.artifact_id,
                "output_refs": [artifact.artifact_id for artifact in output_artifacts],
                "report_ref": report_artifact.artifact_id,
                "log_refs": [artifact.artifact_id for artifact in log_artifacts],
                "status": result.status,
                "returncode": result.returncode,
                "warnings": result.warnings,
                "error": result.error,
            },
            actor="sandbox_runner",
        )
        if result.status == "ok":
            self.write_procedural_memory(case_id, script_artifact.artifact_id)
        return result, output_artifacts

    def write_procedural_memory(self, case_id: str, script_artifact_id: str) -> None:
        memory_dir = self.settings.memories_dir / "procedural"
        memory_dir.mkdir(parents=True, exist_ok=True)
        path = memory_dir / f"{case_id}_parse_and_validate.json"
        payload = {
            "case_id": case_id,
            "script_artifact_id": script_artifact_id,
            "summary": "CSV/JSON UV-Vis measurements normalized into the internal standard table.",
            "input_schema": "csv/json measurement rows",
            "output_schema": "measurements_standard.csv",
            "quality_score": 0.8,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        self.memory.write(
            MemoryRecord(
                memory_type="procedural",
                case_id=case_id,
                title="Reusable UV-Vis parser and normalizer",
                summary="CSV/JSON UV-Vis measurements normalized into measurements_standard.csv with path confinement.",
                content=payload,
                tags=["procedural", "sandbox", "uv_vis", "parser"],
                evidence_refs=[script_artifact_id],
                quality_score=0.82,
            )
        )

    @staticmethod
    def _render_run_report(case_id: str, plan: ScriptPlan, status: str, returncode: int, output_artifacts: list) -> str:
        lines = [
            "# Sandbox Run Report",
            "",
            f"- Case: `{case_id}`",
            f"- Purpose: {plan.purpose}",
            f"- Status: `{status}`",
            f"- Return code: `{returncode}`",
            f"- Outputs: {', '.join(artifact.artifact_id for artifact in output_artifacts) or 'none'}",
            "",
            "## Validation Checks",
        ]
        lines.extend(f"- {item}" for item in plan.validation_checks)
        return "\n".join(lines) + "\n"
