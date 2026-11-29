# C13 — separating filter moments from nominal support (#82)

Predeclared in #82. Two ensembles of 32 cascade originals and 39 paired
permutations each: historical C06 base 20261130, new seed base 20261201.
Same generator and seed tuple scheme as C06; both declared before execution.
N8192, centered cumulative profile, dyadic scales 16..512, signed narrow
moment contrast h(-.5)-h(.5), upper-tail permutation p=(1+count>=)/40.
New seeds test replication within the same synthetic model, not other processes.

Naming: PyWavelets db1/db2/db3/db4 have 1/2/3/4 vanishing moments and
2/4/6/8 taps respectively. D4/D6/D8 (length naming) = db2/db3/db4.
The three-tap diagnostic called d2 here is NOT Daubechies D2 or an
orthogonal wavelet: apply [1,-2,1]/4 to three successive half-scale
dyadic means, starting at 2k. Compare d1=[1,1,-2]/4 with identical
coefficient multiset, length, coarse averaging, anchors and leader
aggregation. No padding; discard invalid cells and descendants.
Both have zero sum; only d2 annihilates linear trends. They differ
in phase/frequency response too, so not a universal single-factor proof.
Native masks and common finite nominal cell masks both recorded.
At s512 the shared mask has only 8 cells, no continuum regularity claim.

| Native filter | C06 median original/perm | C06 rejects | new median original/perm | new rejects |
|---|---:|---:|---:|---:|
| Haar | .026926/.042895 | 0/32 | .022738/.042923 | 0/32 |
| d1 | .020622/.033174 | 4/32 | .026162/.032592 | 2/32 |
| d2 | .134728/.044424 | 32/32 | .121684/.043904 | 32/32 |
| db2 | .130590/.041612 | 32/32 | .140215/.041943 | 31/32 |
| db3 | .132799/.040338 | 32/32 | .133834/.040167 | 32/32 |
| db4 | .141843/.040097 | 32/32 | .128873/.039888 | 32/32 |

P-C13a PASS on both native ensembles. P-C13b PASS: db3 rejects 32/32
on both, median difference vs db2 .00221/.00638 (<.02); also vs actual
C12 db4 .00904/.00496. Shared-mask d1 vs d2 rejects 5/32 vs 32/32,
8/32 vs 31/32; shared-mask comparisons do not equalize effective
receptive fields between different DWT banks.

Adding x.mean()*arange(N) to the centered profile changes Haar median
absolute moment contrast by .10242/.10086, d1 by .10244/.09710.
Across all original rows and masks, max absolute moment change for
d2/db2/db3/db4 below 1.7e-13. This directly verifies linear trend
invariance but does not prove global centering alone caused C11.
Raw Haar hierarchy: abs(left_mean-right_mean)/2=.2*(left_mean+right_mean)
=.4*parent_sum/s, all levels across 64 originals max error 5.33e-15.
Alice's unnormalized finest-pair difference is .4*parent_sum.
Local log-cumulant approximation at q=+/- .5 is -.5*c2, not -c2.

Agreement of related estimators on shared arrays is not proof of a
true universal contrast. No real observations, no multiplicity
correction, no estimator admission. Next test other control classes
and prospective independent signal types before applying to real data.

## Reproduce
Python3.12.3, requirements.lock, OPENBLAS_NUM_THREADS=1.
In a scratch copy run python -m unittest test_c13 -v; python c13.py.
Five tests passed. A linear-trend fixture originally had insufficient
valid cells for db4; enlarged N128 to N1024 before main experiment.
Independent brute-force diagnostic oracle, polynomial annihilation,
support mask equality, raw Haar identity and trend invariance.
Byte-identical repeat and C12 shared input hash/contrast readback;
all 768 nominal permutation ranks checked. gzip archive is exact JSON.
Reference: https://pywavelets.readthedocs.io/en/stable/regression/wavelet.html
