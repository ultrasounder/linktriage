from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from linktriage import cli
from linktriage.schemas import validate_report

from .conftest import FIXTURE_DIR


def test_run_with_fake_model_completes(tmp_path: Path) -> None:
    run_id, result = cli.run_command(
        FIXTURE_DIR, "owner-gen4-v1", fake_model=True, runs_dir=tmp_path
    )
    assert result.status == "submitted"
    report = json.loads((tmp_path / run_id / "report.json").read_text())
    assert validate_report(report) == []
    lines = (tmp_path / run_id / "audit.jsonl").read_text().splitlines()
    assert json.loads(lines[0])["event"] == "run_start"


def test_main_fake_model_exit_code(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys) -> None:
    monkeypatch.setattr(cli, "RUNS_DIR", tmp_path)
    code = cli.main(["run", "--bundle", str(FIXTURE_DIR), "--fake-model"])
    out = json.loads(capsys.readouterr().out)
    assert code == 0
    assert out["status"] == "submitted" and out["verdict"] == "INSUFFICIENT_DATA"
    assert (tmp_path / out["run_id"] / "report.json").is_file()


def test_missing_bundle_is_a_clear_error(tmp_path: Path, capsys) -> None:
    code = cli.main(["run", "--bundle", str(tmp_path), "--fake-model"])
    assert code == 2
    assert "no bundle.json" in capsys.readouterr().err


def test_real_model_without_key_is_a_clear_error(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    code = cli.main(["run", "--bundle", str(FIXTURE_DIR)])
    assert code == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err


@pytest.mark.parametrize("command", [["resume", "x"], ["audit", "x"], ["eval"]])
def test_unbuilt_commands_say_which_day(command: list[str], capsys) -> None:
    assert cli.main(command) == 2
    assert "Day" in capsys.readouterr().err


@pytest.mark.live
@pytest.mark.skipif(not os.environ.get("ANTHROPIC_API_KEY"), reason="ANTHROPIC_API_KEY not set")
def test_run_with_real_model(tmp_path: Path) -> None:
    run_id, result = cli.run_command(
        FIXTURE_DIR, "owner-gen4-v1", fake_model=False, runs_dir=tmp_path
    )
    assert result.status == "submitted", result
    assert result.report is not None
    assert validate_report(result.report) == []
