# C11 — finite discrete Haar leader sensitivity pilot (#78)

Predeclared in issue #78 before execution. This is exploratory method
qualification, not a continuum multifractal-spectrum validation or a
physical hypothesis test. C06 reference frozen at
612bec0d6005fe32e4ae9470874242ecb2657ff8 (recovery PR #77).

Both methods use identical centered-profile inputs, dyadic scale supports,
q grids and permutation draws. Haar detail = absolute difference of the
two half-cell means divided by two (L1 normalization); leader is the maximum
over all observed descendant dyadic coefficients in three adjacent cells.
No padding; exclude outer cells. The wavelet has one vanishing moment
and is discontinuous. Finite resolution and integration/centering choice
can strongly alter results. Positive uniform regularity and adequate
wavelet smoothness for continuum formalism have not been established.
No zeros floored; invalid leaders reject the run. N512 common/adaptive
has only three fitted scales (16,32,64), not adequate by itself to certify
scaling. MFDFA on dyadic scales differs from historical C06 scale grid.

## Results

256 original series, 9984 permutations, 6144 individual upper-tail ranks.
N8192 adaptive (16,32,64,128,256,512), medians and nominal p<=.05 counts
for signed narrow slope contrast and wide alpha width, respectively:

| Process | WL wide width | MFDFA wide width | WL reject narrow/wide | MFDFA reject narrow/wide |
|---|---:|---:|---:|---:|
| White | .05423 | .05167 | 1/2 | 1/1 |
| Student t3 | .34480 | .39357 | 2/3 | 0/1 |
| ARFIMA | .11532 | .04074 | 12/13 | 2/3 |
| Cascade | .52199 | 1.14647 | 0/2 | 32/17 |

Predeclared A: NOT_SUPPORTED_IN_PILOT (cascade WL narrow 0/32 vs target >=24/32).
B: DESCRIPTIVE_SUPPORT: t3 median paired WL-minus-MFDFA wide width
-.01764 adaptive; -.18943 common at N8192. Moderate q +/-2 adaptive
medians .14836 vs .13365, so reduction is not general across q.
C: DESCRIPTIVE_SUPPORT: fixed 16/32/64 white WL median wide width
.22826 (N512) -> .08249 (N8192).
Cascade WL observed/permutation medians narrow signed .02693/.04290,
wide .52199/.58295; observed > perm median 5/32 and 9/32.
MFDFA corresponding medians .12724/.06877 and 1.14647/.95098.
Do not interpret a ratio as additive marginal fraction.
ARFIMA is not exchangeable. No multiplicity correction or calibrated
claim across metrics. q=4 for t3 is finite-sample stress, not a
population moment. No posthoc directional test or parameter selection.
Same historical synthetic series, not independent unseen-data validation.

Next scientific question: does the null result depend on centered
profile, finite-resolution leader support, Haar's single vanishing moment,
or the choice of regular wavelet? Prospectively declare a sensitivity
experiment; do not retrofit C11.

## Reproduction

Python 3.12.3 / NumPy 2.2.6, OPENBLAS_NUM_THREADS=1.
Run python -m unittest test_leaders -v in this directory.
Execute python leader_pilot.py in a scratch copy, compare uncompressed
result.json SHA256 to SHA256SUMS.raw. The gzip archive preserves the
original JSON exactly. Verify gzip digest using SHA256SUMS.
All five focused tests passed, including independent brute-force
leader oracle. Full repeat byte identical; all ranks independently
recomputed. Source input hashes include each original and its
39 ordered permutations as little-endian float64 bytes.

References:
- Jaffard, Lashermes, Abry, Wavelet Leaders in Multifractal Analysis,
  https://perso.math.u-pem.fr/seuret.stephane/JaffardLashermesAbry05.pdf
- Lashermes et al., Comprehensive multifractal analysis of turbulent
  velocity using the wavelet leaders, Eur. Phys. J. B 61 (2008),
  https://perso.ens-lyon.fr/patrice.abry/ARTICLES_PDF/08LashermesRouxAbryJaffard.pdf
