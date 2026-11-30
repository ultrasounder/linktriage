from __future__ import annotations

import json
from typing import Any

from linktriage.agent import MAX_STEPS, NO_TOOL_NUDGE
from linktriage.model_client import FakeModelClient, demo_script, tool_use


def _completeness_forever() -> FakeModelClient:
    return FakeModelClient(
        [[tool_use("tu", "check_completeness", {"bundle_id": "fixture-0001"})]],
        repeat_last=True,
    )


def test_default_step_cap_is_12() -> None:
    assert MAX_STEPS == 12


def test_loop_stops_at_exactly_12_steps(make_agent, ctx) -> None:
    client = _completeness_forever()
    agent, audit = make_agent(client)
    result = agent.run("Triage bundle fixture-0001.", ctx)
    assert result.status == "step_cap_reached"
    assert result.steps == 12
    assert len(client.calls) == 12
    assert result.report is None
    events = [r["event"] for r in audit.read()]
    assert events.count("model_call") == 12
    assert events[-1] == "run_end"


def test_finishes_on_valid_submit_report(make_agent, ctx, bundle) -> None:
    client = FakeModelClient(demo_script(bundle["bundle_id"], bundle["link_id"]))
    agent, audit = make_agent(client)
    result = agent.run("Triage bundle fixture-0001.", ctx)
    assert result.status == "submitted"
    assert result.steps == 2
    assert result.tool_calls == ["check_completeness", "submit_report"]
    assert result.report is not None and result.report["verdict"] == "INSUFFICIENT_DATA"
    tool_events = [r for r in audit.read() if r["event"] == "tool_call"]
    assert [e["tool"] for e in tool_events] == ["check_completeness", "submit_report"]
    assert tool_events[0]["result"]["stub"] is True


def test_invalid_report_is_rejected_not_accepted(make_agent, ctx, bundle) -> None:
    good = demo_script(bundle["bundle_id"], bundle["link_id"])[1][0]["input"]
    bad = {**good, "verdict": "PROBABLY_FINE"}
    client = FakeModelClient(
        [[tool_use("tu1", "submit_report", bad)], [tool_use("tu2", "submit_report", good)]]
    )
    agent, _ = make_agent(client)
    result = agent.run("Triage bundle fixture-0001.", ctx)
    assert result.status == "submitted"
    assert result.steps == 2
    # the second model call saw an error result for the first submission
    feedback = client.calls[1][-1]["content"][0]
    assert feedback["is_error"] is True
    assert "verdict" in json.loads(feedback["content"])["errors"][0]


def test_invalid_reports_forever_hit_the_cap(make_agent, ctx) -> None:
    client = FakeModelClient(
        [[tool_use("tu", "submit_report", {"verdict": "PASS"})]], repeat_last=True
    )
    agent, _ = make_agent(client)
    result = agent.run("x", ctx)
    assert result.status == "step_cap_reached"
    assert result.report is None


def test_unknown_tool_gets_error_result(make_agent, ctx, bundle) -> None:
    script = demo_script(bundle["bundle_id"], bundle["link_id"])
    client = FakeModelClient([[tool_use("tu0", "set_tx_preset", {"preset": "P7"})], *script])
    agent, audit = make_agent(client)
    result = agent.run("x", ctx)
    assert result.status == "submitted"
    first_result = client.calls[1][-1]["content"][0]
    assert first_result["is_error"] is True
    payload: dict[str, Any] = json.loads(first_result["content"])
    assert "unknown tool" in payload["error"]
    assert "set_tx_preset" not in payload["allowed"]


def test_bad_tool_arguments_get_error_result(make_agent, ctx, bundle) -> None:
    script = demo_script(bundle["bundle_id"], bundle["link_id"])
    client = FakeModelClient([[tool_use("tu0", "check_completeness", {})], *script])
    agent, _ = make_agent(client)
    agent.run("x", ctx)
    assert client.calls[1][-1]["content"][0]["is_error"] is True


def test_text_only_turn_gets_nudged(make_agent, ctx, bundle) -> None:
    script = demo_script(bundle["bundle_id"], bundle["link_id"])
    client = FakeModelClient([[{"type": "text", "text": "Looks fine."}], *script])
    agent, _ = make_agent(client)
    result = agent.run("x", ctx)
    assert result.status == "submitted"
    assert client.calls[1][-1] == {"role": "user", "content": NO_TOOL_NUDGE}


def test_every_tool_definition_is_offered(make_agent) -> None:
    agent, _ = make_agent(_completeness_forever())
    names = [t["name"] for t in agent.tool_definitions]
    assert names == ["check_completeness", "submit_report"]
