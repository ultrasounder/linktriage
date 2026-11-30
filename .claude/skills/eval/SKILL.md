---
name: eval
description: Run the LinkTriage golden-set evals and compare with the previous run
disable-model-invocation: true
---
Use the eval-runner subagent to run `make eval` and report against the previous row of evals/history.csv.

Don't change anything in evals/golden/. After the report, propose the smallest fix for the top failure category and wait for my OK before changing code or prompts.
