# R07 — numerical fidelity of physical IAAFT surrogates (#88)

Plan registered before computation: #88 comment 7261419117.
All ten fixed R05LC L1 records, three whitened 2s windows per event.
No replacements, no new filtering, unchanged C06 kernel (byte-identical
to merged C15 baseline). B20, <=150 iterations, seed
SeedSequence([20261204,event_index,window_index,k]).
Same C15 acceptance rule: all 20 exact marginals, distinct hashes
including from original, unweighted relative centered rFFT magnitude
L2 <=.02. Weighted full-spectrum diagnostic separately; DC/Nyquist
weight1, interiors2. Per-band errors separately. All reconstructed
source, PSD, training, raw and whitened arrays matched R05LC receipts.
Each parent event analysis replayed exactly before generation.
No p-values, no claim of statistical exchangeability or valid null.

Result: 30/30 windows accepted, 600/600 surrogates within tolerance,
exact marginals, unique within each set. Median error .0019006547554,
maximum .0137862812983, maximum weighted .0137830169082.
Median relative band errors <20 / 20–300 / >300 Hz:
.0019098386/.0002647138/.0118163753. Maximum band errors
.0050481060/.0005403165/.0987017112. Low out-of-band energy can
make relative errors there large; no new band-specific gate.
82923 total iteration steps. All physical windows pass C15 numerical
gate, unlike C15 cascade. This is necessary but not sufficient for
an inferential surrogate test. #98 separately records deferred
metric-publication question, not a change to the acceptance rule.

Reproduce in R07 with requirements.lock and verified R05LC sources:
OPENBLAS_NUM_THREADS=1 python -m unittest test_fidelity -v
for i in $(seq 0 9); do
  OPENBLAS_NUM_THREADS=1 python fidelity.py /path/to/R05-downloads "$i"
done
Input manifest binds cohort result, source receipts and analysis
stack. Surrogate arrays reproducible from seeds and source hashes,
not stored redundantly. Tests compare weighted residual to full FFT
for odd/even lengths, gate failure and input-hash mismatch.
Initially an overly strict absolute decimal test failed on floating
roundoff; replaced with relative/absolute tolerance 1e-14 before any
physical computation. Parent PRs remain provisional.
