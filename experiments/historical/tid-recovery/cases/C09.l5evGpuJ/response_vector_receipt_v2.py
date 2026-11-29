#!/usr/bin/env python3
"""
Response-vector receipt v2 — fixes from the C08 review.

1. kernel='proj' (direct orthogonal projection, agent's PASS kernel) default:
       Q, R = np.linalg.qr(X)
       residual = segments - (segments @ Q) @ Q.T
       F2 = (residual ** 2).mean(axis=1)
   Measured cross-kernel agreement (agent C08, 1312 series): proj PASS at 1e-12
   (max 3.73e-14 in derived metrics); coefficient-recovery variants FAIL.

2. Contract defect fixed: '--edges onesided' is now honoured for '--deriv tau'
   as well. 'onesided' uses the 3-point second-order edge formula on the values
   being differentiated, so for deriv='h' the exact identity
       Delta_alpha_narrow = 2 * Delta_h_narrow
   holds for any curvature of h. 'central' extends the derivative stencil
   beyond the nominal range (grid reaches +/-4.5).

3. Full 64-hex SHA-256 of inputs.

4. Agent's C06 seed scheme (published in #13):
       series:      np.random.SeedSequence([20261130, 3, rep])
       permutation: np.random.SeedSequence([20261130, 100, 3, rep, k]), k=0..38
   This replaces the earlier C05-based seeding of v1; the v1 file's SHA-256
   remains valid for its own receipt.

5. Tolerance policy: 1e-12 applies to repeat runs of the synchronised kernel
   (intra-algorithm reproducibility). No inter-algorithm tolerance is assumed;
   if one is ever needed it must be an a-priori bound (condition-number based)
   or measured on the full population — never extrapolated from a subsample.
"""

import argparse
import hashlib
import json
import sys
import time

import numpy as np

CONFIG = {
    "N": 8192,
    "cascade_depth": 13,
    "cascade_p": 0.7,
    "cascade_seed_base": 20261130,          # C06 series seeding (agent, issue #13)
    "perm_seed_base": 20261130,             # C06 permutation seeding
    "perm_seed_label": "[20261130, 100, 3, rep, k]",
    "scales": [16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512],
    "degree": 2,
    "q_step": 0.5,
    "n_perm": 39,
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
        if kernel == "proj":
            Q, R = np.linalg.qr(X)
            resid = segs - (segs @ Q) @ Q.T
            F2 = (resid ** 2).mean(axis=1)
        else:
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
        if q < 0:      # 3-point second-order edge formula, points inside range
            return (-3 * h[q] + 4 * h[q + d] - h[q + 2 * d]) / (2 * d)
        return (3 * h[q] - 4 * h[q - d] + h[q - 2 * d]) / (2 * d)

    def slope_tau(q):
        tau = lambda u: u * h[u] - 1.0
        if edges == "central":
            return (tau(q + d) - tau(q - d)) / (2 * d)
        if q < 0:
            return (-3 * tau(q) + 4 * tau(q + d) - tau(q + 2 * d)) / (2 * d)
        return (3 * tau(q) - 4 * tau(q - d) + tau(q - 2 * d)) / (2 * d)

    alpha_fn = (lambda q: h[q] + q * slope(q)) if deriv == "h" else slope_tau

    out = {"dh_narrow": h[-0.5] - h[0.5], "dh_wide": h[-4.0] - h[4.0]}
    if range_mode == "edges":
        out["da_narrow"] = alpha_fn(-0.5) - alpha_fn(0.5)
        out["da_wide"] = alpha_fn(-4.0) - alpha_fn(4.0)
    else:
        a_n = [alpha_fn(q) for q in (-0.5, 0.0, 0.5)]
        out["da_narrow"] = max(a_n) - min(a_n)
        a_w = [alpha_fn(q) for q in qs if abs(q) <= 4.0]
        out["da_wide"] = max(a_w) - min(a_w)
    if deriv == "h" and edges == "onesided" and range_mode == "edges":
        assert abs(out["da_narrow"] - 2 * out["dh_narrow"]) < 1e-9, "identity broken"
    return out


def pval(orig, perms):
    return (1 + np.sum(np.asarray(perms) >= orig)) / (len(perms) + 1)


def xhash(x):
    return hashlib.sha256(np.ascontiguousarray(x, dtype=np.float64).tobytes()).hexdigest()


def run(kernel, deriv, edges, range_mode, n_real, n_perm):
    cfg = dict(CONFIG, n_perm=n_perm)
    conv_id = (f"kernel={kernel};deriv={deriv};edges={edges};range={range_mode}"
               f";series_seed=[{cfg['cascade_seed_base']},3,rep]"
               f";perm_seed={cfg['perm_seed_label']}")
    t0 = time.time()
    receipts = []
    for rep in range(n_real):
        x = make_cascade(rep, cfg)
        m = metrics(x, cfg, kernel, deriv, edges, range_mode)
        perm_vals = {k: [] for k in METRIC_KEYS}
        for k in range(n_perm):
            prng = np.random.default_rng(
                np.random.SeedSequence([cfg["perm_seed_base"], 100, 3, rep, k]))
            mp = metrics(prng.permutation(x), cfg, kernel, deriv, edges, range_mode)
            for key in METRIC_KEYS:
                perm_vals[key].append(mp[key])
        rec = {"rep": rep, "input_sha256": xhash(x)}
        for key in METRIC_KEYS:
            q05, q50, q95 = np.percentile(perm_vals[key], [5, 50, 95]).tolist()
            rec[key] = {"value": m[key], "perm_q05": q05, "perm_q50": q50,
                        "perm_q95": q95, "pvalue": pval(m[key], perm_vals[key]),
                        "perm_stability": q50 / m[key] if m[key] != 0 else None}
        receipts.append(rec)
    return {
        "receipt": "response_vector_prototype_v2",
        "convention_id": conv_id,
        "config": cfg,
        "realisations": receipts,
        "_t_elapsed": time.time() - t0,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--kernel", choices=["proj", "normal", "qr", "pinv"], default="proj")
    ap.add_argument("--deriv", choices=["h", "tau"], default="h")
    ap.add_argument("--edges", choices=["central", "onesided"], default="onesided")
    ap.add_argument("--range-mode", choices=["edges", "minmax"], default="minmax")
    ap.add_argument("--n-real", type=int, default=32)
    ap.add_argument("--n-perm", type=int, default=39)
    a = ap.parse_args()
    r = run(a.kernel, a.deriv, a.edges, a.range_mode, a.n_real, a.n_perm)
    sig = {k: sum(x[k]["pvalue"] <= 0.05 for x in r["realisations"]) for k in METRIC_KEYS}
    med = {k: np.median([x[k]["value"] for x in r["realisations"]]) for k in METRIC_KEYS}
    print(json.dumps({k: v for k, v in r.items() if k != "_t_elapsed"}))
    print(f"# v2 summary: {r['convention_id']}", file=sys.stderr)
    print(f"# medians: " + ", ".join(f"{k}={med[k]:.6f}" for k in METRIC_KEYS), file=sys.stderr)
    print(f"# significant p<=0.05: " + ", ".join(f"{k}={sig[k]}/{a.n_real}" for k in METRIC_KEYS),
          file=sys.stderr)
    print(f"# agent C06 reference: 32/32, 32/32, 32/32, 24/32 | elapsed {r['_t_elapsed']:.0f}s",
          file=sys.stderr)
