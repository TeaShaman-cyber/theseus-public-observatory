# R04 — GW150914 fixed-window descriptive pilot (#86)

Preregistered before strain analysis in #86. Exact R01 files in Git,
publisher MD5 and SHA256 verified, HDF5 metadata GPS1126259446, 32 s,
4096 Hz, both DQ masks 127, injection H1=31 and L1=23 (CW bit unset).
The event-centered 2-second window [1126259461,1126259463) contains
8192 samples. Grid starts at 1126259447+2k for k=0..14; k6 and k8
excluded as guard; k7 event, 12 off-event windows. The first and last
second of the record excluded. No interpolation or timing alignment.

Raw and full-record 4th-order Butterworth SOS zero-phase bandpass
20–300Hz. No whitening (this is not the GWOSC detection procedure).
Per-window RMS normalization for conditioning; exact input hashes,
filter coefficients, RMS and masks retained. Fixed C14 estimators
integrated db2/db3 and MFDFA p2, signed h(-.5)-h(.5), scales 16..512
samples (3.90625..125 ms). No tuned frequency, lag or scale.

| Detector/processing | db2 event | off median | off min/max | off below event |
|---|---:|---:|---:|---:|
| H1 raw | .061224 | .042329 | .012394/.067372 | 9/12 |
| L1 raw | .042684 | .026605 | -.009135/.044991 | 10/12 |
| H1 bandpass | .036895 | .036874 | .026950/.044325 | 6/12 |
| L1 bandpass | .026624 | .031744 | .020186/.041757 | 3/12 |

Primary criterion (bandpassed db2 event > every off-window in both)
NOT_SUPPORTED. No posthoc choice of configuration. Secondary bandpass
db3 below counts H1 0/12, L1 5/12; MFDFA H1 5/12, L1 10/12.
This is a descriptive comparison, not a p-value; controls may be
dependent, detectors are not independent repetitions, noise colored
and nonstationary, and the short record cannot establish a suitable
noise null. L1 injection metadata caveat retained. No evidence here
for a robust positive event contrast; no inference about existence
of the GW, validity of detection pipelines or TID as a whole.
The exact historical DeepSeek input and preprocessing remain unknown.
No attempt to match the claimed historical Delta alpha numerically.

Follow-up: longer official off-event data, prospectively fixed PSD
whitening and appropriate correlated-noise null; first define the
physical prediction and independently evaluate matched controls.
Do not tune this event to achieve significance.

Python3.12.3, requirements.lock, OPENBLAS_NUM_THREADS=1. In scratch
directory: python -m unittest test_r04 -v; python r04.py.
Four tests, repeat byte-identical, 52 rows/12 summaries checked.
Sources: https://gwosc.org/events/GW150914/
and https://gwosc.org/s/events/GW150914/GW150914_tutorial.html
and https://gwosc.org/techdetails/ .
