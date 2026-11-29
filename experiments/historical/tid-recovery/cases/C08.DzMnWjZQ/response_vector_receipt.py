#!/usr/bin/env python3
"""
Response-vector receipt prototype (C07 follow-up): binomial cascade MFDFA with
fully explicit conventions, machine-readable JSON output.

Conventions (all frozen by flags, recorded in the receipt):
  kernel       : 'normal' (normal equations, np.linalg.solve),
                 'qr' (Householder QR via np.linalg.qr),
                 'pinv' (SVD pseudo-inverse)
  deriv        : 'h'   -> alpha(q) = h(q) + q * h'(q)
                 'tau' -> alpha(q) = d/dq [q * h(q) - 1]
                 Analytically equivalent; numerically different at finite step
                 (measured ~4.5e-3 in alpha at q = +/-4).
  edges        : 'central'   -> central differences; the q-grid is extended to
                                  +/-4.5 so edge derivatives use points outside
                                  the nominal range.
                 'onesided'  -> edge derivatives use only points inside the
                                 nominal range. For the narrow range this yields
                                 the exact identity Delta_alpha = 2 * Delta_h
                                 (3-point second-order edge formula).
  range_mode   : 'edges'  -> Delta = alpha(q_min) - alpha(q_max)
                 'minmax'  -> Delta = max(alpha) - min(alpha) over the nominal
                              range (agent's C06 convention)
  perm scheme  : SeedSequence([PERM_SEED_BASE, rep, 7]) with default_rng.
                 NOTE: differs from the agent's C06 permutation seeding; must be
                 matched before a byte-identical C06 replication is claimed.

Receipt JSON per realisation contains: input hash (sha256 of float64 bytes),
metric values, surrogate distribution quantiles (5/50/95%) and p-values
(Phipson & Smyth correction: p = (1 + #{perm >= orig}) / (m + 1)).

The permutation-invariant share (perm_median / orig) is stored as a
DESCRIPTIVE coefficient of permutation stability, NOT as a proven share of
marginal contribution.
"""

import argparse
import hashlib
import json
import time

import numpy as np

CONFIG = {
    "N": 8192,
    "cascade_depth": 13,
    "cascade_p": 0.7,
    "cascade_seed_base": 20261129,
    "scales": [16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512],
    "degree": 2,
    "q_step": 0.5,
    "n_perm": 39,
    "perm_seed_base": 99,
}

METRIC_KEYS = ["dh_narrow", "dh_wide", "da_narrow", "da_wide"]


def make_cascade(rep, cfg=CONFIG):
    rng = np.random.default_rng(
        np.random.SeedSequence([cfg["cascade_seed_base"], 3, rep])
    )
    mass = np.ones(1)
    for _ in range(cfg["cascade_depth"]):
        left = np.where(rng.integers(0, 2, len(mass)) == 0,
                        cfg["cascade_p"], 1 - cfg["cascade_p"])
        mass = np.column_stack([mass * left, mass * (1 - left)]).ravel()
    return mass * cfg["N"]


def h_of_q(x, cfg, kernel):
    N_ = len(x)
    y = np.cumsum(x - x.mean())
    scales = np.array(cfg["scales"])
    qs = np.arange(-4.5, 4.5 + 1e-9, cfg["q_step"])
    logFq = {q: [] for q in qs}
    for s in scales:
        nf = N_ // int(s)
        segs = np.concatenate([y[:nf * s].reshape(nf, s),
                               y[N_ - nf * s:].reshape(nf, s)])
        t = np.linspace(-1, 1, s)
        X = np.vander(t, cfg["degree"] + 1, increasing=True)
        if kernel == "normal":
            beta = np.linalg.solve(X.T @ X, (segs @ X).T).T
        elif kernel == "qr":
            Q, R = np.linalg.qr(X)
            beta = np.linalg.solve(R, Q.T @ segs.T).T
        elif kernel == "pinv":
            beta = (np.linalg.pinv(X) @ segs.T).T
        else:
            raise ValueError(kernel)
        F2 = ((segs - beta @ X.T) ** 2).mean(axis=1)
        for q in qs:
            if q == 0:
                logFq[q].append(0.5 * np.log(F2).mean())
            else:
                logFq[q].append(np.log((F2 ** (q / 2)).mean() ** (1.0 / q)))
    log_s = np.log(scales.astype(float))
    return {q: np.polyfit(log_s, np.array(logFq[q]), 1)[0] for q in qs}


def metrics(x, cfg, kernel, deriv, edges, range_mode):
    qs = np.arange(-4.5, 4.5 + 1e-9, cfg["q_step"])
    h = h_of_q(x, cfg, kernel)
    d = cfg["q_step"]

    def slope(q):
        if edges == "central":
            return (h[q + d] - h[q - d]) / (2 * d)
        return (h[q + d] - h[q]) / d if q < 0 else (h[q] - h[q - d]) / d

    def alpha(q):
        if deriv == "h":
            return h[q] + q * slope(q)
        tau_lo = (q - d) * h[q - d] - 1.0
        tau_hi = (q + d) * h[q + d] - 1.0
        return (tau_hi - tau_lo) / (2 * d)

    out = {
        "dh_narrow": h[-0.5] - h[0.5],
        "dh_wide": h[-4.0] - h[4.0],
    }
    if range_mode == "edges":
        out["da_narrow"] = alpha(-0.5) - alpha(0.5)
        out["da_wide"] = alpha(-4.0) - alpha(4.0)
    else:
        grid4 = [q for q in qs if abs(q) <= 4.0]
        a_n = [alpha(q) for q in [-0.5, 0.0, 0.5]]
        out["da_narrow"] = max(a_n) - min(a_n)
        a_w = [alpha(q) for q in grid4]
        out["da_wide"] = max(a_w) - min(a_w)
    return out


def pval(orig, perms):
    return (1 + np.sum(np.asarray(perms) >= orig)) / (len(perms) + 1)


def xhash(x):
    return hashlib.sha256(np.ascontiguousarray(x, dtype=np.float64).tobytes()).hexdigest()[:16]


def main(kernel, deriv, edges, range_mode, n_real, n_perm):
    cfg = dict(CONFIG, n_perm=n_perm)
    conv_id = f"kernel={kernel};deriv={deriv};edges={edges};range={range_mode}"
    t0 = time.time()
    receipts = []
    for rep in range(n_real):
        x = make_cascade(rep, cfg)
        m = metrics(x, cfg, kernel, deriv, edges, range_mode)
        perm_vals = {k: [] for k in METRIC_KEYS}
        prng = np.random.default_rng(np.random.SeedSequence([cfg["perm_seed_base"], rep, 7]))
        for _ in range(n_perm):
            mp = metrics(prng.permutation(x), cfg, kernel, deriv, edges, range_mode)
            for k in METRIC_KEYS:
                perm_vals[k].append(mp[k])
        rec = {"rep": rep, "input_sha256_16": xhash(x)}
        for k in METRIC_KEYS:
            pv = np.percentile(perm_vals[k], [5, 50, 95]).tolist()
            rec[k] = {"value": m[k], "perm_q05": pv[0], "perm_q50": pv[1],
                      "perm_q95": pv[2], "pvalue": pval(m[k], perm_vals[k]),
                      "perm_stability": pv[1] / m[k] if m[k] != 0 else None}
        receipts.append(rec)
    receipt = {
        "receipt": "response_vector_prototype_v1",
        "conventions": {"kernel": kernel, "deriv": deriv, "edges": edges,
                        "range": range_mode, "perm_scheme": f"SeedSequence([{cfg['perm_seed_base']}, rep, 7])"},
        "config": {k: v for k, v in cfg.items()},
        "realisations": receipts,
    }
    sig = {k: sum(r[k]["pvalue"] <= 0.05 for r in receipts) for k in METRIC_KEYS}
    print(json.dumps(receipt))
    print(f"# summary: {conv_id} | significant p<=0.05: "
          + ", ".join(f"{k}={sig[k]}/{n_real}" for k in METRIC_KEYS)
          + f" | median dh_wide={np.median([r['dh_wide']['value'] for r in receipts]):.6f}"
          f" | median da_wide={np.median([r['da_wide']['value'] for r in receipts]):.6f}"
          f" | elapsed {time.time() - t0:.0f}s", file=__import__('sys').stderr)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--kernel", choices=["normal", "qr", "pinv"], default="normal")
    ap.add_argument("--deriv", choices=["h", "tau"], default="h")
    ap.add_argument("--edges", choices=["central", "onesided"], default="central")
    ap.add_argument("--range-mode", choices=["edges", "minmax"], default="minmax")
    ap.add_argument("--n-real", type=int, default=32)
    ap.add_argument("--n-perm", type=int, default=39)
    a = ap.parse_args()
    main(a.kernel, a.deriv, a.edges, a.range_mode, a.n_real, a.n_perm)
