# Kickoff

## Once, before the first session
1. Unzip this kit into an empty folder, then run:
   ```bash
   git init && bash scripts/install-git-hooks.sh
   cp .confidential-patterns.example.txt .confidential-patterns.txt
   ```
2. Edit `.confidential-patterns.txt` (gitignored) and add your own terms: employer and product names, codenames, hostnames, internal domains, board-ID patterns.
3. `export ANTHROPIC_API_KEY=...` for the agent's own API calls.

## First message to paste into Claude Code

> You're helping me build LinkTriage, a 30-day FDE portfolio case study. Read CLAUDE.md, docs/PLAN.md, prompts/linktriage_system.md and both schemas in schemas/. Then (1) restate the non-negotiable rules in five bullets, (2) list anything in the plan that's ambiguous or that you need from me, and (3) start /day 1: propose the plan and wait for my OK before writing code.

## Every session after that
`/day N` → approve the plan → build and test → `/eval` after any prompt, tool or model change → `/checkpoint 7|14|21|30` → `/defend engineer` and `/defend vp` on Days 28–29.
