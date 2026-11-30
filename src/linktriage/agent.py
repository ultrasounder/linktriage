"""The agent loop: prompt -> model -> tool call -> result -> next step.

A run ends only when the model calls submit_report with a report that passes schema
validation, or when the step cap is reached. One step is one model call. Tools come
from the registry (the allowlist); anything else gets an error result.
"""

from __future__ import annotations

import functools
import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import ValidationError

from linktriage.audit import AuditLog
from linktriage.model_client import ModelClient
from linktriage.paths import PROMPTS_DIR
from linktriage.retry import RetryEvent
from linktriage.schemas import report_tool_schema, validate_report
from linktriage.tools import RunContext, ToolRegistry

MAX_STEPS = 12
SUBMIT_REPORT = "submit_report"
NO_TOOL_NUDGE = "Finish by calling submit_report with a TriageReport. Write no prose."

RunStatus = Literal["submitted", "step_cap_reached", "refused", "max_tokens"]


@dataclass(frozen=True)
class SystemPrompt:
    text: str
    version: str
    sha256: str


def load_system_prompt(name: str = "linktriage_system.md") -> SystemPrompt:
    text = (PROMPTS_DIR / name).read_text(encoding="utf-8")
    match = re.search(r"prompt_version:\s*([\w.\-]+)", text)
    if match is None:
        raise ValueError(f"{name} has no prompt_version marker")
    return SystemPrompt(text, match.group(1), hashlib.sha256(text.encode()).hexdigest())


@dataclass
class RunResult:
    status: RunStatus
    steps: int
    report: dict[str, Any] | None = None
    tool_calls: list[str] = field(default_factory=list)


def submit_report_definition() -> dict[str, Any]:
    return {
        "name": SUBMIT_REPORT,
        "description": (
            "Submit the final TriageReport. Calling it ends the run if the report is valid; "
            "if not, you get the validation errors back and must fix them."
        ),
        "input_schema": report_tool_schema(),
    }


class Agent:
    def __init__(
        self,
        *,
        client: ModelClient,
        registry: ToolRegistry,
        audit: AuditLog,
        prompt: SystemPrompt,
        max_steps: int = MAX_STEPS,
    ) -> None:
        if max_steps < 1:
            raise ValueError("max_steps must be at least 1")
        self.client = client
        self.registry = registry
        self.audit = audit
        self.prompt = prompt
        self.max_steps = max_steps
        self.tool_definitions = [*registry.definitions(), submit_report_definition()]

    def run(self, request: str, ctx: RunContext) -> RunResult:
        messages: list[dict[str, Any]] = [{"role": "user", "content": request}]
        result = RunResult(status="step_cap_reached", steps=0)
        self.audit.write(
            "run_start",
            request=request,
            model=self.client.model,
            prompt_version=self.prompt.version,
            prompt_sha256=self.prompt.sha256,
            max_steps=self.max_steps,
            tools=[t["name"] for t in self.tool_definitions],
        )
        for step in range(1, self.max_steps + 1):
            result.steps = step
            response = self.client.create(
                system=self.prompt.text,
                tools=self.tool_definitions,
                messages=messages,
                on_retry=functools.partial(self._log_retry, step),
            )
            self.audit.write(
                "model_call",
                step=step,
                model=response.model,
                prompt_version=self.prompt.version,
                stop_reason=response.stop_reason,
                input_tokens=response.input_tokens,
                output_tokens=response.output_tokens,
                cache_read_input_tokens=response.cache_read_input_tokens,
                cache_creation_input_tokens=response.cache_creation_input_tokens,
                content=response.blocks,
            )
            messages.append({"role": "assistant", "content": response.raw_content})

            if response.stop_reason == "refusal":
                result.status = "refused"
                break
            if response.stop_reason == "max_tokens":
                result.status = "max_tokens"
                break

            tool_uses = [b for b in response.blocks if b.get("type") == "tool_use"]
            if not tool_uses:
                messages.append({"role": "user", "content": NO_TOOL_NUDGE})
                continue

            tool_results = []
            for use in tool_uses:
                content, is_error, accepted = self._dispatch(step, use, ctx)
                result.tool_calls.append(use["name"])
                if accepted is not None:
                    result.report = accepted
                    result.status = "submitted"
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": use["id"],
                        "content": content,
                        "is_error": is_error,
                    }
                )
            messages.append({"role": "user", "content": tool_results})
            if result.status == "submitted":
                break

        self.audit.write("run_end", status=result.status, steps=result.steps)
        return result

    def _log_retry(self, step: int, event: RetryEvent) -> None:
        self.audit.write(
            "retry", step=step, attempt=event.attempt, delay_s=event.delay_s, error=event.error
        )

    def _dispatch(
        self, step: int, use: dict[str, Any], ctx: RunContext
    ) -> tuple[str, bool, dict[str, Any] | None]:
        """Run one tool call. Returns (result text, is_error, accepted report or None)."""
        name, args = use["name"], use.get("input", {})
        accepted: dict[str, Any] | None = None
        if name == SUBMIT_REPORT:
            errors = validate_report(args)
            if errors:
                payload: dict[str, Any] = {"accepted": False, "errors": errors}
            else:
                payload = {"accepted": True}
                accepted = args
            is_error = bool(errors)
        else:
            tool = self.registry.get(name)
            if tool is None:
                payload = {"error": f"unknown tool {name!r}", "allowed": self.registry.names()}
                is_error = True
            else:
                try:
                    payload = tool.run(args, ctx)
                    is_error = False
                except ValidationError as exc:
                    payload = {"error": "invalid arguments", "details": exc.errors()}
                    is_error = True
        self.audit.write(
            "tool_call",
            step=step,
            tool_use_id=use["id"],
            tool=name,
            arguments=args,
            result=payload,
            is_error=is_error,
        )
        return json.dumps(payload, default=str), is_error, accepted
