---
id: observatory-replay
name: Measurement and replay evidence
mode: warning
report: coderabbit
paths:
  - "experiments/**"
  - "scripts/**"
  - "observatory_site/**"
---
For changes to data ingestion or numerical analysis, identify the affected measurement and inspect existing or changed tests, replay commands and reference outputs.

- Passed if no measurement behavior changes, or if evidence covers the changed contract. Cite the supporting assertion or replay and state which case applies.
- Failed (warning) if inspected code and evidence show a specific missing or contradictory check that could alter a result. Describe the affected input and consequence.
- Inconclusive if the evidence cannot be inspected. Identify the missing evidence. Do not treat a review as execution of a test.
