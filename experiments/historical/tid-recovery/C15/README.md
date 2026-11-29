# C15 — IAAFT numerical fidelity qualification (#91)

Fixed plan in #91: seed base20261203, four fresh originals per C06
class, 20 independent IAAFT starts each. Fifth control is the same
white input as class 0, filtered with R04 20–300 Hz SOS and RMS
normalized. N8192. Reuse C04 kernel through C06 baseline, maximum
150 iterations; best relative centered rFFT amplitude L2 residual.
All 20 outputs must retain exact sorted marginal, residual <=.02,
and distinct byte hashes (including from original). No p-values.

| Class | Accepted originals | Surrogates within tolerance | Median residual |
|---|---:|---:|---:|
| white | 4/4 | 80/80 | .00044963 |
| Student t3 | 4/4 | 80/80 | .00056803 |
| ARFIMA | 4/4 | 80/80 | .00045038 |
| cascade | 0/4 | 0/80 | .38326968 |
| bandpass white | 4/4 | 80/80 | .00462456 |

Cascade maximum residual .41235866. Bandpass maximum global residual
.01273674; median relative spectral amplitude errors below20Hz,
20–300Hz, above300Hz = .00078024/.00028217/.0310592. Global
fidelity therefore does not guarantee fidelity in every band.
Exact marginal is necessary but not sufficient.
Band energy fractions are explicitly unweighted rFFT squared-amplitude
fractions, not physical one-sided PSD integrals.

First attempted implementation had an incorrect module reference,
caught before computation by test. First successful numerical run
used independent instead of paired bandpass inputs, contrary to #91.
Preserve that output as unpaired-diagnostic.json.gz (not acceptance
evidence); repair generator to original preregistered pairing and
add paired-input regression test. All other 16 rows unchanged.
No acceptance thresholds changed; both bandpass ensembles pass global
criterion. Final output repeated byte-identically.

This is only numerical feasibility on small synthetic cohorts. No
validated IAAFT exchangeability, stationarity, nonlinear-null or
false-alarm claim. Do not interpret rejected cascade surrogate sets.
Historical physical protocol still pending; first check numerical
fidelity on each actual event/control and qualify statistical null.
B20 cannot support a rank p<.01 (minimum 1/21).

Reproduce: Python3.12.3, requirements.lock, OPENBLAS_NUM_THREADS=1,
python -m unittest test_c15 -v; python c15.py. Five tests. Local
deterministic path; no external SaaS required.
