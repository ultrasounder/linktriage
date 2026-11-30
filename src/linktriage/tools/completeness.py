"""check_completeness: Day 1 stub returning a fixed result. Real checks arrive with the
engine (Day 3 input validation, Day 6 parsers)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from linktriage.tools import RunContext, Tool


class CompletenessInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bundle_id: str = Field(min_length=1, description="Bundle to check")


class CompletenessOutput(BaseModel):
    bundle_id: str
    complete: bool
    missing: list[str]
    inconsistent: list[str]
    stub: bool = Field(description="True while this tool returns a fixed result")


def check_completeness(args: BaseModel, ctx: RunContext) -> BaseModel:
    assert isinstance(args, CompletenessInput)
    return CompletenessOutput(
        bundle_id=args.bundle_id, complete=True, missing=[], inconsistent=[], stub=True
    )


TOOL = Tool(
    name="check_completeness",
    description=(
        "Report missing or inconsistent fields in a run bundle. Always call it first. Read-only."
    ),
    input_model=CompletenessInput,
    output_model=CompletenessOutput,
    handler=check_completeness,
)
