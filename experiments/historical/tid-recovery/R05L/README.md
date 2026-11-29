# R05-L — long-record feasibility (#88)

The original fixed ten-event GWTC-1 L1 design remains the target.
This is the first-event feasibility checkpoint, not a complete cohort.
The GW150914-v3 official 4096s file was assembled from 16 verified
HTTP 206 ranges; exact range lengths, total 125865927 bytes and the
independently downloaded 36958287-byte prefix matched. Source hash
in source-receipt.json binds the bytes; publisher digest and ETag
were not obtained. Retain the local full file and pinned public URL,
not an oversized Git blob. Exact acquisition time unknown.

Fixed PSD training interval [-1024,-512) from floor(event GPS),
128 nonoverlapping four-second blocks, require at least 64 valid
blocks. All 128 valid for the first event. Fixed padded eight-second
windows at offsets -64,0,+64. Same flags and estimators as R05-S,
Tukey .25 taper, PSD linearly interpolated on the eight-second FFT
frequency grid, 20–300 Hz bandpass and central two-second crop.
No interpolation of time samples. No posthoc selection.

| GW150914 L1 | -64s | event | +64s |
|---|---:|---:|---:|
| db2 | .02173523 | .00806626 | .02321425 |
| broad MFDFA | .78428183 | .83702608 | .84705660 |

Ranks db2=0, db3=0, narrow MFDFA=1, narrow width=1, broad MFDFA=1.
No aggregate rank or gate until ten complete events. Nine records
explicitly UNAVAILABLE; no inference about the cohort. IAAFT not run
here. No claim that whitening guarantees a stationary null.

Reproduce in R05L with pinned requirements and Python3.12.3:
python -m unittest test_long -v
python long.py /path/to/verified/long/files
The runner reads source-plan.json from R05 and source-receipt.json
here, validates exact bytes before parsing, checks selected flags and
records training/sample/PSD hashes. Four focused tests and
byte-identical replay. Source data: GWOSC/LIGO/Virgo, CC BY 4.0,
https://gwosc.org/GWTC-1/ and https://gwosc.org/acknowledgement/.

Review follow-up: independently reread all sixteen ranges and compared
every byte to the assembled local file. Per-range request, response
Content-Range, byte count, SHA256 and selected returned headers retained
in source-receipt.json. These are new verification receipts, not recovered
original headers. Replay distinguishes missing receipt, missing file and
failed receipt; all nine absent events are MISSING_RECEIPT_AND_FILE.
analysis-sources.json binds the source plan and R05 module/estimator
manifest, with transitive digests verified by R05. Six tests; original
first-event numerical record unchanged.
