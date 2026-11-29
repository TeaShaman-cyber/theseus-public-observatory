# R05LC — complete preregistered long-record cohort (#88)

Continuation of R05L, using exactly the original ten-event GWTC-1 BBH
L1 source plan and unchanged long.analyse. The first-event R05L
receipt/result remain immutable, because R06 binds them. No new
estimator, event selection, time window or threshold. Original long
plan and criterion in issue #88. All 10 events complete; 128/128
valid PSD training blocks per event, 30 two-second analysis windows.
No event substitution, missing result or exclusion.

| Statistic | rank sum /20 |
|---|---:|
| db2 primary | 10 |
| db3 | 13 |
| MFDFA narrow signed | 6 |
| MFDFA narrow width | 6 |
| MFDFA broad width | 13 |

Primary criterion >=17 NOT_SUPPORTED. Neither secondary reaches 17
(descriptive, not a separate multiplicity-adjusted test).
The hypothetical independent uniform-rank reference is not a
calibrated physical p-value. No claim about detection of gravitational
waves or TID as a whole; no IAAFT-based inference. The historical
proposal is not exactly replicated (IAAFT statistical qualification
pending). No change to the criterion based on R06 injection results.

Sources: 10 versioned GWOSC L1 4096s files, 1,269,375,741 total bytes.
157 exact HTTP ranges with request, response range, length, SHA256 and
selected response headers; GW150914 receipts are the independent
full reread in R05L. Other nine newly acquired in catalog order.
One GW151012 502 recovered by requesting only missing range. Local
source digests, not publisher checksums; exact acquisition times
unknown. All source digests and range bytes independently rechecked.
Original full files retained locally and recoverable from pinned
public URLs/hashes; no large raw blobs committed. GWOSC/LIGO/Virgo,
https://gwosc.org/GWTC-1/ , https://gwosc.org/acknowledgement/ .

Reproduce: Python3.12.3, requirements.lock, OPENBLAS_NUM_THREADS=1,
python -m unittest test_replay -v
python replay.py /path/to/verified/long/files
Parent manifest binds R05L and transitive analysis source plan.
Each new per-event receipt and numerical analysis retained separately.
Replay verifies previous results, exact event set/order and ranks;
no aggregate criterion for incomplete cohort. Full result replay
byte identical, independent readback of 50 ranks, all 157 range hashes.
Four focused tests. This branch is provisional until parent review.
