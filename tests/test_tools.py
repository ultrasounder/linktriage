from __future__ import annotations

import pytest
from pydantic import BaseModel

from linktriage.tools import RunContext, Tool, ToolRegistry, default_registry


def test_check_completeness_stub_returns_fixed_result(ctx: RunContext) -> None:
    tool = default_registry().get("check_completeness")
    assert tool is not None
    out = tool.run({"bundle_id": "fixture-0001"}, ctx)
    assert out == {
        "bundle_id": "fixture-0001",
        "complete": True,
        "missing": [],
        "inconsistent": [],
        "stub": True,
    }


def test_registry_refuses_write_tools() -> None:
    class Empty(BaseModel):
        pass

    def handler(args: BaseModel, ctx: RunContext) -> BaseModel:
        return Empty()

    tool = Tool("set_preset", "writes", Empty, Empty, handler, read_only=False)
    with pytest.raises(ValueError, match="write tool"):
        ToolRegistry().register(tool)


def test_registry_refuses_duplicates() -> None:
    registry = default_registry()
    tool = registry.get("check_completeness")
    assert tool is not None
    with pytest.raises(ValueError, match="duplicate"):
        registry.register(tool)
