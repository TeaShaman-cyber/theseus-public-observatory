# Operational Observatory — specification proposal

Status: PROPOSED, owner review pending. Coordination #9; existing research roadmap remains authoritative for scientific ordering. Baseline main `8375a8d25526934e3386c4f4523b3d8ef7010acd`. Date of evidence: 2026-12-12 UTC. This is an operating contract, not permission to change source authority or expand resources.

## 1. Goal and assumptions

A researcher must be able to ask "what was actually measured in this UTC interval, what is missing, and can I reproduce the result?" without manually tending every sensor. A 30-day observation period should require no routine manual collection, reauthentication, pilot renewal or repair. Faults may occur; they must be visible, bounded and recoverable. Scientific success does not require a positive correlation.

Assumptions proposed for review:
- Current resources only: GitHub, dedicated Supabase PostgreSQL/Storage, existing DuckDB and approved execution routes. No paid overage, extra VM, migration or new permanent service. Existing GitHub Actions and pg_cron remain schedulers; Grafana is a monitoring consumer, not evidence authority.
- Preserve the small public Git journal authority; do not make SQL a second writable master. Private independent captures have their own authority. Public-provider historical originals remain remote unless a bounded copy is necessary and permitted.
- Protect operator attention: one operational health report, one task owner per capability; no duplicate tracker, no new orchestration framework.
- Numerical thresholds below are provisional engineering targets, not user-imposed laws or provider entitlements. Modify through measured evidence and a reviewed decision. No automatic deletion or private publication.

## 2. Baseline (facts and limits)

- #105 merged: public Git snapshot 153 paths/1117 receipts, fully imported/read back in SQL; this is fidelity to the snapshot, not continuous sampling. On 2026-12-12 22:15 UTC live DB 18,855,603 B, 1117 receipts/153 days. One existing GFZ Parquet object ~2.8 MB (previous readback).
- Git workflow declares hourly at :17. Nov 29–Dec 11 inclusive (13 complete UTC days) has 26 journal receipts vs 312 nominal slots, at most 8.33% slot coverage before deduplication. No assumption of the missing-slot cause. Distinguish trigger, start, fetch, validation, publication and projection.
- #106 merged, exact-head CI/review passed. Hosted function replacement still pending acceptance. Previously 371 refresh failures; one pinned 404 mechanism proven, not all errors explained.
- Live cron: journal */15 and status */5 succeeded at 22:15 UTC; actual status receipts observed. Magnetic 17 */6 activated, expires Dec 19 21:47 UTC, first scheduled run not yet observed. Manual 4 attempts: 3 received_unvalidated, 1 HTTP400 (IRT fresh); not four valid measurements.
- Existing code: scripts/collect-public-status.mjs, publish-collection.mjs, source-adapters.mjs, sensor-health-check.mjs; experiments/supabase-projection; scripts/magnetic_read.py, science_read.py, research_plan.py, research_run.py, temporal_matching.py. Reuse before adding code.
- Unknown: actual account egress/remaining quota, cadence failure causes, rights for an independent private backup destination, full restore and 30-day stability. Nominal plan figures 500 MB DB, 1 GB Storage, 5 GB ordinary egress are planning assumptions to verify, not current available capacity.

## 3. Proposed capability map (review before implementation)

| ID | Responsibility | Depends on | Existing owner |
|---|---|---|---|
| custody-sync | Durable receipt custody and reproducible public projection | — | #35 |
| coverage-health | Expected slot accounting, freshness and independent monitoring | custody-sync | #9/#14 |
| scheduled-capture | Reliable current-source attempts, bounded recovery and drift | coverage-health | #35/#25/#14 |
| private-archive | Validated private magnetic windows, backup and capacity | custody-sync, coverage-health | #47/#35 |
| research-query | Typed, bounded cross-source reading and reproducible query receipts | custody-sync, coverage-health | #13/#44 |
| science-admission | Admit additional useful sources via existing research contracts | research-query | #14/#50/#53 |

Order: custody-sync → coverage-health → scheduled-capture/private-archive/research-query (parallel design, serialized shared DB changes) → science-admission. Urgent existing magnetic pilot continuity is a separate bounded operation under #47, not acceptance of permanent storage. Do not wait for new-source admission to fix collection.

## 4. Data and interface contracts

### 4.1 Custody, identity, time

Public normalized collector receipts remain immutable by journal path + line + line SHA-256 + original parsed receipt; first importing commit is retained. SQL is read/replay projection. Keep historical v0 readability. Only represent actual captured provider bytes when they are retained: Git public receipts are normalized source summaries, not necessarily full provider responses. Independent status probes retain response hash and receipt, not full HTTP body. Magnetic payloads retain exact accepted UTF-8 text keyed by SHA-256; attempts retain failures, station/window/capture time separately; no claim about compressed wire hashes. External scientific selections bind product/version, requested interval/fields, selection digest, validation and rights. Derived Parquet is a rebuildable cache unless explicitly admitted otherwise.

Separate scheduled slot time, attempt/receipt UTC time, source measurement time/support, publication/availability time (unknown when unavailable), projection time, revision and quality. Point vs interval semantics are source-specific. Use half-open [start,end) UTC. No look-ahead; no fake timestamps, zero fill, unknown-to-healthy conversion, mixing Radar normalization windows, silent substitutions across station/product/quality, or counting repeated observations as independent events.

### 4.2 Coverage and health read contract

Extend the existing registry (#14), not a second catalog, with machine-readable per-stream access mode (scheduled, on-demand, experiment-only), schedule UTC/slot rule, expected availability delay, freshness thresholds, owner, source/rights, byte/request bounds. On-demand archives have last verified query and requested coverage, not a fictional live cadence. For scheduled streams the proposed logical result has:
- stream_id, collector_id, slot_start_utc, expected_due_at, attempt_id/source receipt reference; trigger/run identity where observed;
- attempted_at, transport_status, parser_status, validation_status, storage/publication_status, last_valid_measurement_at (nullable), last_verified_projection_at (nullable);
- expected_slots, attempted_slots, durably_recorded_slots, usable_slots, unknown_slots; distinguish missing vs not yet due; duplicate retries count once for slot coverage;
- gap_reason (not_triggered, not_started, transport, parser, semantic, publish, projection, capacity, unknown) only when evidence supports it. Otherwise unknown. Separate observed failure from inferred cause.

Proposed private bounded read interface: `health_report(start_utc,end_utc,as_of_utc)` returns per-stream counters, latest attempt/usable time, missing slot ranges, schedule/deployment evidence, size and budget state; max 31 days per call; no private payload values in health. Actual SQL view/function or CLI implementation must reuse existing surfaces and be decided in #9/#14 slice; avoid parallel persistent ledgers when existing receipts suffice. If historical trigger evidence is absent, mark unknown, never reconstruct synthetic attempts. Health service unable to read DB reports UNKNOWN/unreachable from an independent observer; a successful cron run is not proof of data. Existing Grafana/authorized read path is preferred if independently verified; no public endpoint or new secret surface by default.

### 4.3 Initial cadence and recovery

| Stream | Intended attempts | Freshness proposal |
|---|---|---|
| public Git collector | hourly at :17 UTC | stale after 2 expected intervals without durable receipt |
| Supabase Git projection | every 15 min | stale after 30 min without verified sync; separately show upstream age |
| independent status pair | every 5 min | per source stale after 15 min without receipt; usable freshness separate |
| IRT/KAK magnetic | 6h windows + 72h revisit, :17 | missed attempt after 2 expected intervals; each target window coverage separately |
| NASA/GFZ/Schumann/WGLC | bounded on-demand | no live cadence until explicitly admitted |

Missing today 404 at pinned Git commit with no prior rows is incomplete, not healthy; preserve yesterday, never erase evidence. Other errors retain #106 behavior. Backfill recoverable historical archive intervals with pinned selections; ephemeral status observations that never occurred are irrecoverable, not backfilled from today's status. Existing Git failure artifacts retained seven days: reconcile them before expiry only after identity/hash/validation checks, prevent duplicate publication; no blind retries. GitHub scheduled workflows are best-effort; investigate trigger/runner/publish evidence before changing cadence or adding scheduler. No new always-on orchestrator for this scale.

### 4.4 Storage, quota and recovery

Postgres: hot receipts, typed views, operational ledgers. Storage: bounded private immutable objects/descriptors; no public raw magnetic dump. DuckDB: disposable analysis. Public Git history and existing release packs for allowed public evidence only; large external archives read selectively. Do not archive private raw in public Git or assume a second copy in the same project is an independent backup.

Physical DB size guard currently 250 MiB on status job only; proposed warning at 150 MiB and hard guard 250 MiB for capacity-growing scheduled writers, with headroom for failure receipts; provider quota and egress warning independently at 70% of verified allowance. Unknown quota is not zero or infinite. Measure actual DB relation/index/TOAST size, object bytes, transfer, job counts and growth over 7/30 days. Status observed ~50 MB/year rough extrapolation; magnetic relations ~41 MB/year rough, not guaranteed incremental storage. Magnetic max 16 attempts/day ×128 KiB accepted body = 2 MiB/day raw before overhead; dedup and compression not guaranteed. Cap per-response/interval; no unbounded retry. Bound cron logs as separate operational retention problem; do not delete research evidence. Existing seven-day magnetic expiry remains until backup, rights, validation, resource policy accepted. A hard-stop is degraded collection, not healthy.

Private backup: first inspect approved existing private destination and rights (owner-controlled encrypted local storage or already available private storage outside Supabase failure domain); no new service. Archive original accepted body + attempt references, manifests, versions, checksums, authorization boundary; test full restoration into isolated PostgreSQL with exact count/hash/readback and revalidation. Initial weekly incremental backup and monthly restore exercise are proposals; measure cost. Supabase same-project copy is not disaster recovery. Archive alone does not release DB space. Move/prune original evidence only after explicit authority/retention decision and verified restore; until then preserve and report capacity risk. If independent backup cannot be verified, label BLOCKED and keep bounded capture, not silent expiry renewal.

### 4.5 Scientific query acceptance

Use existing science_read/research_plan/research_run/temporal_matching and SQL views. Query by source/interval/fields/units/window and as-of; output provenance, expected vs actual coverage, exclusions, revision/quality, bounded selection digest, method/repo version. First demonstration: 24h historical OMNI/GFZ matched physical context, separate overlapping public status receipts when available, explicit missing slots; choose dates from actual common coverage without selecting outcome extremes. No claim of causation. Personal/biological observations private and separately authorized; no human-symptom inference from engineering or geophysical coincidences. Scientific methodology follows research roadmap #13/#11, not deployment readiness.

## 5. Acceptance, QA, boundaries

Proposed operational gate (not yet passed): 30 consecutive days after activation, at least 95% of expected due slots have durable attempt receipts per scheduled stream (not necessarily valid observations), all missing intervals explicitly reported, no routine manual intervention or silent expiry, no unexpected paid provisioning; validated measurement coverage reported independently, no universal threshold for provider-controlled data. Report denominator, exclusions and independent watchdog freshness. Verify restart/replay without duplicates, lost publication recovery, 404/429/timeout/malformed/fill/revision/capacity cases, DB unavailable and backup restore. No positive result required. A seven-day checkpoint before 30-day gate is a measurement, not production certification.

Use pinned Node22, Python3.13, Ruff0.15.22, DuckDB1.4.3 and PostgreSQL17-compatible SQL. Run `bash tools/dev/check`, focused `python3 -m unittest discover -s experiments/supabase-projection -v`, `node --test scripts/collect-public-status.test.mjs scripts/publish-collection.test.mjs scripts/sensor-health-check.test.mjs`, and `bash experiments/supabase-projection/test_refresh_local.sh LOCAL_POSTGRES17_IMAGE_ID` in disposable local fixture only. Verify code on exact PR head with required CI/review; deployment and scheduler receipts separately. Maintain existing access grants; production migrations reviewed, versioned, independently read back. No public private-data backup, new paid route, secret exposure, deletion, canonical authority change, or expansion of access without explicit approval. Consult models on architectural forks via existing subscription-only reviewer transport; preserve partial SSE and telemetry, advisory claims checked against source. No required model consensus.

## 6. Open decisions

Owner review of capability map/targets; actual independent backup destination and source rights; actual quota/transfer evidence; independent health read route; cause of missing hourly slots. These do not require the owner to design SQL schemas. Resolve by bounded evidence in owning issues. Implementation plan: [operational observatory plan](../plans/2026-12-12-operational-observatory.md). Scientific roadmap unchanged.
