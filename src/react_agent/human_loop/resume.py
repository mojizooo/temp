from __future__ import annotations

from pathlib import Path

from react_agent.app.settings import AppSettings
from react_agent.blackboard.store import EventStore
from react_agent.schemas import EventType, HumanDataRequest
from react_agent.schemas.human import REQUIRED_MEASUREMENT_COLUMNS
from react_agent.tools import ArtifactTool, build_experiment_matrix, load_measurements, validate_measurements
from react_agent.utils import new_id, read_json, to_plain, write_json


class HumanLoopService:
    def __init__(self, settings: AppSettings, events: EventStore):
        self.settings = settings
        self.events = events
        self.artifacts = ArtifactTool(settings, events)

    @property
    def token_index_path(self) -> Path:
        return self.settings.cases_dir / "resume_tokens.json"

    def create_request(self, case_id: str) -> HumanDataRequest:
        board = self.events.replay(case_id)
        matrix = build_experiment_matrix(
            board.case.dyes,
            concentration_range=self.settings.default_concentration_range_mg_ml,
            concentration_step=self.settings.default_concentration_step_mg_ml,
            wavelength_range=self.settings.default_wavelength_range_nm,
            wavelength_step=self.settings.default_wavelength_step_nm,
        )
        token = new_id("resume")
        request = HumanDataRequest(
            case_id=case_id,
            required_artifacts=["uv_vis_measurements_csv_or_json"],
            schema={
                "format": "csv",
                "required_columns": REQUIRED_MEASUREMENT_COLUMNS,
                "optional_columns": ["polarization_angle_deg", "replicate_id"],
            },
            unit_requirements={
                "concentration_mg_ml": "mg/ml",
                "wavelength_nm": "nm",
                "absorbance": "non-negative absorbance or UV value",
            },
            experiment_matrix=matrix,
            human_instructions=(
                "请提交 CSV 或 JSON。CSV 必填列：dye_id, concentration_mg_ml, "
                "wavelength_nm, absorbance；建议覆盖每种染料、默认浓度梯度和 380-700 nm 波段。"
            ),
            resume_token=token,
        )
        return request

    def suspend_case(self, case_id: str, request: HumanDataRequest | None = None) -> HumanDataRequest:
        request = request or self.create_request(case_id)
        self.events.append_type(case_id, EventType.USER_DATA_REQUESTED, {"request": to_plain(request)}, actor="chair")
        board = self.events.replay(case_id)
        snapshot_hash = board.snapshot_hash
        self.events.append_type(
            case_id,
            EventType.CASE_SUSPENDED,
            {"reason": "awaiting user UV/Vis data", "resume_token": request.resume_token, "snapshot_hash": snapshot_hash},
            actor="chair",
        )
        index = read_json(self.token_index_path, default={}) or {}
        index[request.resume_token] = case_id
        write_json(self.token_index_path, index)
        return request

    def resolve_case_id(self, case_or_token: str) -> str:
        if (self.settings.cases_dir / case_or_token).exists():
            return case_or_token
        index = read_json(self.token_index_path, default={}) or {}
        if case_or_token in index:
            return str(index[case_or_token])
        raise KeyError(f"cannot resolve case id or resume token: {case_or_token}")

    def resume_case(self, case_or_token: str, data_path: Path):
        case_id = self.resolve_case_id(case_or_token)
        board = self.events.replay(case_id)
        request_payload = board.slots.get("human_data_request", {})
        # The MVP treats the full concentration grid as recommended coverage.
        # Hard-gating on every requested concentration would reject useful partial
        # single-dye spectra during early demonstrations.
        concentrations = None
        artifact = self.artifacts.ingest_user_file(case_id, data_path)
        raw_path = self.settings.cases_dir / case_id / "artifacts" / artifact.path
        data_format, rows = load_measurements(raw_path)
        report, normalized = validate_measurements(
            rows,
            expected_dyes=board.case.dyes,
            expected_concentrations=concentrations,
            wavelength_range=self.settings.default_wavelength_range_nm,
            data_format=data_format,
        )
        self.events.append_type(
            case_id,
            EventType.USER_DATA_RECEIVED,
            {
                "artifact_ids": [artifact.artifact_id],
                "checksum": artifact.checksum,
                "format": data_format,
                "accepted": report.ok,
                "validation_report": to_plain(report),
            },
            actor="user",
        )
        return report, normalized, artifact
