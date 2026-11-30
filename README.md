# LinkTriage: Claude Code kit

Everything Claude Code needs to build LinkTriage, an AI agent for PCIe link-health triage, as a 30-day Forward Deployed Engineer portfolio project (Audit → Evals → Deployment, four weekly checkpoints).

## Prerequisites
- Claude Code, Python 3.11+, uv, git.
- An Anthropic API key for the agent's own runtime calls (`ANTHROPIC_API_KEY`).
- Optional, for real data: a Linux PC with a PCIe Gen4 slot and an NVMe drive you can margin (not the boot drive), pciutils 3.11 or later for `pcilmr`, and DMTF's Redfish Mockup Server from GitHub.

## Start
Follow KICKOFF.md: set up the git hook and your private term list, then paste the first message.

## What's inside
| Path | Purpose |
| --- | --- |
| `CLAUDE.md` | Project rules Claude Code loads every session: confidentiality, no model arithmetic, gate floor, no write tools, human-owned labels and limits |
| `docs/PLAN.md` | The 30 days: goal, build tasks and done-when test for each day |
| `.claude/skills/` | `/day`, `/checkpoint`, `/eval`, `/defend` |
| `.claude/agents/` | eval-runner, confidentiality-guard, skeptical-reviewer, synthetic-data-smith, case-study-writer |
| `.claude/settings.json` | Pre-approves test, lint and eval commands; asks before push, tag, and edits to golden labels or limits; blocks reads of private data and your term list |
| `prompts/linktriage_system.md` | The agent's runtime system prompt |
| `prompts/multiagent.md` | Planner, analyst and synthesizer prompts for the Day 20 experiment |
| `schemas/` | `run_bundle` (input) and `triage_report` (output) contracts |
| `config/` | Limit template (empty until you set it) and model ids |
| `evals/` | Golden-case format, two examples, history.csv header |
| `scripts/` | Confidentiality scan and the git pre-commit hook installer |
| `docs/` | Decisions log, case-study notes, knowledge-base rules |

## Ground rules
Public tools, your own hardware and synthetic data only. No employer or vendor confidential material, ever. Build on personal time and hardware, and review your employee invention agreement before you publish the repo.
# linktriage
