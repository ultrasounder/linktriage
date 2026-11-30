"""Load model settings from config/models.yaml. Model ids never live in code."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict

from linktriage.paths import CONFIG_DIR


class ModelsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    triage: str
    cheap: str
    escalation: str
    max_tokens: int
    request_timeout_s: float


def load_models_config(path: Path | None = None) -> ModelsConfig:
    path = path or CONFIG_DIR / "models.yaml"
    with path.open() as fh:
        data = yaml.safe_load(fh)
    return ModelsConfig.model_validate(data)
