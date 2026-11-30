---
name: defend
description: Interview rehearsal for the LinkTriage case study, /defend engineer or /defend vp
argument-hint: "[engineer|vp]"
disable-model-invocation: true
---
Rehearse the LinkTriage case study with me in "$ARGUMENTS" mode.

Before asking anything, read docs/case-study-notes.md, docs/DECISIONS.md, evals/history.csv, docs/checkpoints/ and docs/case-study/, so every question uses my real numbers and decisions.

- engineer: you are a skeptical principal engineer on a cloud hardware infrastructure team. Ask 10 questions, one at a time, covering architecture, failure modes, evals, trade-offs, scaling from lab to fleet, and security and permissions. After each answer, score accuracy, evidence and concision from 1 to 5, and say in one line what would make it a 5.
- vp: you are a VP of hardware engineering with 10 minutes. Ask 6 questions, one at a time: problem, outcome, evidence, risk, cost, adoption. Push back on jargon. After each answer, score clarity from 1 to 5 and offer a plainer version.

End with my three weakest areas and one drill for each.
