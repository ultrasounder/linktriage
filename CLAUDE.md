# LinkTriage: project instructions for Claude Code

## What we're building
LinkTriage is an AI agent that triages PCIe link health. Given a run bundle for one link (lane-margining results, link status, AER counters) and platform inventory from a Redfish endpoint, it returns a schema-validated TriageReport: a verdict (PASS, MARGINAL, FAIL, INSUFFICIENT_DATA), an evidence table, ranked causes, next diagnostic steps, and an optional draft escalation packet. A human approves anything that gates production, changes hardware or firmware, or leaves the team.

This is a 30-day portfolio build for a Forward Deployed Engineer job search, following an Audit → Evals → Deployment method. `docs/PLAN.md` holds the day-by-day plan. The case-study write-up lives in the owner's own doc; this repo holds the evidence: code, tests, eval history and decisions.

Owner: Ananth, a senior hardware validation and signal-integrity engineer (PCIe and DDR5 margining, Python, C). He is the domain expert. Ask him for domain judgments (labels, limits, what a pattern means); never invent them.

## Non-negotiable rules
1. **Public and personal data only.** Never ingest, paste, generate or commit employer or silicon-vendor confidential material: vendor margining tools or their output, NDA documents or pass/fail criteria, internal logs, hostnames, IP addresses, part numbers, ticket IDs, or people's names. If anything looks like it might be confidential, stop and ask. The git pre-commit hook runs `scripts/confidential_scan.py`; also run the `confidentiality-guard` subagent before commits that add data, docs, prompts or fixtures. Never open `.confidential-patterns.txt`.
2. **The model never does arithmetic on margins.** Parsing, unit conversion, margin computation, limit checks, downtrain detection and statistics are deterministic Python in `src/linktriage/engine/`, with unit tests. The LLM chooses tools, interprets and writes. Every number in a report is copied from a tool result.
3. **The deterministic gate sets the floor.** A gate verdict of FAIL, MARGINAL or INSUFFICIENT_DATA can never be upgraded by the model. The validator enforces this in code, not only in the prompt.
4. **No write tools.** Every agent tool is read-only. Anything that would change hardware or firmware settings, re-run a test, declare production readiness or contact anyone exists only as `request_human_review`.
5. **Golden labels and limits are human-owned.** Never change expected outputs in `evals/golden/` or values in `config/limits*.yaml` unless Ananth asks in this session; propose changes as a diff for him to approve.
6. **Everything is logged.** Every model call, tool call, result, error and retry goes to the JSONL audit trail with timestamp, model id and token counts.
7. **Every external call** (model API, Redfish, knowledge base) goes through `retry.py`: exponential backoff 1, 2, 4, 8 s, capped at 16 s, with jitter and a timeout.
8. **Secrets** come from environment variables (`ANTHROPIC_API_KEY`). Never print, log or commit them.

## Stack
- Python 3.11+, uv, pydantic v2, anthropic SDK, httpx, jsonschema, pyyaml, pytest, ruff, mypy (strict on `src/`).
- Model ids live in `config/models.yaml` (triage `claude-sonnet-5-5`, cheap subtasks `claude-haiku-5-5`, `claude-opus-5-5` only if evals justify it). Never hard-code a model id in logic.
- Final answer: the agent calls a `submit_report` tool whose input schema is `schemas/triage_report.schema.json`; code validates the report again before accepting it. If the API rejects a keyword in a tool input schema (for example `$ref`), generate an inlined copy at build time; the file in `schemas/` stays the contract.
- Check docs.claude.com for current SDK features (tool use, prompt caching, structured outputs) instead of guessing parameter names.
- MCP: the official MCP Python SDK (FastMCP) for `mcp_server.py` in Week 3.
- No agent frameworks (LangChain and similar) unless a DECISIONS.md entry justifies one.

## Layout
```
src/linktriage/
  agent.py          # loop: max_steps, tool dispatch, submit_report, gate-floor check
  tools/            # one module per tool; pydantic in/out; read-only
  engine/           # deterministic: parsers, units, margins, limits, link status, stats
  synth/            # seeded synthetic bundle generator with labeled faults
  schemas.py        # pydantic models mirroring schemas/*.json
  audit.py          # JSONL audit trail
  checkpoint.py     # save and resume run state
  retry.py          # backoff helper used by every external call
  kb/               # small retrieval over docs/kb/
  report.py         # one-page Markdown summary from a TriageReport
  mcp_server.py     # tools served over MCP (Week 3)
  cli.py            # linktriage run | resume | audit | eval
prompts/            # runtime prompts; bump prompt_version on every edit
schemas/            # run_bundle and triage_report JSON Schemas (contracts)
config/             # limits.example.yaml (template), limits.owner.yaml (Ananth's), models.yaml
data/
  synthetic/        # generated and committed (seeded); labels in label.json beside each bundle
  personal/         # Ananth's own pcilmr/lspci/AER captures, scrubbed
  private/          # never committed, never read (blocked in .claude/settings.json)
evals/
  golden/           # human-labeled cases (see its README)
  results/          # per-run outputs (gitignored)
  history.csv       # one row per eval run
runs/               # per-run audit logs, checkpoints, reports (gitignored)
docs/
  PLAN.md  DECISIONS.md  case-study-notes.md  kb/  checkpoints/  case-study/
```

## Commands
- `make test` → `uv run pytest -q`
- `make lint` → `uv run ruff check . && uv run mypy src`
- `make eval` → `uv run linktriage eval` (appends to `evals/history.csv`)
- `uv run linktriage run --bundle <dir> [--limit-set owner-gen4-v1]`
- `uv run linktriage resume <run_id>` · `uv run linktriage audit <run_id>`
- `python3 scripts/confidential_scan.py --staged | --all`
Create the Makefile and CLI on Day 1 if they don't exist yet.

## Domain notes (verify against real data; don't assume)
- Lane Margining at the Receiver reports timing and voltage margin in steps. Convert to UI/ps and mV with the receiver-reported step counts and maximum offsets. 1 UI = 62.5 ps at 16 GT/s and 125 ps at 8 GT/s. Label units everywhere; never mix units in one column.
- Receiver numbers: 1 = downstream-port (root-port) receiver, 6 = upstream-port (endpoint) receiver, 2–5 = retimer receivers. Store direction as `rp_rx` or `ep_rx`.
- A link's verdict is the worst case across lanes, receivers and repeats at one corner.
- Downtrain = negotiated speed or width below capability (`LnkSta` vs `LnkCap` in `lspci -vvv`).
- Eye-scan pictures are illustrations, not pass/fail evidence, unless the limit set says otherwise.
- Limits come only from `config/limits*.yaml`. Each value needs `source` and `rationale`; a null value means "not set" and the gate must refuse to run.
- For `pcilmr` options and output, read `pcilmr --help`, its man page and the real captures in `data/personal/`. Never guess a format.

## How to work
- Start each session with `/day N` and follow that day's section of `docs/PLAN.md`. Propose a short plan and wait for OK before multi-file changes.
- Test first in `engine/` and `tools/`. Keep functions small and pure; raise explicit errors.
- Log every design decision and every eval-driven change in `docs/DECISIONS.md` (date, decision, alternatives, evidence, result). They become the Day 25 "iterations" story.
- After any change to prompts, tools, models or engine, run `/eval` and report the delta against the last row of `evals/history.csv`.
- Add one line to `docs/case-study-notes.md` whenever something produces a number worth citing (timing, pass rate, cost), with its source file.
- Be concise: show diffs, test output and numbers, not essays.

## Checkpoints (`/checkpoint N`)
- Day 7 (v0.1): agent loop, two or more tools, guardrails, deliberate memory, full audit trail, one real workflow end to end.
- Day 14 (v0.2): structured output plus validation, explicit behavior per failure mode, checkpoint and resume.
- Day 21 (v0.3): retries with backoff, failure taxonomy, 20-case golden set, eval harness with history, measured cost per run.
- Day 30 (v1.0): README, case-study notes complete, demo script, clean confidentiality scan.
