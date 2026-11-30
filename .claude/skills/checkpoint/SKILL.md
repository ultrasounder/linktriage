---
name: checkpoint
description: Verify a LinkTriage weekly checkpoint (7, 14, 21 or 30) with concrete evidence
argument-hint: "[7|14|21|30]"
disable-model-invocation: true
---
Verify the Day $ARGUMENTS checkpoint.

1. Read the Day $ARGUMENTS section of docs/PLAN.md and the checkpoint list in CLAUDE.md.
2. For each criterion, find concrete evidence: test names, files, CLI output, audit-log lines, eval rows. Run whatever needs running.
3. Ask the skeptical-reviewer subagent to challenge the evidence and the code against CLAUDE.md's non-negotiable rules.
4. Run `python3 scripts/confidential_scan.py --all`.
5. Output a table: criterion | evidence | met, partial or missing. Then list the fixes needed, smallest first.
6. Save the table to docs/checkpoints/day-$ARGUMENTS.md. Propose the tag (7 → v0.1, 14 → v0.2, 21 → v0.3, 30 → v1.0). Don't tag or push without my OK.
