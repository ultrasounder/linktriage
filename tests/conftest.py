from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from linktriage.agent import Agent, load_system_prompt
from linktriage.audit import AuditLog
from linktriage.model_client import FakeModelClient
from linktriage.tools import RunContext, default_registry

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "fixture-0001"


@pytest.fixture
def bundle() -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURE_DIR / "bundle.json").read_text())
    return data


@pytest.fixture
def ctx(bundle: dict[str, Any]) -> RunContext:
    return RunContext(bundle_dir=FIXTURE_DIR, bundle=bundle)


@pytest.fixture
def make_agent(tmp_path: Path):
    def _make(client: FakeModelClient, max_steps: int = 12) -> tuple[Agent, AuditLog]:
        audit = AuditLog(tmp_path / "audit.jsonl", "test-run")
        agent = Agent(
            client=client,
            registry=default_registry(),
            audit=audit,
            prompt=load_system_prompt(),
            max_steps=max_steps,
        )
        return agent, audit

    return _make
