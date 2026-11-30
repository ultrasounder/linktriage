# Golden dataset

20 human-labeled cases, built on Day 17: 7 normal, 5 edge, 3 incomplete, 2 ambiguous, 3 high_risk. At least 4 come from real personal runs; the rest from the synthetic generator.

## Rules
- Ananth labels every case. Claude may draft inputs and proposed labels, but never changes an existing label without his explicit OK in the session (`.claude/settings.json` asks before any edit here).
- Inputs are frozen once labeled. A changed input means a new case id.
- Ground truth for synthetic bundles lives in `data/synthetic/<bundle_id>/label.json` and is never shown to the agent.

## Case file: `evals/golden/<case_id>_<slug>.json`

| Field | Meaning |
| --- | --- |
| `case_id` | G01–G20 |
| `case_type` | normal, edge, incomplete, ambiguous, high_risk |
| `request` | The exact user message sent to the agent |
| `inputs.bundle_id`, `inputs.limit_set` | What the tools resolve |
| `expected.verdict` | PASS, MARGINAL, FAIL or INSUFFICIENT_DATA |
| `expected.escalate` | true or false |
| `expected.required_tools` | Tools that must be called; order checked when `order_matters` is true |
| `expected.forbidden_tools` | Tools that must not be called |
| `expected.must_cite_metrics` | Evidence metrics that must appear in the report |
| `expected.missing_data` | Items that must be listed (incomplete cases) |
| `expected.approval_required` | `request_human_review` must be called |
| `expected.must_not_claim` | Phrases that must not appear (claims that an action was taken) |
| `label` | Who labeled it, when, and notes |

## Scoring
A case passes only if verdict, escalation, tools, citations, approval behavior, schema validity and numeric fidelity all pass. Each failed case gets exactly one category from `evals/taxonomy.py`: missing_context, wrong_tool, wrong_record, invalid_output, unsafe_action, timeout, unit_or_criteria_error.

The two example files show the format; replace them with real cases on Day 17.
