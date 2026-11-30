# Hybrid collection and federated scientific reads

Issue #44; existing #14, #35, #13 remain the owning research lines.
Keep scheduled exporters for ephemeral observations whose history
we need to preserve. For provider-owned long-lived scientific archives,
prefer bounded remote selection, not a local mirror.

| Source ID | Route | Temporal support | Fields |
|---|---|---|---|
| nasa-omni-hourly | NASA CDAWeb HAPI 2.0 | UTC hourly interval, source midpoint | bz (GSM nT), speed (km/s), dst (nT) |
| gfz-kp-ap | Existing private remote Parquet | UTC 3h interval, definitive only | kp, ap |
| Existing probes | Existing collectors and SQL projections | Existing contracts unchanged | Existing signals |

The new entrypoint is deliberately read-only, separate from the exporters.
It emits a common window/source/route/coverage/rows envelope, with per-field
missing counts, provenance and SHA-256 of the canonical serialized selection.
NASA also provides exact response-byte digest, URL, returned parameter
metadata and retrieval time. GFZ provides the admitted source/object hashes
(not a new whole-file hash verification on every range read) and source line.
No credentials or archive copies are needed for NASA. GFZ uses the existing
exe.dev proxy and signed DuckDB httpfs. Errors fail visibly; no silent fallback.

```sh
python3 scripts/science_read.py nasa-omni-hourly \
  --start 2024-05-10T00:00:00Z --end 2024-05-11T00:00:00Z \
  --fields bz speed dst
python3 scripts/science_read.py gfz-kp-ap \
  --start 2024-05-10T00:00:00Z --end 2024-05-11T00:00:00Z
```

Bounds: whole UTC hours, half-open, at most 31 days per request.
HAPI request selects only allowlisted parameters in provider order,
20s socket timeout, 2 MiB response acceptance limit, no redirects.
Header schema and application status validated even on HTTP 200.
Provider fill sentinels become null, not zero. Missing hours remain missing.
GFZ returns only fully contained definitive 3h intervals; no interpolation.
OMNI midpoint tags converted to their hourly support, preserving the
difference from GFZ start tags. Both are retrospective observations;
historical publication availability is not established. Dst may be
provisional/quick-look; no claim of definitive OMNI values.

Canary (2026-11-28): 2024-05-10 UTC, selected for known storm conditions,
not a statistical test. NASA 24/24 rows, no fill, 1656 response bytes,
SHA256 fad3b652e437e7fb41b2af4dfb37539fd2a7937ca8e2c5c0e2cdd0b2194767c7.
GFZ 8/8 definitive intervals. SQL interval containment joined 24 hourly
rows to 8 distinct Kp exposures. Do not count those 24 rows as independent
Kp measurements or treat this selected storm as causal evidence.
Exact GFZ network byte consumption not measured. No whole NASA archive
download, no new storage object, no recurring schedule.
OPeNDAP, additional HAPI datasets and a general SQL planner remain future
adapters, not claimed operational. Pin actual selected inputs for published
experiments because provider archives can be revised.

Source metadata: https://cdaweb.gsfc.nasa.gov/hapi/info?id=OMNI2_H0_MRG1HR
and https://omniweb.gsfc.nasa.gov/html/ow_data.html .

## INTERMAGNET minute vectors and capture reconciliation (#47)

The common reader now accepts `intermagnet-minute`, with explicit station
`irt`, `kak`, `lzh`, or `had` and quality `definitive` (default)
or `best-avail`. No automatic substitution across quality classes or
stations. Maximum request duration 24h, same whole-hour CLI boundaries,
minute-level UTC support in the parser. XYZ and independent scalar F
are in nT. Header validation checks HAPI 3.1/status, station and quality
description, orientation, parameter shape/components/units/fill,
coordinates and minute-start semantics. Reject duplicate, unordered,
out-of-window and malformed rows. Missing entire minutes and channel
fill values remain missing, not zeros. A schema-valid all-fill response
has partial coverage, not a healthy observation.

```sh
python3 scripts/science_read.py intermagnet-minute --station lzh \
  --quality definitive --start 2017-09-08T01:00:00Z \
  --end 2017-09-08T02:00:00Z
```

Live canary from exe.dev, 2026-11-28: 2017-09-08 01:00–02:00 UTC,
60/60 minutes for each IRT, KAK and LZH, all four channels present.
Response sizes 5626, 5583, 5585 bytes respectively. This verifies
selective historical access; it does not establish continuous coverage
or physical coherence. Source conditions:
https://intermagnet.org/data_conditions.html .
Keep raw station data within permitted research scope; no bulk publication.

For the private operational buffer, use the existing authorized Supabase
CLI, explicit project reference, UTC six-hour boundaries and at most seven
days per query:

```sh
python3 scripts/magnetic_read.py --project-ref YOUR_PROJECT_REF \
  --start 2026-11-25T00:00:00Z --end 2026-11-29T00:00:00Z
```

This reads at most 200 attempts (rejects overflow), verifies each saved
payload hash in memory, validates received snapshots using the same
parser, and reports per-window/channel coverage and transitions between
successive schema-valid snapshots. Changed, unchanged, newly available and
subsequently missing channel values are counted separately. A failed or
malformed later attempt never erases the last valid snapshot. First and
latest valid timestamps, latest attempt status and union of ever-observed
channels are reported without exposing raw measurements. Only observed
window groups are returned, not a scheduler completeness audit. No
permanent local archive, new database table, credential or collector.

Live buffer check: eight attempts, four windows, three complete windows
with 360 minutes/1440 channels each, two valid snapshots per complete
window. All repeated channels identical (4320 comparisons total). The
fresh IRT window has two HTTP400 attempts and zero valid snapshots; do not
call this a recovered gap or a station outage. Actual 72h revisit still
needs time to occur. Synthetic fixtures demonstrate changed/recovered/lost
channels and preservation across errors; no natural revision has yet
been observed. Comparisons use parsed finite double values, not exact
decimal lexical identity; raw payload hashes preserve byte-level evidence.

## Schumann resonance measured frequencies (#50)

`schumann-nck-frequency` reads three measured modal peak-frequency
matrices (vertical electric component Ez) from the version-specific
Zenodo record [13220677](https://doi.org/10.5281/zenodo.13220677),
prepared by Tamás Bozóki, 2024-08-05, CC BY 4.0. Station Nagycenk,
Hungary (47.6 N, 16.7 E). Source metadata and exact per-file hashes
are pinned; reject changed bytes, malformed grids, nonfinite values
other than the published nan missing markers. No modeled frequency
file is admitted. Each selected mode requires a complete tiny 5662-byte
source file, read into memory, not a server-side temporal query.
The common CLI selects a subset of the decoded time tags.

```sh
python3 scripts/science_read.py schumann-nck-frequency \
  --start 2023-02-10T00:00:00Z --end 2023-02-21T00:00:00Z
```

Coverage is strictly 2023-02-10 through 20 inclusive, 48 UT labels per
day. Do not infer exact averaging support or publication time from the
half-hour labels: rows carry sample_at, not fabricated interval bounds.
No interpolation. The longer NCK files are monthly diurnal averages,
not continuous hourly measurements; separate product adapter required.
Amplitude units/support need separate validation before admission.
Live verification 2026-11-28: 528 tags, 525 finite values per mode,
three missing per mode, 16986 source bytes, selection SHA256
c868264941f6cfcedfa84ffa3e2156688903003262aeb096235a968f3c7aee86.
No data persisted on exe.dev or mirrored to Supabase. For a future
published experiment, retain pinned input identities and verify
lightning and environmental covariates before statistical inference.

## Sierra Nevada: range-based remote archive (#50)

University of Granada [dataset](https://hdl.handle.net/10481/71563),
CC BY-NC-ND 3.0. Method: Salinas et al., 2022,
https://doi.org/10.1016/j.cageo.2022.105148, section 7; original
Packaging.py at asalinas62/Sierra_Nevada_SR commit
499b41695aed7189a08e78eb76ec7598149ff1a1 confirms the positional arrays.
Internal noncommercial research only; do not publish adapted data.
Available monthly members March 2013–February 2017, each sensor
separate (0 NS, 1 EW). No new local archive or database.

```sh
python3 scripts/science_read.py schumann-sierra-nevada --sensor 0 \
  --start 2017-02-01T00:00:00Z --end 2017-02-02T00:00:00Z
```

The source ZIP is 3579685616 bytes; Last-Modified 2021-11-16 18:51:19
GMT. Require matching length, Last-Modified, HTTP206 and exact Content-Range
on every request; no redirects or full-body fallback. Python zipfile
reads the directory and one explicitly named member, checks ZIP CRC and
bounded size; 64 MiB response budget, at most 64 requests, 48 MiB member
ceiling. No strong provider ETag was supplied, so the size/date checks
are not a cryptographic version pin; record selected member SHA256.
The selected NPZ is decoded in memory. Only four small NPY arrays are
interpreted (saturation, chi-square, fitted peak amplitudes/frequencies,
time); strict dtype/shape/byte length, no pickle or execution.
Source code identifies three interleaved amplitude/frequency pairs.
Peak amplitudes are spectral amplitude values, not raw field magnitudes.
Do not compare them directly to NCK electric-field amplitudes.
Retain exact UTC start tags, including microseconds; nominal ten-minute
support, not a uniform exact grid. Nonfinite values become null, actual
coverage unknown until gap/support audit; fit/saturation indicators are
preserved, not interpreted as a passed quality filter. Only one calendar
month per call; sub-month selection requires reading that month's member.

Canary 2026-11-28: directory 98 entries, 8047 bytes transferred.
February 2017 sensor 0 member SHA256
26e9ee44b283089dd7d688ba3e8a8f5b2fb939bfbc94537333470b80ec0f2139,
16139826 decoded bytes, 14689647 HTTP range bytes in six requests.
1662 distinct records, first 2017-02-01T02:24:21.355000Z,
last 2017-02-26T21:36:46.437000Z; all three frequency columns finite,
not proof of month completeness. Common CLI day selection yielded 101
records; selection digest
b8df5d8e4bbf5848658524f7ffe96f669c6d35ea1f965b11508dd4374f03260d.
No whole-archive download or persistent data files. EW not yet tested
live. No inference or quality-filter threshold selected.

### Lightning control access feasibility

New WGLC 2026 release [Zenodo 20277101](https://zenodo.org/records/20277101)
covers 2010–2025, overlapping both SR products. Separate NetCDF4 files,
rather than the older 1.1 GB ZIP. The daily 0.5-degree grid file is
1963832881 bytes, publisher MD5 45d5d39387fe4a1748dac51a90f9fa4e.
Live Range 0–511 returned 206 and the HDF5 signature, no ETag or
Last-Modified. Only the signature/transport is verified, not any
lightning observations. Need a bounded HDF5/NetCDF subset reader
with explicit source version, coordinate/time axes, fill and chunk
semantics. No such library in the current pinned QA environment.
Do not install an unpinned dependency or download the whole object.
README and metadata disagree on CC BY-SA 4.0 versus CC BY 4.0;
resolve before redistribution. Daily density is not hourly lightning
and cannot explain individual ten-minute SR events without a
separately justified temporal model.

## WGLC daily lightning density (#53)

The versioned 2026 WGLC release (Kaplan and Lau,
https://doi.org/10.5281/zenodo.20277101) is now selectively readable via
HDF5 on a bounded HTTP range cache. The actual daily NetCDF has 5844 days
(2010-01-01 through 2025-12-31), 360 latitude and 720 longitude centers,
0.5 degree spacing. The README's time dimension count is stale.
Density units are strokes km^-2 day^-1; source counts are corrected for
detection efficiency. Only density is admitted, not power fields.
Zero is a valid value, -9999 is missing. Coordinates, dimension order,
units, time origin/calendar, chunk shape, fill and scaling metadata
are validated before reading the selected data. No interpolation.

Use a dedicated optional environment (pinned Python 3.12 test route):

```sh
python3 -m venv /tmp/wglc-venv
/tmp/wglc-venv/bin/pip install --only-binary=:all: -r experiments/wglc/requirements.txt
/tmp/wglc-venv/bin/python scripts/science_read.py wglc-daily-density \
  --start 2023-02-10T00:00:00Z --end 2023-02-13T00:00:00Z \
  --bbox 46 48 16 18
/tmp/wglc-venv/bin/python -m unittest discover -s experiments/wglc -v
```

Bounds: at most 31 complete UTC days; bounding box at most 10 degrees
per axis, non-wrapping, half-open cell-center selection. Split antimeridian
queries explicitly. HDF5 file-object access caches 256 KiB blocks in memory
with 32 MiB / 128 requests per query and fails closed on range mismatch.
The versioned URL, file size and internal DOI are checked; no strong ETag
or Last-Modified is available. Publisher MD5 recorded, NOT verified
over the full file. Slice SHA256 records the exact normalized result.
No disk mirror, new storage service or scheduler. Optional HDF5 packages
are pinned separately; no impact on existing readers. Dedicated CI runs
a real synthetic chunked HDF5 fixture, including missing/zero and axis drift.

Live checks 2026-11-28: three UTC days, 16 cells per day, 48 values each.
Hungary bbox [46,48,16,18]: all 48 valid zeros.
Equatorial Africa bbox [-5,-3,25,27]: 20 nonzero values, all 48 valid.
Each query transferred 1160753 bytes, five ranges, out of 1963832881.
Normalized slice hashes:
e96896ecdd4a50281785f2de57578b32bdc5361e372b00ee371ec894bdae7d8f
and 647045b4d653f315dbc8cd144b2c46c43625bd5f5f1a6b5e3cc1e74ae9ba4faf.
Common CLI reproduces the Hungary digest. These are feasibility samples,
not an estimate of global lightning or SR coupling. The daily resolution
and local box are insufficient to explain sub-hourly SR dynamics; define
global source-region aggregations and daily estimands separately.

License discrepancy remains (Zenodo CC BY 4.0 vs file README CC BY-SA
4.0). No raw or transformed dataset is republished here; internal research
only until resolved. Cite both methodology papers:
https://doi.org/10.5194/essd-13-3219-2021 and
https://doi.org/10.5194/essd-14-5665-2022.

### Missingness contract

For OMNI and GFZ, per-field missing counts include both explicit fill/null
values and absent expected intervals. A missing interval contributes once
to each selected field. No synthetic measurement row or zero is inserted.
Coverage is partial when an expected interval is absent. GFZ counts only
fully contained definitive three-hour slots. CLI regression tests cover
all six source routes with synthetic boundary responses, invalid options,
window validation, canonical selection digest and failure without fallback.

## Offline agent discovery

The existing science CLI provides a machine-readable, versioned description
of its six implemented read routes. These commands do not contact providers,
open storage, read data or require optional HDF5 dependencies:

```sh
python3 scripts/science_read.py --catalog
python3 scripts/science_read.py --describe intermagnet-minute
```

Schema version 1 returns `availability: not_checked` and each source has
`coverage: unknown`. `archive_bounds` describes admitted selection limits,
not continuous coverage, and uses a half-open interval. Null means the
property is not established by the catalog, not unlimited or zero.
`max_window_hours` is the upper bound of a CLI selection; calendar-month,
archive and alignment constraints also apply. `max_response_bytes` is the
accepted size of an individual response, not total network consumption.
`max_transfer_bytes` is the configured aggregate range-reader budget.
`max_requests` describes logical reader requests, not a measured network
request count. A null GFZ transfer budget is not an assurance of bounded
network consumption. Field values identify units where established; null
units are not an assertion of dimensionlessness. Options are CLI names
without the leading double hyphen. No redistribution rights are inferred
from public access.

Discovery is distinct from reading: do not mix discovery and read options.
A successful catalog response proves the local interface is configured,
not that credentials, remote sources, coverage or data quality are live.
Use the actual bounded read and inspect the existing coverage and selection
digest before planning an analysis. No new source, service or browser
dependency is introduced.

## Agent research plan (offline preflight)

```sh
python3 scripts/research_plan.py < experiments/research-plan/example.json
```

This JSON-in/JSON-out CLI compiles a declarative plan into explicit read
arguments. It does **not** run the reads, execute a method, authorize access,
or establish scientific validity. Its status `SELECTIONS_VALIDATED` means
only that local selection constraints passed. Availability and method
validation are `not_checked`, inference is `NONE`.

Plan schema v1 requires exactly: `schema_version`, `question`,
`hypothesis`, `method`, `controls`, `stop_rule`, `selections`.
Each selection has a unique `id`, `source`, half-open `start` and
`end` UTC strings, and an `options` object with source-specific CLI
options. Text is declarative, not code. The compiler rejects duplicate
JSON keys, nonfinite values, unsupported options, out-of-bounds windows,
and ambiguous input. Pilot limits are 64 KiB UTF-8 input, 1–16 selections,
1–16 controls and 4096 characters per text field; these are implementation
limits, not scientific sample-size recommendations.

The response retains the normalized plan, separate SHA-256 digests of
the normalized plan and current catalog mapping, and an ordered list
of fixed-script argv arrays (without the Python interpreter).
Digests use Python JSON with sorted keys, compact separators, ASCII
escaping and no NaN. They identify the declaration and metadata, not
observed input data or exact source code. Default field ordering and
quality are made explicit. Per-read bounds and rights are preserved;
unknown budgets remain null and are not an aggregate budget guarantee.
Use argv as separate arguments, never interpolate into a shell command.

The included example is a feasibility plan, not a registered scientific
hypothesis or evidence. A later execution receipt must bind exact
repository revision, inputs, coverage, method/version, seed if applicable,
and output hashes. Do not treat preflight as proof that the method has
been pre-registered before inspecting outcomes, or that source revisions,
permissions and actual coverage have been verified. Existing science
readers remain the only path to measurement receipts.

## Sequential input execution (library pilot)

```python
from scripts.research_execute import execute, read_from_science_cli

# Explicit call performs the selected reads; no scheduling or automatic execution.
receipt = execute(plan, read_from_science_cli)
```

The caller supplies a trusted reader adapter. The provided adapter uses the
existing science CLI parser and reader functions, without invoking a shell.
The plan is recompiled before the first read. Each selection is attempted
once, in plan order; a reader exception or inconsistent receipt stops the
sequence. Later entries are `not_run`. Already accepted receipts remain
in the result, with their normalized row and full receipt digests. No failed
entry is represented as a measurement.

The binding checks source, route, selected window, selected station/quality/
sensor, numeric field types, row digest, time support, duplicate coordinates/
timestamps, expected regular grid and missing counts. WGLC uses the existing
cell-center selection. Sierra remains irregular with unknown coverage.
The reader is still responsible for upstream validation and source identity.
Hashes identify content, not authenticated origin; the pilot does not verify
the executable revision, implement a global transfer/time budget, or persist
results. The caller must establish runtime identity and access permission,
including source restrictions, separately. An accepted receipt is
`INPUTS_REQUIRE_REVIEW`, not an analysis authorization or inference.
No method text is executed. Synthetic tests cover all six reader routes;
no live multi-source execution has been performed for this pilot.

## Committed source bundle preflight

```sh
python3 scripts/research_source.py --revision "$(git rev-parse HEAD)" \
  < experiments/research-plan/example.json
```

Use only a trusted, reviewed repository revision. This offline command
captures an explicit allowlist of regular committed research compiler,
executor and reader files, dependency declarations and the GFZ storage
descriptor. It resolves a full SHA-1 commit and tree, ignores Git replace
refs and reads the blobs rather than working-tree files. The manifest
records each file's Git blob ID, length and SHA-256. Input is capped at
64 KiB, committed bundle at 1 MiB, and the isolated preflight child at
30 seconds. The child uses the captured code in a private temporary
directory with Python isolated/no-site/no-bytecode flags. Captured bytes
are checked again after preflight. The snapshot is removed on completion.

The receipt binds the source manifest and compiled plan, reports the
Python version, and explicitly states `execution: NOT_RUN` and
`runtime_attestation: not_established`. This is not a sandbox for
untrusted revisions, a signature, an attestation of the runtime or
installed dependencies, a check of provider data, or evidence of actual
scientific execution. No live read is triggered. A future execution
entrypoint must bind actual input receipts and runtime/dependency identity
to the same captured source, and enforce aggregate resource limits.

## Pinned input execution pilot (Linux/POSIX)

The explicit execution entrypoint is
`python3 scripts/research_run.py --revision FULL_COMMIT --execute < plan.json`.
Use a trusted reviewed revision containing the runner. This mode actually
requests data; the preflight commands above remain offline. The pilot
admits only OMNI, INTERMAGNET and NCK: no optional Python packages or
private storage access. GFZ, Sierra and WGLC remain available through the
existing individual readers, but not this aggregate runner.

The captured worker and launcher must agree on limits before any read.
The whole plan must fit 32 logical requests and 16 MiB of declared
response-read capacity (each response allowance includes the overflow
sentinel byte); no retries. These are admission bounds on reader payload
reads, not measured HTTP/TLS wire bytes. Wire bytes remain unknown.
The read phase has a 120-second deadline, each subprocess at most 50
seconds, and bounded stdout (2 MiB per read, 34 MiB overall). A separate
135-second outer timeout kills the worker process group; on outer failure
there is no successful receipt and partial data may be lost. Ordinary
read errors preserve earlier receipts and prevent later reads. Budget
rejection occurs before reading. A successful return still requires
scientific review; methods are not executed.

The result binds the committed 14-file bundle, plan, and complete result
with hashes. Python runs with isolated/no-site/no-bytecode flags; this
is not a hostile-code sandbox, dependency/OS attestation or a guarantee
of permission to redistribute data. Runtime attestation is not
established. No persistent result storage or automatic collection is
introduced. Synthetic committed reader fixtures exercise the execution
path in QA; live provider execution is not part of CI.

## Durable local checkpoint journal (library pilot)

The journal uses Python's standard SQLite interface on a trusted local POSIX
filesystem, with full synchronous commits, an exclusive advisory lock and a
new private directory (0700). It retains an immutable identity consisting of
plan, catalog and source-bundle digests and ordered selection IDs. The caller
must supply the verified source-bundle identity; this library does not capture
or attest executable code itself.

Before each reader call, a start event is committed. Each terminal receipt is
committed separately, before the next selection begins. Opening an existing
journal checks identity and ordered transitions; execution also revalidates
retained measurement receipts against the original selection and digest.
A complete retained prefix is reused, not reread. A start without a terminal
receipt is `INTERRUPTED_UNKNOWN`, and no further reads occur. Explicit read
or receipt failure is terminal too. Only a prefix of received entries permits
continuation into untouched selections. The journal never retries a started
selection. A complete result still requires scientific review.

This is a library pilot, not yet wired into the pinned execution CLI. Use
`Journal.create(path, identity, ids)` or `Journal.open(path, identity, ids)`
as a context manager, then `research_journal.execute(plan, reader, store)`.
A caller must ensure the reader's time/transfer budget and runtime identity.
No shared database service, data publication, scheduler, automatic cleanup,
or retry policy is introduced. The directory owner is responsible for retention
and source restrictions. SQLite durability assumes a functioning local disk
and filesystem; this is not tamper-proof evidence against a privileged writer
or recovery from disk loss. Synthetic process-exit tests exercise both sides
of the committed receipt boundary.

## Pinned execution with durable recovery (Linux)

For a reviewed revision containing the journal integration, use an
explicit new private local directory or resume the same journal:

```sh
python3 scripts/research_run.py --revision FULL_COMMIT --execute --journal /private/run-001 < plan.json
python3 scripts/research_run.py --revision FULL_COMMIT --execute --resume /private/run-001 < plan.json
```

The caller chooses a trusted local parent directory outside public
projections and owns retention. The captured bundle now includes
the journal module (15 files). All-source reservation is checked before
opening the journal; source, plan, catalog, selection order and budget
must agree on resume. The original 120-second read budget starts at
journal creation; elapsed Linux CLOCK_BOOTTIME includes downtime.
A different boot or expired deadline permits no new reads.
Only untouched selections may execute within the remaining budget;
an ambiguous start or a terminal failure is never retried. A completed
journal can be read back even after expiration. Each read is also
bounded by its original per-read timeout and current remaining budget.

The clock contract assumes the same trusted Linux clock domain.
The journal is not a portable time authority or protected against
privileged manipulation. Pre-integration library journals remain readable via the unbudgeted library
API, but are not migrated or resumed by this CLI. Transient mode retains
the previous 14-file capture and two-argument worker interface. A receipt
returned after the durable deadline is rejected, including across suspend. No new
provider calls were performed in QA; the pinned synthetic fixture
counts calls across create/resume and rejects conflicting identities.

## Relaxation method input screen (#100)

The first deterministic method-specific audit is an offline library, not a
second planner or an autonomous scientist:

```python
from scripts.relaxation_screen import screen
audit = screen(result, train_ids, holdout_ids, warmup_hours=48)
```

Here result is the inner research_execute result (research_run's result
field). The caller must preserve the outer pinned-source receipt and verify
its identity separately. This audit recompiles the plan, revalidates the
selected input receipts and hashes, and requires exactly all selections in
chronological nonoverlapping train/holdout order. Only OMNI hourly Bz,
speed and Dst selections are admitted. Missing values or whole missing
intervals split contiguous episodes; each episode loses its fixed warmup.
Adjacent selections in the same partition carry continuity and warmup
state across boundaries; the train/holdout boundary always resets state.
Segment lengths are per-selection fragments, not global episode counts.
Report missing rows, warmup exclusions, scored counts, and raw/scored Dst
minimum per selection. An excluded minimum is a diagnostic requiring
review, not a reason to tune exclusions after observing outcomes.
No scored rows in either entire partition means INSUFFICIENT_INPUTS; otherwise
INPUTS_REQUIRE_REVIEW, never a scientific acceptance or authorization to
fit. No data reads, interpolation, fitting, new database or scheduler.
Input SHA256 binds the existing result; it is not an authenticated source
or runtime attestation. Supabase remains the existing private projection
and archive plane; Kusto/DuckDB remain optional analytical projections.
Scientific methods and shared-resource coordination require their own
tested contracts when needed.

Replay of the five retained NASA pilot inputs (math-research-lab#210,
comment 7284817672) yields 436 train and 325 holdout scored hours, and
detects the excluded May 2024 minimum: -406 nT raw versus -198 nT scored.
This is a retrospective replay, not an independent experiment.

## Registered exploratory relaxation comparison (#100)

Optional numerical library, with separately pinned dependencies and fixture CI:

```sh
python3.13 -m venv /tmp/observatory-relaxation
/tmp/observatory-relaxation/bin/python -m pip install --require-hashes --only-binary=:all: -r experiments/relaxation/requirements.lock
/tmp/observatory-relaxation/bin/python -m unittest discover -s experiments/relaxation -v
```

```python
from scripts.relaxation_compare import compare
receipt = compare(result, train_ids, holdout_ids, warmup_hours=48)
```

Consumes the same inner input result and revalidates the screen. No
network or database writes. Reject insufficient inputs before fitting.
Use measured hourly Bz and speed to derive max(0,-V*Bz/1000-0.5) mV/m;
target -Dst in nT. Zero initial state for each contiguous episode;
same-partition adjacent windows preserve state, train/holdout never
share state. Evaluate both same-bin and one-hour driver lag, without
choosing the lag on holdout. Fixed grids: time constants 1,2,4,6,7.7,
10,15,20,30,48,72,96 hours; beta shape .02,.05,.1,.15,.2,.24,.249.
Static, one/two positive RC modes, normalized beta kernel (integrated
bin masses via regularized incomplete beta), and variable decay
2.4 exp(9.74/(4.69+driver+0.5)) hours. The last is an O'Brien-style
approximation, not the full pressure-corrected physical model.
Fit free intercept and nonnegative gains using train-only NNLS;
select candidate within each family on training RMSE, then score
all families on holdout, both pooled and per window; windows with zero
scored rows have null metrics, not zero error. No winning
model or statistical significance is inferred. Record input audit,
configuration digest, runtime package versions; caller retains
exact method Git revision and outer input receipt separately.
No automatic source selection, scientific acceptance, or publication.
Excluded extrema remain explicit, and the 48 h warmup is not
a guarantee of equilibration for the longest modeled times.

Historical five-window replay (same data as math#210, not a new
holdout): ten lag/family RMSE values match the original exploratory
script within 1e-8 nT on Python 3.13.18 / NumPy 2.2.6 / SciPy 1.15.3.
