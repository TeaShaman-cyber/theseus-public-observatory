# C14 — independent synthetic specificity (#84)

Preregistered in #84. Fresh base 20261202, N8192, 32 per class, B39,
dyadic scales 16..512. Primary integrated db2 native, secondary db3 and
MFDFA p2; signed narrow contrast h(-.5)-h(.5). The exact C06 generators
are reused. Seed tuples [base,j,rep], shuffle [base,100,j,rep,k], known
ARFIMA-model draws [base,200,j,rep,k]. Input SHA256 binds original and
ordered null arrays, little-endian float64.

| Control | db2 median | shuffle rejects | known-model rejects |
|---|---:|---:|---:|
| white | .0011365 | 2/32 | not tested |
| Student t3 | .0115215 | 0/32 | not tested |
| ARFIMA d=.3 | .0021677 | 7/32 | 0/32 |
| cascade | .1257924 | 32/32 | not tested |

Secondary db3 shuffle: 2,2,9,32; ARFIMA model 0/32.
MFDFA shuffle: 1,2,3,32; ARFIMA model 1/32.
All predeclared primary screening criteria PASS. The ARFIMA shuffle
result illustrates why rejection of exchangeability is not evidence
of multifractality. Known-generator null is not a fitted-model test.
No real-world specificity or generic power claim. Secondary counts
are descriptive, no multiplicity adjustment. The db2 estimator is
admitted only to exploratory event/off-event comparison, not as an
inference-ready physical classifier.

Math preflight: live graph-search across 39 corpora, exchangeable and
Student t distribution UNKNOWN, iid yields truncated PFR graph not a
direct theorem. Wolfram exact t3 absolute moment
3^(q/2)*(1-q)*sec(pi*q/2) for -1<q<3 (removable singularity at q=1);
Binomial(32,.05) tail >=6 = .0045997456149716434. Valid permutation
rank under exchangeability; ties handled conservatively by >=.
For ARFIMA the independent model-draw ranks are exchangeable under
the exact known generator, unlike shuffle. No new Lean probability
theorem claimed; reuse C13 checked algebra, not proof of null adequacy.

Reproduce in scratch directory: Python3.12.3, requirements.lock,
OPENBLAS_NUM_THREADS=1, python -m unittest test_c14 -v; python c14.py.
Four tests, byte-identical replay, 480 rank checks. Raw JSON retained
as deterministic gzip; SHA256SUMS.raw identifies uncompressed bytes.
