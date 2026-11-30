---
name: day
description: Start a LinkTriage build day from docs/PLAN.md, for example /day 6
argument-hint: "[day-number 1-30]"
disable-model-invocation: true
---
Run build day $ARGUMENTS of the LinkTriage plan.

1. Read the "## Day $ARGUMENTS" section of docs/PLAN.md and the rules in CLAUDE.md.
2. Check prerequisites: run `make test`, read the newest entries in docs/DECISIONS.md, and flag anything from earlier days that is missing.
3. Restate the day's goal and its "Done when" in 3–5 lines. If the section says "Ask Ananth", ask those questions now and wait for the answers.
4. Propose a step-by-step plan: files to create or change, tests to write, commands to run. Wait for my OK.
5. Build test-first. Run `make test` and `make lint` and show the results.
6. Finish with: done or not done against "Done when"; a DECISIONS.md entry if a decision was made; one line for docs/case-study-notes.md if anything produced a number worth citing, with its source file.
