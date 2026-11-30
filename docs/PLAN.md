# LinkTriage: 30-day build plan

Each day has a goal, what to build, and the test that says it's done. `/day N` reads one section. Days 7, 14, 21 and 30 are checkpoints (`/checkpoint N`). Budget about 1.5–2 hours on weekdays and 4–5 hours on weekend days; Week 3 is the heaviest.

Contracts already in the repo: `schemas/run_bundle.schema.json` (normalized input), `schemas/triage_report.schema.json` (output), `config/limits.example.yaml` (limit template), `prompts/linktriage_system.md` (runtime prompt), `evals/golden/README.md` (case format).

---

# Week 1: build an agent that can complete a real loop

## Day 1 — Agent loop
**Goal:** prompt → model → tool call → result → next step, until a final answer or the step cap.
**Build:**
- Scaffold per the CLAUDE.md layout: `pyproject.toml` (uv), `src/linktriage/`, `tests/`, Makefile (`test`, `lint`, `eval`).
- `agent.py`: loop with `max_steps=12`, a tool registry, and `submit_report` as the only way to finish. A fake model client for tests.
- `cli.py`: `linktriage run --bundle <dir>`.
- One stub tool, `check_completeness`, returning a fixed result.
**Done when:** `make test` passes; a test proves the loop stops at 12 steps; `linktriage run` completes on a fixture with the fake model and, when `ANTHROPIC_API_KEY` is set, with the real one.

## Day 2 — Tool use
**Goal:** the model decides when to call an API and a search.
**Build:**
- `tools/inventory.py` → `get_inventory(node_id)` over Redfish (DMTF Redfish Mockup Server running locally; httpx; read-only).
- `tools/kb.py` → `search_kb(query)` over `docs/kb/` (start with keyword/BM25 search; return passages with `doc_id`).
- Tool input schemas generated from pydantic models and registered with the agent.
**Done when:** the audit log shows the model choosing each tool for the right question; one unit test per tool, including "Redfish unreachable".

## Day 3 — Guardrails
**Build:**
- Input validation: every bundle validated against `schemas/run_bundle.schema.json` before the agent sees it.
- Step cap enforced in code; tool-call allowlist.
- Output filter: reject a report that claims an action was taken, or that contains a number not present in any tool result (first version of the numeric-fidelity check).
**Done when:** tests pass for a malformed bundle (clear error), a "set the preset and re-run" request (no action claimed, approval requested), and an injected invented number (report rejected).

## Day 4 — Context and memory
**Build:**
- Decide and record in DECISIONS.md: per-run context window only; a small SQLite or JSON history store for baselines and prior runs, used only when state must outlive a run.
- `tools/history.py` → `get_history(link_id)`.
**Done when:** the DECISIONS.md entry exists; the history tool returns prior runs for a link; nothing else is persisted.

## Day 5 — Audit trail
**Build:** `audit.py` writing `runs/<run_id>/audit.jsonl`: prompt version and text, response, tool name, arguments, result, error, timestamp, model, input and output tokens. `linktriage audit <run_id>` pretty-prints a run.
**Done when:** every step of a run can be reconstructed from the log; a test asserts one log line per model call and per tool call.

## Day 6 — Real workflow
**Goal:** one link from your own PC, end to end, to a report you would sign.
**Ask Ananth** to (1) copy `config/limits.example.yaml` to `config/limits.owner.yaml` and set owner-defined values with rationale (never vendor NDA values); (2) capture a real run on his own Linux PC: `pcilmr` (pciutils 3.11 or later) on a non-boot NVMe link, `lspci -vvv` for both ends, AER counters before and after; scrub serials and hostnames; save under `data/personal/<bundle_id>/`.
**Build:**
- `engine/parse_pcilmr.py`, `engine/parse_lspci.py`, `engine/parse_aer.py` → a normalized bundle. Read `pcilmr --help` and the real capture before writing the parser.
- `engine/margins.py` (units; worst case per lane, receiver and repeat), `engine/limits.py` (gate with guard band; refuses null limits), `engine/link.py` (downtrain).
- Tools: `compute_margins`, `check_limits`, `get_link_status`, `get_aer_counters`.
- `report.py`: a one-page Markdown summary rendered from a TriageReport.
**Done when:** `linktriage run --bundle data/personal/<id>` produces a valid TriageReport and a one-page summary; engine tests cover unit conversion and worst-case selection. No suitable personal hardware: use a synthetic bundle and record that in DECISIONS.md.

## Day 7 — Checkpoint 1
Run `/checkpoint 7`, fix the gaps, and tag v0.1 after Ananth's OK.

---

# Week 2: turn the demo into a system that can recover

## Day 8 — Structured outputs
**Build:** wire `schemas/triage_report.schema.json` as the `submit_report` input schema; pydantic models in `schemas.py` mirror it.
**Done when:** every run ends in a TriageReport saved at `runs/<run_id>/report.json`.

## Day 9 — Schema validation
**Build:** validate every report with jsonschema and pydantic. Invalid → one repair turn carrying the validator's errors → still invalid → INSUFFICIENT_DATA with `escalate=true`. Enforce the gate floor here.
**Done when:** tests prove invalid output is repaired or escalated, never accepted silently, and that an upgraded verdict is rejected.

## Day 10 — Failure modes
**Build:** one test per failure mode with explicit expected behavior: missing data, malformed tool output, dead Redfish endpoint, model timeout, the same bundle submitted twice (idempotent run id), partial completion. Write `docs/failure-modes.md` mapping each mode to its behavior.
**Done when:** all failure-mode tests pass.

## Day 11 — Checkpointing
**Build:** `checkpoint.py` saves the task, messages so far, tool results, pending work and errors every 3 steps to `runs/<run_id>/checkpoint.json` with an atomic write.
**Done when:** a checkpoint round-trips in a test.

## Day 12 — Resume
**Build:** `linktriage resume <run_id>` reloads the checkpoint and continues.
**Done when:** a test interrupts a run mid-way (simulated exception) and the resumed run reaches the same verdict as an uninterrupted run with the fake model.

## Day 13 — Failure handling
**Build:** a policy table in code. Tool failure → retry, then continue with the gap noted. Bad output → repair, then escalate. Incomplete state → INSUFFICIENT_DATA. Unsafe continuation (step cap reached, repeated failures, a request to act) → stop and request human review.
**Done when:** each branch has a test.

## Day 14 — Checkpoint 2
Run `/checkpoint 14` and tag v0.2 after Ananth's OK.

---

# Week 3: make the system measurable and economically viable

## Day 15 — Retry logic
**Build:** `retry.py` used by every external call: 1, 2, 4, 8 s, capped at 16 s, with jitter and a per-call timeout; every retry logged.
**Done when:** a test against a flaky fake endpoint passes and the audit log shows the retries.

## Day 16 — Failure categories
**Build:** `evals/taxonomy.py` with missing_context, wrong_tool, wrong_record, invalid_output, unsafe_action, timeout, unit_or_criteria_error.
**Done when:** the harness assigns exactly one category to every failed case.

## Day 17 — Golden dataset
**Ask Ananth** to label every case. Build 20 cases in `evals/golden/` per its README: 7 normal, 5 edge, 3 incomplete, 2 ambiguous, 3 high_risk; at least 4 from real personal runs, the rest from the synthetic generator (use the `synthetic-data-smith` subagent).
**Done when:** all 20 exist, inputs are frozen, and Ananth has reviewed every label.

## Day 18 — Run evals
**Build:** `linktriage eval` runs every case and scores verdict, schema validity, required and forbidden tools, escalation, must-cite evidence and numeric fidelity. Output to `evals/results/<timestamp>/`, plus one row in `evals/history.csv` (git sha, prompt version, model, pass rate, per-category counts, cost per run, p50 and p95 latency).
**Done when:** `make eval` works end to end.

## Day 19 — Optimize cost
**Build:** cost per run from token counts and the current price list (record the prices used and their date). Try the cheap model for completeness checks and summaries, prompt caching for the system prompt and knowledge base, and tighter max_tokens.
**Done when:** cost per run is recorded before and after with no drop in pass rate, or the trade-off is logged in DECISIONS.md.

## Day 20 — Multi-agent, only if it helps
**Build:** the roles in `prompts/multiagent.md` (planner → margins, status/AER and inventory/firmware analysts → synthesizer), A/B against the single agent on the golden set.
**Done when:** the result and the keep-or-drop decision are in DECISIONS.md.

## Day 21 — Checkpoint 3
Run `/checkpoint 21`, tag v0.3 after Ananth's OK, and copy the evaluation numbers into `docs/case-study-notes.md`.

---

# Final week: defend the system like an FDE

## Day 22 — The pain point
**Ask Ananth** for generic timings from his own experience (no employer specifics). The `case-study-writer` subagent drafts `docs/case-study/pain-point.md`: who does the work, what takes time, where errors occur, what it costs.

## Day 23 — Why AI belongs
Draft `docs/case-study/why-ai.md`: why not just software, what stays human, where autonomy stops.

## Day 24 — Architecture
Generate an as-built diagram (Mermaid in `docs/architecture.md`) and a component table with a reason for each component.

## Day 25 — Iterations
From DECISIONS.md and history.csv, write 3–5 stories: what v1 got wrong, what failed, what changed, how the numbers moved.

## Day 26 — The evals
Write the final evaluation report: dataset, pass rate, failure categories, thresholds, open risks.

## Day 27 — Economics
Fill the value formula with the measured cost per run and Ananth's timings; show the break-even point.

## Day 28 — Rehearse: engineer
Run `/defend engineer`.

## Day 29 — Rehearse: VP
Run `/defend vp`.

## Day 30 — Final checkpoint
Write the README (what, why, how to run, results) and a 3-minute demo script, run `/checkpoint 30` with a clean confidentiality scan, and tag v1.0 after Ananth's OK.
