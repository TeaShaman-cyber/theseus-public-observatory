#!/usr/bin/env python3
"""
C06 calibration replication: binomial cascade, Delta_h vs Delta_alpha.

Replicates the C06 experiment configuration (see observatory issue #13) with an
independent MFDFA implementation. Calibrated against the agent-reported medians:
Delta_h_wide = 0.771, Delta_alpha_wide = 1.172, significance 32/32, 32/32,
31/32, 23/32 across the four (metric, range) combinations.

Definitions
-----------
h(q)  = d log F_q(s) / d log s          (linear regression over the fixed scale grid)
Delta_h = h(q_min) - h(q_max)            (signed)

alpha(q) = h(q) + q * h'(q)
Delta_alpha = alpha(q_min) - alpha(q_max)

Two conventions for h'(q) at the grid edges:
  ConvA: central differences on the extended q-grid (-4.5 ... 4.5, step 0.5);
         alpha is evaluated at q = +/-4 and +/-0.5.
  ConvB: one-sided differences; the narrow range uses only q in {-0.5, 0, 0.5}.
  For ConvB the narrow range satisfies the exact identity
      Delta_alpha_narrow = 2 * Delta_h_narrow
  (property of the 3-point second-order edge formula, holds for any curvature).

Permutation test
----------------
Null: exchangeability of observations. Phipson & Smyth (2010) finite-sample
correction: p = (1 + #{perm >= orig}) / (m + 1). The test detects any temporal
structure affecting the width estimate; it does not identify the mechanism.
Operational decomposition by exchangeability: perm-median / orig-median is the
permutation-invariant (marginal) share of the observed width; it is nonzero for
every metric here (~51% narrow, ~67% wide Delta_h, ~80% wide Delta_alpha).
"""

import argparse
import time

import numpy as np

# ---- fixed C06 configuration ----
N = 8192
CASCADE_DEPTH = 13
CASCADE_P = 0.7
CASCADE_SEED_BASE = 20261129
SCALES = np.array([16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512], dtype=int)
DEGREE = 2
Q_STEP = 0.5
N_REALISATIONS = 32
N_PERM = 39
PERM_SEED_BASE = 99


def make_cascade(rep, n=N, depth=CASCADE_DEPTH, p=CASCADE_P):
    """Randomised binary cascade, generator as published in the C06 receipt."""
    rng = np.random.default_rng(
        np.random.SeedSequence([CASCADE_SEED_BASE, 3, rep])
    )
    mass = np.ones(1)
    for _ in range(depth):
        left = np.where(rng.integers(0, 2, len(mass)) == 0, p, 1 - p)
        mass = np.column_stack([mass * left, mass * (1 - left)]).ravel()
    return mass * n


def h_of_q(x, qs, scales=SCALES, order=DEGREE):
    N_ = len(x)
    y = np.cumsum(x - x.mean())
    logFq = {q: [] for q in qs}
    for s in scales:
        n_full = N_ // int(s)
        segs = np.concatenate(
            [y[: n_full * s].reshape(n_full, s), y[N_ - n_full * s :].reshape(n_full, s)]
        )
        t = np.linspace(-1, 1, s)
        X = np.vander(t, order + 1, increasing=True)
        A = X.T @ X
        beta = np.linalg.solve(A, (segs @ X).T).T
        pred = beta @ X.T
        F2 = ((segs - pred) ** 2).mean(axis=1)
        for q in qs:
            if q == 0:
                logFq[q].append(0.5 * np.log(F2).mean())
            else:
                logFq[q].append(np.log((F2 ** (q / 2)).mean()) / q)
    log_s = np.log(scales.astype(float))
    return {q: np.polyfit(log_s, np.array(logFq[q]), 1)[0] for q in qs}


def metrics(x):
    """Return the response vector: narrow/wide Delta_h and Delta_alpha under
    both edge conventions."""
    qs = np.arange(-4.5, 4.51, Q_STEP)
    h = h_of_q(x, qs)
    dq = Q_STEP

    hprimeA = {}
    for q in qs:
        if q == -4.5:
            hprimeA[q] = (h[q + dq] - h[q]) / dq
        elif q == 4.5:
            hprimeA[q] = (h[q] - h[q - dq]) / dq
        else:
            hprimeA[q] = (h[q + dq] - h[q - dq]) / (2 * dq)
    alphaA = {q: h[q] + q * hprimeA[q] for q in qs}

    def alphaB(q):
        hp = (h[q + dq] - h[q]) / dq if q < 0 else (h[q] - h[q - dq]) / dq
        return h[q] + q * hp

    out = {
        "dh_narrow": h[-0.5] - h[0.5],
        "dh_wide": h[-4.0] - h[4.0],
        "daA_narrow": alphaA[-0.5] - alphaA[0.5],
        "daA_wide": alphaA[-4.0] - alphaA[4.0],
        "daB_narrow": alphaB(-0.5) - alphaB(0.5),
        "daB_wide": alphaB(-4.0) - alphaB(4.0),
    }
    # self-test of the exact identity (ConvB, 3-point second-order edges)
    assert abs(out["daB_narrow"] - 2 * out["dh_narrow"]) < 1e-9, "identity broken"
    return out


def pval(orig, perms):
    return (1 + np.sum(np.asarray(perms) >= orig)) / (len(perms) + 1)


def main(n_real=N_REALISATIONS, n_perm=N_PERM):
    keys = ["dh_narrow", "dh_wide", "daA_narrow", "daA_wide", "daB_narrow", "daB_wide"]
    t0 = time.time()
    orig, perm_med, sig = [], {k: [] for k in keys}, {k: 0 for k in keys}
    for rep in range(n_real):
        x = make_cascade(rep)
        m = metrics(x)
        orig.append(m)
        for k in keys:
            prng = np.random.default_rng(
                np.random.SeedSequence([PERM_SEED_BASE, rep, 7])
            )
            pj = [metrics(prng.permutation(x))[k] for _ in range(n_perm)]
            if pval(m[k], pj) <= 0.05:
                sig[k] += 1
            perm_med[k].append(np.median(pj))
    print("Cascade C06 config, %d realisations x %d permutations" % (n_real, n_perm))
    print("reference medians: dh_wide=0.771  daA_wide=1.172  "
          "sig: 32/32 32/32 31/32 23/32 (narrow dh, narrow daA, wide dh, wide daA)")
    print("orig medians:  " + ", ".join(f"{k}={np.median([r[k] for r in orig]):.3f}" for k in keys))
    print("perm medians:  " + ", ".join(f"{k}={np.median(perm_med[k]):.3f}" for k in keys))
    print("marginal share (perm/orig): "
          + ", ".join(f"{k}={np.median(perm_med[k]) / np.median([r[k] for r in orig]):.2f}" for k in keys))
    print("significant (p<=0.05): " + ", ".join(f"{k}={sig[k]}/{n_real}" for k in keys))
    print(f"elapsed {time.time() - t0:.0f}s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="10 realisations x 15 permutations")
    args = ap.parse_args()
    if args.quick:
        main(n_real=10, n_perm=15)
    else:
        main()
