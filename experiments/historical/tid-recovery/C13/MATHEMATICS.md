# Mathematical cross-check after C13

Repo Search live startup: accepted 38 split corpora; catalog SHA256
8daffbef9b1bc96ed3682374f759558bc5ff5d615da08f7a8dd8f906a65c7741.
All four live lexical queries checked 38/38, unavailable=0.
"vanishing moments wavelet" and "cumulant" returned no hits (UNKNOWN).
"finite difference polynomial" and "abs_sub max min" returned tangential
lexical evidence, not directly applicable theorems. No corpus proof
claimed. Do not treat search coverage as mathematical coverage.

Wolfram Language MCP exact evaluation (Symbolic.wl):
- three-node alpha = ((3u-v)/2,(u+v)/2,(-u+3v)/2);
  Max-Min=2 Abs[u-v] returned True for real u,v and a>0.
- affine FIR responses D1=-3m/4, D2=0.
- h(-a)-h(a)=-a*c2-a^3*c4/12+O(a^4) for the displayed
  truncated zeta series; general Taylor use requires sufficient
  smoothness and remainder control.
- exact binomial-mass narrow contrast at p=.7 is
  2 Log[1/2+5/(2 Sqrt[21])]/Log[2],
  0.12850955571865824785951032877609907688 (25-digit precision).
  The local quadratic contrast is Log[7/3]^2/Log[256],
  0.1294663103939881788255733675380644553.

At every complete dyadic level the multiset of masses of the
randomized binary cascade is the binomial multiplicative multiset.
Thus the population-over-cells moment scaling is
zeta(q)=-log2((p^q+(1-p)^q)/2). Raw normalized Haar details are
.4*parent_mass/s, so scale normalization shifts h by a constant
and cancels from the signed contrast. This analytic benchmark applies
to own-cell raw coefficients, NOT to neighborhood suprema, finite
leader estimators, integrated-profile coefficients, or MFDFA in general.
Related estimates near .13 do not establish a universal true width.
analytic_check.py compares the exact reference to the raw own-cell
coefficients of all 64 original cascades; no new empirical tuning.

Lean 4.28.0 (existing cached runner) checked Invariants.lean:
five theorems about doubled alpha, affine FIR responses, affine
invariance and scaled binomial Haar weights, in exact integer
coordinates. Axiom audit in lean-receipt.txt: only propext, Quot.sound,
no sorryAx. Not a real-valued wavelet convergence or probability proof.
Wolfram supplies the real-valued algebra; Python supplies finite-data
checks; the three scopes remain distinct.

No new infrastructure or new data source. Follow-up to #82.
