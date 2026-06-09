from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from react_agent.utils import new_id, utc_now


class HumanRequestStatus(str, Enum):
    OPEN = "open"
    PARTIALLY_FULFILLED = "partially_fulfilled"
    FULFILLED = "fulfilled"
    CANCELLED = "cancelled"


REQUIRED_MEASUREMENT_COLUMNS = [
    "dye_id",
    "concentration_mg_ml",
    "wavelength_nm",
    "absorbance",
]


@dataclass(slots=True)
class HumanDataRequest:
    case_id: str
    required_artifacts: list[str]
    schema: dict[str, Any]
    unit_requirements: dict[str, str]
    experiment_matrix: dict[str, Any]
    human_instructions: str
    resume_token: str
    request_id: str = field(default_factory=lambda: new_id("req"))
    created_at: str = field(default_factory=utc_now)
    status: HumanRequestStatus = HumanRequestStatus.OPEN

    def __post_init__(self) -> None:
        if isinstance(self.status, str):
            self.status = HumanRequestStatus(self.status)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "HumanDataRequest":
        return cls(
            case_id=payload["case_id"],
            required_artifacts=list(payload.get("required_artifacts", [])),
            schema=dict(payload.get("schema", {})),
            unit_requirements=dict(payload.get("unit_requirements", {})),
            experiment_matrix=dict(payload.get("experiment_matrix", {})),
            human_instructions=payload["human_instructions"],
            resume_token=payload["resume_token"],
            request_id=payload.get("request_id", new_id("req")),
            created_at=payload.get("created_at", utc_now()),
            status=payload.get("status", HumanRequestStatus.OPEN),
        )


@dataclass(slots=True)
class DataValidationReport:
    status: str
    format: str
    rows: int
    missing_columns: list[str] = field(default_factory=list)
    missing_dyes: list[str] = field(default_factory=list)
    missing_concentrations: dict[str, list[float]] = field(default_factory=dict)
    wavelength_range: tuple[float | None, float | None] = (None, None)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.status == "ok"
