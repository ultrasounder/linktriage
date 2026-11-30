from __future__ import annotations

import json
from typing import Any

import pytest

from linktriage.model_client import demo_script
from linktriage.schemas import inline_refs, report_tool_schema, validate_bundle, validate_report


def _keys(node: Any) -> set[str]:
    if isinstance(node, dict):
        return set(node) | {k for v in node.values() for k in _keys(v)}
    if isinstance(node, list):
        return {k for v in node for k in _keys(v)}
    return set()


def test_tool_schema_has_no_refs_or_defs() -> None:
    keys = _keys(report_tool_schema())
    assert "$ref" not in keys and "$defs" not in keys and "$schema" not in keys


def test_inlined_schema_keeps_sibling_description() -> None:
    gate = report_tool_schema()["properties"]["gate_verdict"]
    assert gate["enum"] == ["PASS", "MARGINAL", "FAIL", "INSUFFICIENT_DATA"]
    assert "Floor" in gate["description"]


def test_inline_refs_rejects_recursion() -> None:
    schema = {
        "$defs": {"a": {"items": {"$ref": "#/$defs/a"}}},
        "properties": {"x": {"$ref": "#/$defs/a"}},
    }
    with pytest.raises(ValueError, match="recursive"):
        inline_refs(schema)


def test_demo_report_is_valid(bundle: dict[str, Any]) -> None:
    report = demo_script(bundle["bundle_id"], bundle["link_id"])[1][0]["input"]
    assert validate_report(report) == []


def test_report_validation_catches_bad_verdict(bundle: dict[str, Any]) -> None:
    report = demo_script(bundle["bundle_id"], bundle["link_id"])[1][0]["input"]
    errors = validate_report({**report, "verdict": "OK"})
    assert len(errors) == 1 and errors[0].startswith("verdict:")


def test_inlined_and_original_schema_agree(bundle: dict[str, Any]) -> None:
    from jsonschema import Draft202012Validator

    report = demo_script(bundle["bundle_id"], bundle["link_id"])[1][0]["input"]
    inlined = Draft202012Validator(report_tool_schema())
    bad = {**report, "evidence": [{"id": "e1"}]}
    assert inlined.is_valid(report)
    assert not inlined.is_valid(bad)
    assert validate_report(bad)
    json.dumps(report_tool_schema())  # serializable for the API


def test_fixture_bundle_matches_contract(bundle: dict[str, Any]) -> None:
    assert validate_bundle(bundle) == []
