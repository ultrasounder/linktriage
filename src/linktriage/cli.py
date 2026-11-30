"""linktriage run | resume | audit | eval"""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from linktriage.agent import Agent, RunResult, load_system_prompt
from linktriage.audit import AuditLog
from linktriage.config import load_models_config
from linktriage.model_client import AnthropicClient, FakeModelClient, ModelClient, demo_script
from linktriage.paths import RUNS_DIR
from linktriage.tools import RunContext, default_registry

DEFAULT_LIMIT_SET = "owner-gen4-v1"
NOT_BUILT = {"resume": "Day 12", "audit": "Day 5", "eval": "Day 18"}


def load_bundle(bundle_dir: Path) -> dict[str, Any]:
    path = bundle_dir / "bundle.json"
    if not path.is_file():
        raise FileNotFoundError(f"no bundle.json in {bundle_dir}")
    with path.open(encoding="utf-8") as fh:
        bundle: dict[str, Any] = json.load(fh)
    for key in ("bundle_id", "link_id"):
        if not isinstance(bundle.get(key), str) or not bundle[key]:
            raise ValueError(f"bundle.json is missing {key}")
    return bundle


def new_run_id() -> str:
    return f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:6]}"


def run_command(
    bundle_dir: Path,
    limit_set: str,
    *,
    fake_model: bool,
    runs_dir: Path = RUNS_DIR,
    client: ModelClient | None = None,
) -> tuple[str, RunResult]:
    bundle = load_bundle(bundle_dir)
    if client is None:
        if fake_model:
            client = FakeModelClient(demo_script(bundle["bundle_id"], bundle["link_id"]))
        else:
            if not os.environ.get("ANTHROPIC_API_KEY"):
                raise RuntimeError("ANTHROPIC_API_KEY is not set (or use --fake-model)")
            cfg = load_models_config()
            client = AnthropicClient(
                model=cfg.triage, max_tokens=cfg.max_tokens, timeout_s=cfg.request_timeout_s
            )
    run_id = new_run_id()
    run_dir = runs_dir / run_id
    audit = AuditLog(run_dir / "audit.jsonl", run_id)
    agent = Agent(
        client=client, registry=default_registry(), audit=audit, prompt=load_system_prompt()
    )
    request = f"Triage bundle {bundle['bundle_id']} using limit set {limit_set}."
    result = agent.run(request, RunContext(bundle_dir=bundle_dir, bundle=bundle))
    if result.report is not None:
        (run_dir / "report.json").write_text(json.dumps(result.report, indent=2) + "\n")
    return run_id, result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="linktriage", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="triage one bundle")
    run.add_argument("--bundle", type=Path, required=True, help="bundle folder with bundle.json")
    run.add_argument("--limit-set", default=DEFAULT_LIMIT_SET)
    run.add_argument("--fake-model", action="store_true", help="use the scripted fake model")
    resume = sub.add_parser("resume", help="resume a run (Day 12)")
    resume.add_argument("run_id")
    audit = sub.add_parser("audit", help="print a run's audit trail (Day 5)")
    audit.add_argument("run_id")
    sub.add_parser("eval", help="run the golden set (Day 18)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command in NOT_BUILT:
        print(
            f"linktriage {args.command}: not built yet ({NOT_BUILT[args.command]})", file=sys.stderr
        )
        return 2
    try:
        run_id, result = run_command(
            args.bundle, args.limit_set, fake_model=args.fake_model, runs_dir=RUNS_DIR
        )
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    summary = {"run_id": run_id, "status": result.status, "steps": result.steps}
    if result.report is not None:
        summary["verdict"] = result.report["verdict"]
    print(json.dumps(summary))
    return 0 if result.status == "submitted" else 1


if __name__ == "__main__":
    raise SystemExit(main())
