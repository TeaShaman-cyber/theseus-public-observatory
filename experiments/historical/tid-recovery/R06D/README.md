# R06-D — test Alice's proposed q-decomposition

Prospective follow-up criteria in issue #93 comment 7259379203.
Same R06C inputs, both template signs; no new event or holdout.
448 evaluations (32 backgrounds x 7 SNR x 2 polarities, rho0 shared).
Every original input hash and PSD matched; maximum old metric discrepancy
7.05e-15. Original R06C results unchanged. For each row record all 21
h(q) values, q=-5:.5:5, for db2/db3 and MFDFA; MFDFA on original wide
scale grid, its <=512 subset, and the same dyadic grid as WL. Exact
log-leader variance slopes c2 also recorded. Do not confuse median of
paired changes with a difference of medians. All summaries descriptive.

| Quantity (median or median paired change as labeled) | H1 sign | opposite sign |
|---|---:|---:|
| db2 median D rho0 | .019666 | .019666 |
| db2 median D rho32 | -.010919 | -.008549 |
| db2 paired change h(-.5), rho32 | .087200 | .090741 |
| db2 paired change h(+.5), rho32 | .120242 | .122060 |
| db2 median c2 rho0 | -.039350 | -.039350 |
| db2 median c2 rho32 | .023870 | .019002 |
| db2 median signed Dwide rho0 | .184982 | .184982 |
| db2 median signed Dwide rho32 | .241655 | .246163 |
| broad MFDFA median signed Dwide rho0 | .471717 | .471717 |
| broad MFDFA median signed Dwide rho32 | .586273 | .598846 |
| broad MFDFA paired width change rho32 | .193539 | .213268 |
| same scales, q[-1,1] paired width change | -.032339 | -.027760 |
| same full q, original scales<=512 paired width change | .109909 | .143442 |
| same full q, dyadic scales paired width change | .277149 | .310152 |

P1: plus branch nondecreasing only for H1 sign; minus branch NOT flat
for either sign (about 73–74% of plus endpoint change, criterion <=25%).
P2: NOT_SUPPORTED: signed broad MFDFA contrast grows, and differs in
sign from narrow db2 at rho32; even within db2, wide signed contrast
grows while narrow D decreases. Sign/absolute value alone cannot
explain the result.
P3: central sign flips in db2, confirmed directly by c2 slope; does
not flip in broad MFDFA. Full median curves retained; shared center
and two plateaus not established. Wide MFDFA at q=-5,0,+5:
baseline .990713/.656108/.511868; rho32 H1
.995395/.701295/.410807; opposite 1.004775/.704423/.412541.
P4: q restriction suppresses positive width change (indeed reverses
it, magnitude <=25% full width change); deleting scales >512 does
not suppress it by that criterion. This supports a q-range effect,
not exclusive attribution. Changes in scale grid also matter.
No formal inference, no validated mechanism or physical detection claim.
P5 morphology and factorial C15 follow-up remain unexecuted.

Wolfram mcporter independent algebra: truncated cumulant expansion
h(-a)-h(a)=-a*c2-a^3*c4/12-a^5*c6/360; at a=.5:
-c2/2-c4/96-c6/11520. Gaussian signed alpha endpoint difference
10*c2, width 10*Abs[c2] under linear h across whole q range.
No theorem that finite D determines c2 sign; c2 is measured above.
Pointwise Holder invariance under adding a smoother function requires
strictly higher local regularity and suitable definitions, not a
statement about finite sampled estimators.

Reproduce with Python3.12.3 and requirements.lock:
python -m unittest test_decompose -v
OPENBLAS_NUM_THREADS=1 python decompose.py /path/to/verified/long.hdf5 /path/to/verified/template.txt
python summarize.py
Compare SHA256SUMS.raw and stored result.json.gz. Inputs manifest
binds control.py, parent manifest and original result files; control
and R05L verify transitive source identities. External data/template
not duplicated. Three focused tests, deterministic byte replay.
Wolfram raw result retained, optional external witness.

Parent provenance refresh after #89 review: exact input manifest
updated to bind corrected parent. The original numerical rows and
all summaries are unchanged; only input_hashes metadata in the raw
result changes. Original raw result remains available at commit
459e8e922a239a8b2441995b148a886a6b87eecf (raw SHA256
9e235e2e29598e7659af02973de2c4acf3bee67396679390f194f8d80f040698).
