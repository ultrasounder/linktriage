"""Model clients. The agent depends only on the ModelClient protocol.

AnthropicClient calls the Messages API through retry.py with the SDK's own retries off,
so retry.py is the single retry layer. FakeModelClient replays scripted turns for tests
and for ``linktriage run --fake-model``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from linktriage.retry import RetryEvent, call_with_retry

RETRYABLE_STATUS = {408, 409, 429}


@dataclass(frozen=True)
class ModelResponse:
    blocks: list[dict[str, Any]]  # normalized content blocks, used by agent logic
    raw_content: list[Any]  # content exactly as returned, appended to history unchanged
    stop_reason: str | None
    model: str
    input_tokens: int
    output_tokens: int
    cache_read_input_tokens: int = 0
    cache_creation_input_tokens: int = 0


class ModelClient(Protocol):
    model: str

    def create(
        self,
        *,
        system: str,
        tools: list[dict[str, Any]],
        messages: list[dict[str, Any]],
        on_retry: Callable[[RetryEvent], None] | None = None,
    ) -> ModelResponse: ...


def is_retryable_api_error(exc: BaseException) -> bool:
    import anthropic

    if isinstance(exc, anthropic.APIConnectionError):  # includes APITimeoutError
        return True
    if isinstance(exc, anthropic.APIStatusError):
        return exc.status_code in RETRYABLE_STATUS or exc.status_code >= 500
    return False


class AnthropicClient:
    """Real client. Reads ANTHROPIC_API_KEY from the environment via the SDK."""

    def __init__(self, *, model: str, max_tokens: int, timeout_s: float) -> None:
        import anthropic

        self.model = model
        self.max_tokens = max_tokens
        self.timeout_s = timeout_s
        self._client = anthropic.Anthropic(max_retries=0)

    def create(
        self,
        *,
        system: str,
        tools: list[dict[str, Any]],
        messages: list[dict[str, Any]],
        on_retry: Callable[[RetryEvent], None] | None = None,
    ) -> ModelResponse:
        def call(timeout_s: float) -> Any:
            return self._client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=system,
                tools=tools,  # type: ignore[arg-type]
                messages=messages,  # type: ignore[arg-type]
                timeout=timeout_s,
            )

        msg = call_with_retry(
            call,
            timeout_s=self.timeout_s,
            is_retryable=is_retryable_api_error,
            on_retry=on_retry,
        )
        usage = msg.usage
        return ModelResponse(
            blocks=[b.model_dump(mode="json", exclude_none=True) for b in msg.content],
            raw_content=list(msg.content),
            stop_reason=msg.stop_reason,
            model=msg.model,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cache_read_input_tokens=usage.cache_read_input_tokens or 0,
            cache_creation_input_tokens=usage.cache_creation_input_tokens or 0,
        )


@dataclass
class FakeModelClient:
    """Replays scripted assistant turns. Each turn is a list of content blocks.

    ``repeat_last=True`` keeps returning the final turn, which is how tests drive the
    loop into its step cap.
    """

    turns: Sequence[list[dict[str, Any]]]
    model: str = "fake-model"
    repeat_last: bool = False
    calls: list[list[dict[str, Any]]] = field(default_factory=list)

    def create(
        self,
        *,
        system: str,
        tools: list[dict[str, Any]],
        messages: list[dict[str, Any]],
        on_retry: Callable[[RetryEvent], None] | None = None,
    ) -> ModelResponse:
        index = len(self.calls)
        self.calls.append(list(messages))
        if index >= len(self.turns):
            if not self.repeat_last or not self.turns:
                raise RuntimeError("FakeModelClient ran out of scripted turns")
            index = len(self.turns) - 1
        blocks = [dict(b) for b in self.turns[index]]
        uses_tool = any(b.get("type") == "tool_use" for b in blocks)
        return ModelResponse(
            blocks=blocks,
            raw_content=blocks,
            stop_reason="tool_use" if uses_tool else "end_turn",
            model=self.model,
            input_tokens=0,
            output_tokens=0,
        )


def tool_use(block_id: str, name: str, tool_input: dict[str, Any]) -> dict[str, Any]:
    return {"type": "tool_use", "id": block_id, "name": name, "input": tool_input}


def demo_script(bundle_id: str, link_id: str) -> list[list[dict[str, Any]]]:
    """Two scripted turns: check completeness, then submit an INSUFFICIENT_DATA report.

    Day 1 has no margin, limit, link or AER tools, so the honest answer is
    INSUFFICIENT_DATA with escalation.
    """
    report = {
        "schema_version": "1.0",
        "bundle_id": bundle_id,
        "link_id": link_id,
        "verdict": "INSUFFICIENT_DATA",
        "gate_verdict": "INSUFFICIENT_DATA",
        "confidence": 0.0,
        "escalate": True,
        "summary": (
            "INSUFFICIENT_DATA: margin, limit, link-status and AER tools are not built yet, "
            "so no verdict can be given."
        ),
        "evidence": [],
        "hypotheses": [],
        "missing_data": ["margins", "limit check", "link status", "AER counters"],
        "questions": [],
        "next_steps": [],
        "approvals_requested": [],
        "citations": [{"id": "c1", "type": "tool_call", "ref": "fake_tu_1"}],
    }
    return [
        [tool_use("fake_tu_1", "check_completeness", {"bundle_id": bundle_id})],
        [tool_use("fake_tu_2", "submit_report", report)],
    ]
