---
id: observatory-qa
name: Evidence for changed behavior
paths:
  - ".github/workflows/**"
  - "tools/**"
  - "scripts/**"
  - "observatory_site/**"
  - "experiments/**"
---
Follow AGENTS.md and tools/dev/check. Check the actual assertions and failure paths for changed contracts. Separate deterministic test results, Codex review and advisory reports. Compare Sonar coverage and CRAP scores only for compatible revisions, tools and denominators. Never estimate an unmeasured score or infer complete coverage from a green job. Keep existing mandatory checks intact.
