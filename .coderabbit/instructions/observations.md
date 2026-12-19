---
id: observatory-observations
name: Observation identity and provenance
paths:
  - "scripts/**"
  - "observatory_site/**"
  - "data/**"
  - "reports/**"
  - "experiments/**"
---
Follow AGENTS.md. Report concrete changes to behavior with a path, violated invariant and a reproducible example.

- Check append-only raw evidence, source identity, units, coordinate frames, time zones, event time versus retrieval time and correction history. A derived index or chart must remain rebuildable from canonical evidence.
- Check timeouts, retries, byte bounds and range responses. Validate identity, size and digest against the expected input before accepting measurements. Distinguish stale, unavailable, partial, provisional and failed observations from measured zero.
- For archived snapshots, preserve original bytes. Suggest separate errata, tests or replay wrappers when appropriate. State which inputs were inaccessible. Never claim to have inspected an excluded binary.
