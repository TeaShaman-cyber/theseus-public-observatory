# R05-S — GWTC-1 short-record matched whitening feasibility

Issue #88. The long-record R05 plan is preserved in source-plan.json.
Long-record acquisition timed out (36,958,287 of 125,865,927 bytes
after 90 s for the first source); no long-record inference. The short
feasibility design was separately fixed in #88 before strain analysis.
Historical proposal: ten GW events and twenty same-detector background
segments, fixed MFDFA, IAAFT and statistical comparison. The historical
proposal was not an executed test; R05-S is not its exact replication.

All ten BBH events in GWTC-1-confident, L1, versioned 32 s 4096 Hz files.
GW170817 excluded as BNS before analysis. The source catalog and exact
HDF5 files are retained, with local SHA256, metadata and verification
timestamps in source-receipt.json. File mtime is not authoritative
acquisition time; exact acquisition timestamps are unknown. No publisher
digest was obtained for these versions. Source: GWOSC/LIGO/Virgo,
https://gwosc.org/GWTC-1/ and https://gwosc.org/eventportaldocs/
(CC BY 4.0, https://creativecommons.org/licenses/by/4.0/).
Please follow https://gwosc.org/acknowledgement/ guidelines.

Relative to floor(GPS), four disjoint 4 s PSD blocks at
[-15,-11),[-6,-2),[2,6),[10,14). Arithmetic mean of four Hann
periodograms, constant detrend. Padded 4 s windows centered at -8,0,+8 s,
Tukey .25 taper, Fourier ASD whitening, Butterworth order 4 SOS
zero-phase 20–300Hz bandpass, central 2 s crop and RMS normalization.
All selected seconds satisfy DATA, CBC_CAT1, CBC_CAT2 and no CBC/BURST
hardware injections. Other injection bits retained, not assumed absent.
No interpolated time samples, no replaced or tuned windows. PSD variance
from four blocks is substantial; common PSD does not ensure exchangeability.
Reference whitening approach:
https://gwosc.org/s/events/GW150914/LOSC_Event_tutorial_GW150914.html

Primary C14 db2 signed narrow contrast. Each event earns 0–2 points,
one for each of its two controls strictly below its contrast.
Secondary db3, MFDFA signed narrow contrast and narrow width;
historical-style MFDFA broad width uses q=-5..5 step .5 and ten log
scales 10..2048, polynomial order 2. Broad grid is a stress diagnostic,
not calibrated by C14. N8192 is a deliberate choice to preserve C14,
not the historical approximate 2000–5000 points.

| Statistic | Sum (out of 20) |
|---|---:|
| db2 primary | 6 |
| db3 secondary | 13 |
| MFDFA narrow signed | 6 |
| MFDFA narrow width | 6 |
| MFDFA broad width | 8 |

All 10 triplets complete. Primary criterion NOT_SUPPORTED (6 < 17).
Exact reference conditional on 10 independent uniform ranks {0,1,2}:
coefficients of (1+x+x^2)^10, tail >=17 = 276/59049 (~.0046740842).
Wolfram mcporter 0.13.8 via existing pinned Node24 workbench executes
rank-null.wl; independent enumeration of all 59049 rank assignments
matches every coefficient. This is a hypothetical null, NOT an
astrophysically calibrated p-value. Event selection by detection, colored
nonstationary noise and neighboring controls may violate assumptions.
Do not infer multifractality, GW detection performance, or TID truth.
No IAAFT yet, no full historical protocol, no long-record analysis.
One detector, known event class, GW150914 previously analyzed.
No posthoc selection of db3 as a replacement primary metric.

Reproduce: Python3.12.3, requirements.lock, OPENBLAS_NUM_THREADS=1.
Run python -m unittest test_r05 -v and python r05.py sources.
Five focused tests, byte-identical replay, 10 source hashes,
30 windows, 50 ranks, exact null count enumeration verified.
Lean cached runner unavailable in this runtime check; no formal
probability claim. No need for another formalization of the finite
enumeration. Wolfram raw output and parsed structured payload retained.
