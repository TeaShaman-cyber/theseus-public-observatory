# C12 — profile, wavelet, moment and log-cumulant sensitivity

Preregistered in #80; same cascade input ensemble as C11, no holdout.
32 originals and 1248 paired permutations, N8192, scales 16..512 dyadic.
Both of Alice's predictions fail on this ensemble.

For finite positive leaders L, set Y=ln L. Estimate c2 by the
slope of the empirical population variance of Y versus ln scale.
The local quadratic approximation to the signed narrow slope contrast
h(-.5)-h(.5) is -.5*c2, not an independent width or a replacement
with an arbitrary normalization. Compute both on identical coefficients.
Tiny-q normalized contrast is a numerical check of the local limit.

| Profile and wavelet | moment orig/perm medians | moment rejects | local orig/perm medians | local rejects |
|---|---:|---:|---:|---:|
| Integrated Haar full | .02693/.04290 | 0/32 | .02504/.04285 | 0/32 |
| Integrated Haar matched | .01953/.04508 | 5/32 | .01751/.04495 | 2/32 |
| Integrated db4 | .14184/.04010 | 32/32 | .14195/.03999 | 32/32 |
| Raw Haar full | .13154/.04433 | 32/32 | .13206/.04429 | 32/32 |
| Raw Haar matched | .14395/.04622 | 32/32 | .14461/.04609 | 32/32 |
| Raw db4 | .14059/.04317 | 30/32 | .14117/.04323 | 30/32 |

A fails (local contrast .02504 < .055, 0/32 < 16/32).
B fails (integrated db4 moment 32/32 > 8/32).
A shared preprocessing step does not exclude estimator-by-profile
interaction. Haar does not annihilate linear trends in an integrated
profile; db4 has four vanishing moments. This is a plausible explanation,
not a uniquely isolated physical mechanism. Raw cascade is diagnostic
only; its continuum positive regularity has not been established.
Db4 has a different effective receptive field even with matched nominal
cell indices; the support mask does not equalize actual filter footprints.
Valid no-padding decimated convolution discards all incomplete descendant
cells. Counts per scale for db4 and matched Haar: 504,248,120,56,24,8.
Haar full: 510,254,126,62,30,14. No floor or padding.
The low count at scale 512 limits generalization. No multiplicity
adjustment; no inference about real observations or all wavelet leaders.

Reproduction: Python3.12.3, requirements.lock, OPENBLAS_NUM_THREADS=1.
In a scratch copy run python -m unittest test_c12 -v and python c12.py.
Five tests pass (first cumulant fixture corrected from two to six points
to satisfy declared minimum; no outcomes were examined before correction).
Full repeat byte-identical. All input hashes compared to C11, and all
original/surrogate integrated Haar moment contrasts match within 1e-12.
All 384 nominal ranks independently checked.
References: https://www.mathworks.com/help/wavelet/ref/dwtleader.html ;
https://publications.ut-capitole.fr/28495/1/Wendt_28495.pdf .
