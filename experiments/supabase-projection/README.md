# Supabase projection — issue #35

Git JSONL remains canonical. The service-only projection stores one immutable
receipt per journal path/line, its SHA-256 (line bytes excluding line ending),
and the first importing Git commit. Replaying identical content is safe;
conflicting readback fails rather than silently overwriting. Only service_role
can insert/read through REST; RLS is enabled. Views use security_invoker.

Deploy schema.sql once through authorized Supabase SQL migration. On the
governed exe.dev VM, run from the repository:

```sh
python3 experiments/supabase-projection/sync.py --day 2026-11-28 --ref origin/main
```

For historical backfill, pin the commit once. The importer sends up to 32
rows from one day per request, then reads back those exact row keys and checks
both the source-line hash and parsed receipt. Replaying a day does not overwrite
existing rows; missing, extra, duplicate or conflicting readback fails. A failed
batch is not a rollback of preceding successful batches; replay the same day
from the same commit to reconcile. The first importing commit is retained.

For a bounded full public-history replay (four concurrent day imports):

```sh
set -euo pipefail
ref=$(git rev-parse --verify origin/main^{commit})
git ls-tree -r --name-only "$ref" data |
  sed -n 's|^data/\([0-9-]*\)/public-status.jsonl$|\1|p' |
  xargs -r -n1 -P4 sh -c 'python3 experiments/supabase-projection/sync.py --ref "$0" --day "$1"' "$ref"
```

Compare the successful day and receipt counts to the pinned Git inventory and
independently query the SQL projection. A current collector may append newer
rows concurrently; this replay proves only the frozen commit's coverage.
No private sensor payloads or database dumps belong in the public repository.

Read source health, Radar points and same-run/provider/window paired Pearson
correlations via the observatory_sources, observatory_radar_points and
observatory_radar_correlations views. REST paths use the attached Supabase
integration; no key in code. The paired views use measurement time, not poll
time. Normalized values from different windows are not stitched. Historical
missing semantic state is retained as NULL. A missing radar series is not zero.

This slice does not change the collector, schedule imports, establish a
retention policy, or expose data publicly. Full historical backfill and
independent periodic collection remain open under #35.

## Autonomous journal refresh (second slice)

Apply schedule.sql in the dedicated Supabase project through the authorized
migration route. Run test_schedule.sql as the SQL owner (rollback-only),
then call `select observatory_sync.refresh();` and independently verify
`observatory_sync.runs` plus the imported rows. Apply activate.sql only after
acceptance. Stop via `select cron.unschedule('observatory-journal-refresh');`.

One pg_cron job runs every 15 minutes. The private observatory_sync schema
contains a synchronous http extension (no public schema exposure) and a
fixed-destination refresh function. The latter fetches the public Git main
ref and then yesterday/today UTC JSONL at that exact commit. No API token,
VM process or inbound endpoint is needed. HTTP timeouts are 10 seconds per
request (connect 3 seconds); journal acceptance is capped at 8 MiB per day
after download. Both days commit together or roll back on error. Missing day,
truncation, unexpected response or changed canonical line is a recorded
failure, never a silent overwrite. A new day before the first collector
commit can therefore report an error until that file exists. A missed day
outside the two-day lookback needs explicit backfill using sync.py.

### Missing current-day journal correction (#35)

For an existing deployment, `refresh_missing_today.sql` replaces only
`observatory_sync.refresh()` after acceptance. A 404 for the current UTC day
with no existing projection rows for that day preserves yesterday's verified
import, but records `status=error`, `step=today_not_found:YYYY-MM-DD`,
`error_code=02000` and the actual inserted count. It does not assert upstream
publication status or fabricate a measurement. A later successful refresh
imports the newly published day. A 404 for yesterday or a previously known
current day, non-404 failures, invalid payloads and immutable conflicts still
roll back the refresh. No schedule, ownership or grant changes are required.

Offline acceptance uses a disposable, network-isolated PostgreSQL 17
container and typed HTTP fixture responses (not the real extension):

```sh
bash experiments/supabase-projection/test_refresh_local.sh LOCAL_POSTGRES17_IMAGE_ID
```

`BASELINE_ONLY=1` reproduces the defect before applying the replacement.
Never run the fixture SQL against a deployed database. Actual remote HTTP
behavior and installed function readback are separate deployment checks.

Check job execution separately from its durable refresh verdict:
```sql
select * from observatory_sync.runs order by started_at desc limit 10;
select jobid, status, start_time, end_time
from cron.job_run_details where jobid = (
  select jobid from cron.job where jobname='observatory-journal-refresh'
) order by start_time desc limit 10;
```
The cron SQL call can complete successfully while the refresh records
`error`; the latter is the authoritative per-refresh verdict. The advisory
lock prevents overlapping manual refreshes; the cron scheduler serializes
runs of this job. No retention policy is applied yet. This sync does not
increase actual collection cadence; independent probe scheduling remains
a separate next slice. No raw private chat or local telemetry is imported.

## Independent status probes (third slice)

A bounded pilot runs OpenAI Status and GitHub Status (control) from
Supabase PostgreSQL in Frankfurt. This is a second collection vantage,
not a replacement for the GitHub journal or a ChatGPT inference probe.

Schema files are under `supabase/migrations/`: independent_status_probes
then status_series_projection. Both depend on the existing projection
and schedule.sql; these experimental files were applied explicitly using
the authorized CLI SQL-file route, not a general migration push. Do not
blindly replay them or treat the hosted migration history as reconciled.
Run test_status_probes.sql in a rollback-only transaction. Manually call
observatory_sync.collect_status_pair() as owner for acceptance; inspect
the actual receipts. Then run activate_status_probes.sql once to schedule
a seven-day pilot at five-minute intervals. Stop early with
`select cron.unschedule('observatory-status-probes');`.
Existing receipts are retained. At expiry, the next tick unschedules
itself; no automatic deletion. Expected pilot volume: at most about
4,032 paired probe receipts (two sources, 288 cycles/day, seven days)
plus manual/canary runs. Free-plan continuous availability is not guaranteed.

Each pair has a run timestamp, per-request completion time, endpoint
identity, collector label, elapsed HTTP wall time, HTTP status, outcome,
recognized indicator or NULL, and SHA-256 of accepted-size response text
(UTF-8, not a claim about compressed wire bytes). No raw body is stored.
Fixed destinations, 8-second request timeout, 3-second connect timeout,
no redirects, 1 MiB acceptance bound after retrieval. Transport errors,
non-200 responses and invalid/unknown payloads cannot become operational.
The private collector function is owner-only, and the receipt table and
security-invoker view are service-role read-only through REST.
Pilot activation does not change any existing cron job.

Unified SQL/REST read surface:

```sql
select sample_at, timestamp_kind, collector, source_id, outcome, indicator,
       latency_ms
from public.observatory_status_series
order by sample_at desc limit 20;
```

Keep the collector and timestamp_kind dimensions in analysis; the old
Git journal records batch time, while this pilot records request end.
Never treat missing/unknown data as zero or combine differing collector
latencies as one homogeneous series. A status API response is not a
measurement of ChatGPT serving latency or provider internal load.
No historical backfill, cross-provider correlation inference, Vercel
worker deployment or canonical-source cutover is part of this slice.

Live acceptance on 2026-11-28: manual pair 14:09:50 UTC, OpenAI/GitHub
HTTP 200, 143/49 ms; one-shot scheduled pair 14:10:45 UTC, HTTP 200,
98/27 ms, job 5 succeeded and self-unscheduled. All four rows verified
via attached REST proxy. Recurring job 4 active at */5; sustained cadence
not yet measured. Existing journal refresh remains active. Security
advisor reports the pre-existing pg_net-in-public warning only at warn
level; no new public grants.

## Operational magnetometer evidence buffer (#47)

This supplements remote archive reads, not a definitive-data substitute.
INTERMAGNET terms (https://intermagnet.org/data_conditions.html) permit
noncommercial research with attribution, with institute-specific exceptions;
bulk third-party distribution requires permission. The raw responses stay
in the private `observatory_sync` schema; do not commit or expose them.

Apply `supabase/migrations/*_magnetometer_capture_buffer.sql` once using the
explicit authorized remote SQL-file route after the existing schedule.sql.
Run `test_magnetometer_buffer.sql` in a rollback-only transaction.
The owner-only collector captures IRT (Irkutsk) and KAK (Kakioka),
`best-avail/PT1M/xyzf`, for the previous aligned 6h UTC window and the
same window 72h later. This product can mix preliminary/revised quality;
no definitive label or implied observation of physical truth is assigned.
An HTTP 200 is only received_unvalidated until the payload is checked.
Failed requests and size rejection are durable attempts too.

`magnetic_payloads` deduplicates accepted-size response text by SHA256
of its UTF-8 representation, not a claimed hash of compressed wire bytes.
`magnetic_attempts` records each station/window/capture time/status/hash
or transport SQLSTATE; later responses do not overwrite earlier evidence.
Owner-only invoker functions, private schema, RLS and explicit grant
revocations; triggers reject ordinary UPDATE/DELETE/TRUNCATE. This is
append-only/tamper-evident by application design, **not** administrator-proof
WORM storage; privileged DDL can disable triggers. No raw data is published.
A future durable offline pack needs the provider's permission if shared in
bulk. Storage/retention policy must be explicit before permanent scaling.

`activate_magnetometer_buffer.sql` creates one job at minute 17 every
6h, self-unscheduling after seven days on the next scheduled tick.
Stop early: `select cron.unschedule('observatory-magnetic-buffer');`
Expected 28 cycles, four requests each (112 attempts), plus bounded
manual and acceptance runs. Each accepts at most 128KiB after receipt
(roughly 14MiB maximum uncompressed response text for scheduled attempts,
excluding DB overhead; observed successful response ~24KiB).
Fixed source/parameters, 10s socket/request timeout configured, 3s connect,
no redirect configured, advisory lock to prevent overlap. If the database
transaction itself fails, cron records failure; no claim of exactly-once
delivery across transaction failure. Late data beyond 72h are not yet
automatically recovered; later archival reconciliation remains a separate
explicit experiment. No inference or interpolation from a missing response.
Retain pilot evidence; inspect actual size, coverage and cadence before
extending. Existing jobs are unchanged.

Acceptance 2026-11-28: first manual cycle 15:33Z. IRT 2026-11-28 06–12Z
returned HTTP400; IRT 2026-11-25 06–12Z returned HTTP200/HAPI1200,
360 timestamped non-fill lines. KAK both windows HTTP200/HAPI1200, 360
timestamped non-fill lines each. This check is not a complete scientific
schema/vector validation. Four attempts and four hashed payloads.
Rollback fixtures preserve duplicate-content references, changed bodies,
transport failure and deny mutation; existing pg_net public-schema warning
unchanged. No new public grants. Hosted migration-history reconciliation
remains open (explicit CLI SQL, not migration push).

Scheduled acceptance: one-shot job 7 succeeded 15:34:02–15:34:03 UTC
and self-unscheduled. Readback: eight attempts, four distinct payload
bodies, six received_unvalidated; identical responses deduplicated
without losing attempt timestamps. Recurring job 6 is active; the
first regular 6-hour tick and actual 72-hour revisit are not yet verified.

Read-only follow-up: see [federated read documentation](../../docs/research/federated-read.md#intermagnet-minute-vectors-and-capture-reconciliation-47).
The private buffer reconciliation CLI validates payload hashes and
scientific transport/schema/coverage without changing capture evidence.
No raw station values are emitted by the reconciliation report.

## Receipt coverage (#9)

`receipt_coverage.sql` installs an owner-only, read-only SQL function in the
existing private schema. No new evidence tables, scheduler, public API grants
or private payload export. After reviewing and applying the exact versioned
SQL, query completed UTC-hour windows of at most 31 days:

```sql
select observatory_sync.receipt_coverage(
  '2026-11-29T00:00:00Z', '2026-12-12T00:00:00Z', clock_timestamp());
```

The report covers the 16 registered public collector source IDs, the aggregate
Git journal and the two independent status probes. Hourly Git bins use
`collected_at`; five-minute probe bins use `run_started_at` and exclude probe
results observed after the specified cutoff. These are nominal receipt bins,
not exact intended scheduler slots or reconstructed historical publication
availability. Historical activation dates are not inferred. Choose an
applicable interval for each stream; don't assess a retired or not-yet-admitted
source as a live outage. The cutoff is not a historical database snapshot.

`recorded_bins + missing_bins = expected_bins`. Multiple receipts in a bin
count once toward coverage. For source streams, usable bins contain at least
one contract-valid receipt; nonusable bins contain receipts but none usable.
Failed-only and unknown-only bins partition nonusable bins (a bin with both a
failure and an unknown is classified as failed-only, not an all-failed proof).
Unknown legacy receipts are not promoted to validated measurements. A valid
provider status response may itself report a service incident: usable is not
operational uptime. The aggregate journal has no source-level usable verdict.
Missing ranges are half-open UTC intervals; latest receipt and latest usable
receipt are separate and scoped to the requested window. Source measurement
support and archive availability are separate scientific concerns.

Offline integration acceptance (disposable PostgreSQL 17 image; never execute
fixture inserts on the hosted database):

```sh
bash experiments/supabase-projection/test_receipt_coverage.sh LOCAL_POSTGRES17_IMAGE_ID
node --test scripts/registry.test.mjs
```

The report is a first coverage slice, not yet the independent watchdog,
scheduler health, magnetic validation/coverage or a 30-day readiness verdict.

## Independent NOAA Kp capture — comparison canary (#35)

Apply `noaa_kp_capture.sql` once through the authorized migration route
after review. This private owner-only stream preserves successful HTTP
response text (up to 64 KiB), its UTF-8 SHA-256, observation time, provider
time tag, latest Kp and optional a_running/station_count. The raw body is
preserved even when the latest row fails validation. No fallback to an
earlier row; no future measurement tag. Offset-free NOAA tags are UTC.
This is operational estimated Kp, not definitive GFZ Kp. Historical
rolling rows remain in the body; only the last row is typed in this slice.
HTTP failure, invalid size, invalid payload and transport failure are
explicit outcomes. A usable response is not proof of a fresh measurement.
No rewrite of Git authority or private data publication.

The fixed endpoint is the same one as the current Git collector. The
10-second HTTP timeout, no redirects and 64 KiB accepted-body cap constrain
the capture. The existing 250 MiB database capacity guard stops further
attempts visibly; the cap is on accepted body, not a network transfer bound.
At the observed 4.9 KB/body, hourly capture is roughly 43 MB/year of raw
text before database overhead/compression; worst-case accepted raw body is
1.5 MiB/day. Measure actual physical growth and quota. No automatic deletion.

Offline integration:
```sh
bash experiments/supabase-projection/test_noaa_kp_capture.sh LOCAL_POSTGRES17_IMAGE_ID
```

Canary: invoke `select observatory_sync.collect_noaa_kp();` as owner,
independently check the attempt metadata and hash, then activate the
hourly comparison schedule only after acceptance. Keep existing Git
collector unchanged until actual cadence and storage/readback evidence
support a cutover decision. Schedule, backup and continuous admission are
separate acceptance steps. Never replay fixture inserts in production.

After the verified manual canary, `activate_noaa_kp.sql` installs the named
hourly comparison job at minute 23 (verify cron timezone GMT/UTC and the
existing cron owner before applying). No calendar expiry; the capture
function already enforces the 250 MiB guard. Confirm the named job and
its command, then independently verify a scheduled attempt. Manual canaries
are not evidence of scheduled execution. To stop only the NOAA schedule,
use `select cron.unschedule('observatory-noaa-kp');` as its owner; this
preserves all evidence. Review coverage and size after seven days, not
an automatic seven-day expiry or a claim of operational readiness.

`activate_status_continuous.sql` documents the separately accepted live
five-minute status schedule and size guard; retain the older
`activate_status_probes.sql` as the historical bounded pilot recipe. Do
not replay the historical pilot for continuous restoration. No change
to the status schedule is needed when it already matches the contract.

For NOAA, compare completed hourly receipt bins on the same UTC interval
with the Git stream; record actual cron executions separately, since manual
attempts can also occupy a bin. Use `started_at` for attempt bins, `observed_at`
for receipt freshness and `measured_at` for source freshness. Do not equate
repeated three-hour source values with new measurements.

## Independent NOAA R/S/G capture (#35/#23)

`noaa_scales_capture.sql` installs an owner-only independent capture of the
existing NOAA scales endpoint. The accepted response text (maximum 64 KiB)
and SHA-256 survive parser errors and HTTP error responses within that bound.
The summary validates the observed/current entries and first forecast with
separate semantics: measured scale strings 0–5, forecast null allowed, valid
calendar/time tags, no forecast-only admission. Full additional forecast days
remain in the raw response, not the normalized summary. Source date/time tags
are preserved as provider labels, not asserted physical measurement times.
The old JavaScript parser is unchanged: historical schema mismatches lacked
raw bodies, and current responses pass its contract. Do not loosen validation
without a reproducer. The same 250 MiB database guard applies; no deletion,
new public grants or Git authority change. The 64 KiB cap bounds retained text,
not network transfer. At the observed 1099 B per response, hourly capture is
roughly 9.6 MB/year raw before overhead; measure actual growth.

Offline acceptance:

```sh
bash experiments/supabase-projection/test_noaa_scales_capture.sh LOCAL_POSTGRES17_IMAGE_ID
```

Apply only reviewed SQL to the existing dedicated project. Invoke
`select observatory_sync.collect_noaa_scales();` once as owner, then verify the
persisted attempt, summary and hash independently. After manual acceptance,
`activate_noaa_scales.sql` schedules an hourly comparison at minute 29 UTC;
verify cron owner/timezone and first actual run. Stop only that schedule with
`select cron.unschedule('observatory-noaa-scales');` if needed. No calendar
expiry; compare actual coverage and resource use after seven days. Do not run
fixture writes in production. Preserve the existing Git collector.

## Combined operational coverage (#9/#35/#47)

`operational_coverage.sql` adds the owner-only `operational_coverage` report
without changing the original `receipt_coverage` v1 function. It appends six
physical streams (NOAA Kp/scales and IRT/KAK fresh/revisit) to the existing
19-stream result, preserving its bounded complete UTC-hour inputs:

```sql
select observatory_sync.operational_coverage(
  '2026-12-12T23:00:00Z', '2026-12-13T01:00:00Z', clock_timestamp());
```

Run only after the specified end time. The physical denominator is the
versioned **current documented activation episodes**, not a retrospective
assumption of continuous collection. It counts due ticks with a full
10-minute receipt window inside the requested period. A late/missing receipt
is not silently filled; an earlier manual capture is not counted against a
new schedule. Candidate receipt coverage counts a tick once, while
`confirmed_scheduled_bins` requires a matching successful retained cron run
and a receipt within its run interval. A successful cron without a receipt
is still missing; missing cron proof is not proof of no execution. A manual
attempt overlapping a scheduled run cannot be distinguished without a new
identity contract, so this is time-bound corroboration, not an exact run ID
on the receipt. Receipts outside due windows are not counted in this report
and remain in their original tables. Magnetic windows are matched to the
expected fresh/revisit target, not just station and capture time.

The magnetic `usable_bins` value is null: accepted raw responses are
`received_unvalidated`, not certified physical samples. Validate and reconcile
with `scripts/magnetic_read.py`; that validation is not yet a persistent
coverage ledger. NOAA usable means parser-admitted response, not a new or
fresh physical observation. The original 19 streams retain their v1 nominal
receipt-bin semantics and caller-selected activation scope.

`physical_schedule_episodes()` records the observed job identities and
first intended due times for this deployment. The renewed magnetic episode
ends at the documented expiry; earlier pilot evidence is not discarded, but
outside this denominator. On restore, rescheduling, or admission changes,
review and update this manifest from actual runtime receipts; do not assume
job IDs are portable or that an active configuration proves execution.
No new evidence table, privilege or scheduler is introduced.

Offline acceptance (disposable PG17 with fake cron metadata):

```sh
bash experiments/supabase-projection/test_operational_coverage.sh LOCAL_POSTGRES17_IMAGE_ID
```

Fixture checks include activation manifest, duplicate receipt bins,
preactivation/expiry, missing/green cron without receipt, HTTP failure,
matching target windows and explicit magnetic unknown validity. Production
installation and query readback are separate from fixture success.

## Derived magnetic validation receipts (#47)

`magnetic_validation.sql` adds owner-only append-only derived receipts keyed
by the original attempt identity and SHA-256 of the actual Python parser
source. `scripts.magnetic_read.validation_receipts(attempts)` reuses the
existing reconciliation and verifies the raw hash before returning metadata
(no original body in the result). Missing counts use X/Y/Z/F order; complete
means four zeros, partial means at least one missing channel-minute;
invalid_payload and not_available retain null counts. A later parser revision
can coexist, not overwrite a prior result. This is a parser-admission record,
not definitive calibration/quality certification.

The owner-only `record_magnetic_validation` function accepts station, window
start, capture time, payload hash, parser hash, verdict and four missing
counts (SQL NULL for unvalidated/unavailable). It checks original identity and
outcome, rejects conflicting same-version replay, and retains exact repeats
without adding records. SQL checks identity and structure, not the truth of
an arbitrary caller's scientific claim; run the reviewed Python parser.
No new read or write grant, public endpoint, or scheduler. Independent
validation execution remains a separate acceptance requirement; a successful
interactive import is not proof of autonomous operation.

Offline acceptance:

```sh
python3 -m unittest observatory_site.tests.test_magnetic_read -v
bash experiments/supabase-projection/test_magnetic_validation.sh LOCAL_POSTGRES17_IMAGE_ID
```

Apply reviewed SQL only to the existing owner-controlled project. Verify
readback against the exact parser hash and original attempt identity. Do not
execute fixture writes in production. Existing raw capture and its expiry
remain unchanged. The combined coverage report does not yet consume these
receipts; magnetic usable counts remain unknown there.

## Operational neutron monitor pilot (#114)

`nmdb_capture.sql` installs owner-only attempt and measurement tables and the
collector for the documented experimental [NMDB realtime file](https://www.nmdb.eu/software/python/realtime/).
The selected station cohort is AATB, APTY, JUNG, NEWK, OULU, SOPO, spanning
several geographic regions and cutoff rigidities. The live feed reports
minute-start count rates; correction/validation parity with NEST is not
established. Never pool absolute rates or assume calibration continuity.
See `docs/research/particle-sources.md` for the JUNG regime break.

Each bounded response (maximum 128 KiB admitted for parsing) has a receipt
with HTTP outcome, response length, hash, and station-specific counts and
first/latest timestamps. The raw body is not retained; its hash alone is
not a replayable snapshot. Persist only selected numeric measurements and
changes relative to the most recently recorded value at the same station
and minute (including reversions); unchanged overlapping windows add no
measurement rows. Missing stations are explicit zero *row counts*, never
zero rates. `available` means at least one selected timestamp is within
15 minutes of receipt, not that all stations are fresh or scientifically
validated. `stale` retains valid older rows. Invalid syntax/duplicate keys
or future selected timestamps reject the response; failures are receipts.
Unknown station codes with valid row syntax are not persisted. The explicit
provider token `None` is missing, never a zero rate; it is omitted only after
validating the selected station timestamp. Apply `nmdb_missing_marker.sql`
after `nmdb_capture.sql` for new deployments, or alone for existing deployments
with the original parser. The fixture covers mixed valid/missing rows,
missing-only responses and future timestamps. No schedule or grant changes.

The 250 MiB database guard is checked before each capture; the response cap
bounds parsing, not network transfer. Six full minute series yield at most
8640 new timestamp keys/day, excluding revisions; monitor actual bytes/day
and coverage before increasing the cohort. No calendar expiry, but no
claim of unlimited retention. No automated deletion, raw public mirror,
new privilege or provider. For noncommercial research only under the
[NMDB conditions](https://www.nmdb.eu/nest/statements.html), acknowledge
NMDB (EU FP7 213007) and individual monitors: AATB Institute of Ionosphere,
APTY Polar Geophysical Institute, OULU Sodankyla Geophysical Observatory
(University of Oulu), JUNG Physikalisches Institut University of Bern,
NEWK University of Delaware/Bartol Research Institute, SOPO University of
Wisconsin River Falls. See station-specific terms at
https://www.nmdb.eu/station/aatb/, https://www.nmdb.eu/station/apty/,
https://cosmicrays.oulu.fi/readme.html, https://www.nmdb.eu/station/jung/,
https://www.nmdb.eu/station/newk/, https://www.nmdb.eu/station/sopo/.
JUNG/NEWK/SOPO require acknowledgement and copies of papers to their listed
contacts. No publication or commercial use authorized by this capture.

Offline acceptance:

```sh
bash experiments/supabase-projection/test_nmdb_capture.sh LOCAL_POSTGRES17_IMAGE_ID
```

Apply reviewed SQL; invoke `select observatory_sync.collect_nmdb();` as
owner and inspect receipts and selected measurements. After successful
manual capture apply `activate_nmdb.sql` for 15-minute polling (UTC/GMT);
verify actual scheduled receipt independently. To stop only the job use
`select cron.unschedule('observatory-nmdb-realtime');` as its owner.
Preserve data; do not infer missing intervals from current feed alone.

## Prospective NOAA evidence pilot (#120)

Three fixed public NOAA SWPC products add prospective context without changing
the existing Kp/scales collectors or the retrospective #11 design:

- `kp_forecast`: [structured Kp forecast](https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json).
  Only rows explicitly marked predicted, with 3h UTC labels strictly after
  response receipt, enter the summary. Observed/estimated rows are not
  forecast targets. The JSON has no issuance field; receipt time is the
  conservative availability bound, not a fabricated issuance time.
- `forecast_bulletin`: [3-day forecast](https://services.swpc.noaa.gov/text/3-day-forecast.txt).
  The full bulletin and explicit issuance header are retained; the numerical
  table is not parsed here. Do not assign its issuance to the separately
  retrieved JSON. Header validation is not full scientific validation.
- `propagated_wind`: [Geospace rolling hour](https://services.swpc.noaa.gov/products/geospace/propagated-solar-wind-1-hour.json).
  The compact product has separate input and propagated UTC timestamps.
  Header, row shape, field types and timestamps are checked. Instrument identity,
  coordinate frame, quality flags and propagation method are not established
  by this file alone. It is not a direct calibrated L1 measurement product.
  Both latter streams remain `received_unvalidated`, not admitted physical
  measurements or parsed forecasts.

Each request retains a receipt, accepted-size body, SHA-256 of UTF-8 body,
and source-specific summary where structurally admissible. Revisions and
repeated captures are append-only. Transport errors and non-200s are not
measurements; invalid JSON/schema does not publish a summary. Response
acceptance is bounded at 64 KiB after receipt, HTTP timeout 10 s, connect
timeout 3 s, no redirects. Existing 250 MiB database guard is checked before
each request. No new public grants, raw mirror or external service.
Use NOAA attribution; no third-party rights inferred.

Offline fixture (existing PostgreSQL 17 image):
```sh
bash experiments/supabase-projection/test_noaa_prospective.sh LOCAL_POSTGRES17_IMAGE_ID
```
Apply reviewed `noaa_prospective.sql` once; call
`observatory_sync.collect_noaa_prospective(text)` as owner for each of the
three source IDs above. Inspect actual receipts and timestamps. Only after
live acceptance run `activate_noaa_prospective.sql` once as the cron owner.
It schedules two forecast polls per 3h cycle and wind at :04/:34 UTC for
seven days, then each job self-unschedules. Stop early using
`cron.unschedule` with the exact job name from that file. No other jobs
are altered. At most ~448 nominal captures in seven days, plus canaries;
current bodies ~2/7/7 KB, about 3 MB uncompressed in total, before row
overhead; maximum accepted body budget ~28 MiB. Verify actual size/cadence
and failure classes before extending. Missing polls and unvalidated
payloads do not count as usable measurements.

Future evaluation uses only forecasts already captured before the relevant
3h target, matches valid observed Kp at the same target, and compares
fixed lead-time bins with persistence based on information then available.
Record repeated issuance/target pairs without treating them as independent
events. No medical or model-quality predictions, no retroactive reclassification
of archived forecasts, no causal claim or widening #11.

## Operational GIRO foF2 pilot (#122)

The [GIRO FastChar](https://giro.uml.edu/didbase/scaled.php) public read form
returns station-specific UTC measurements derived from ionograms. Its form
uses POST for a read query, with fixed foF2 selection, explicit Search submit
and three-hour overlapping UTC intervals. Fixed stations: JR055 (Juliusruh,
Leibniz Institute of Atmospheric Physics), MZ152 (Warsaw), TR169 (Tromso).
Observed live cadence/availability differs by station; do not assume common
regular samples. Values are MHz, CS is provider autoscaling confidence
0–100, 999 manual, -1 unknown. QD is retained as the provider token, not
decoded or used to assert scientific validation. `available` means a
structurally valid nonempty response with its latest tag within 45 minutes
of receipt, not complete coverage or validated calibration. Counts of
CS>=70 (including manual) and unknown confidence are separate. A zero
row count is not a zero frequency; unexpected row format is a recorded
failure, never a substitute value.

Each private append-only receipt retains station, query start/end,
generation, receipt/measurement times, HTTP status, accepted body hash
(UTF-8 text), byte count, parsed selected numeric rows and error class.
No raw body or provider guest/IP header is stored. Repeated overlapping
measurements remain separately timestamped revisions; choose an as-of
receipt per station/tag for prospective analysis, not a naive union or
silent overwrite. Cap 64 KiB after receipt, 256 rows/window, 10 s HTTP
timeout, 3 s connect timeout, no redirects and existing 250 MiB guard.
Respect 429 and access restrictions; no automatic retry storm.

[GIRO rules](https://giro.uml.edu/didbase/RulesOfTheRoad.html):
CC BY-NC-SA 4.0, noncommercial research only, sharing restricted to current
LGDC account holders; no public redistribution of selected or raw rows.
Acknowledge original station providers and Lowell GIRO Data Center,
Reinisch & Galkin (2011), DOI 10.5047/eps.2011.03.001, and
http://spase.info/SMWG/Observatory/GIRO; consult station contacts before
scientific publication and offer coauthorship per rules. No provider
contact or publication authorized by this pilot.

Offline fixture (existing PostgreSQL 17 image):
```sh
bash experiments/supabase-projection/test_giro_capture.sh LOCAL_POSTGRES17_IMAGE_ID
```
Apply reviewed `giro_capture.sql` once and manually invoke
`observatory_sync.collect_giro(text)` for JR055, MZ152, TR169 as owner.
Inspect receipts, counts and confidence. Only then apply
`activate_giro.sql` once as the cron owner. The three jobs run every 30
minutes at staggered minutes 09/39, 10/40, 12/42 UTC and self-unschedule
after seven days. Stop early using the exact names in that file. At most
1008 nominal requests in seven days plus manual acceptance; live responses
are currently about 1–3 KB each, selected JSON rows larger than text;
measure actual database growth and coverage before extending. All existing
collectors and permissions remain unchanged. No #11 scope expansion.
