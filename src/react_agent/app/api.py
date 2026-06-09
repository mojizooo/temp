from __future__ import annotations

from react_agent.app.service import HarnessService
from react_agent.app.settings import AppSettings


def create_service(config_path: str = "configs/app.yaml", workspace: str | None = None) -> HarnessService:
    """Framework-neutral API factory; a web adapter can wrap this service later."""
    return HarnessService(AppSettings.load(config_path, workspace=workspace))
