"""Tool registry. Every agent tool is read-only (CLAUDE.md rule 4)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel


@dataclass(frozen=True)
class RunContext:
    """What a tool may read for the current run."""

    bundle_dir: Path
    bundle: dict[str, Any]


Handler = Callable[[BaseModel, RunContext], BaseModel]


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_model: type[BaseModel]
    output_model: type[BaseModel]
    handler: Handler
    read_only: bool = True

    def input_schema(self) -> dict[str, Any]:
        return self.input_model.model_json_schema()

    def run(self, args: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
        parsed = self.input_model.model_validate(args)
        result = self.handler(parsed, ctx)
        if not isinstance(result, self.output_model):
            raise TypeError(f"{self.name} returned {type(result).__name__}")
        return result.model_dump(mode="json")


@dataclass
class ToolRegistry:
    _tools: dict[str, Tool] = field(default_factory=dict)

    def register(self, tool: Tool) -> None:
        if not tool.read_only:
            raise ValueError(f"refusing to register write tool {tool.name!r}")
        if tool.name in self._tools:
            raise ValueError(f"duplicate tool {tool.name!r}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return sorted(self._tools)

    def definitions(self) -> list[dict[str, Any]]:
        return [
            {"name": t.name, "description": t.description, "input_schema": t.input_schema()}
            for t in (self._tools[n] for n in self.names())
        ]


def default_registry() -> ToolRegistry:
    from linktriage.tools.completeness import TOOL as completeness

    registry = ToolRegistry()
    registry.register(completeness)
    return registry
