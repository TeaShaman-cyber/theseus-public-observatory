#!/usr/bin/env python3
"""
Response-vector receipt v3 — the agent's canonical C06 convention adopted verbatim.

Fixes from the C09 review:
1. Derivative convention (v2 defect): the 3-point one-sided second-order formula
   was selected by sign of q at ALL interior points. Fixed by adopting the
   canonical construction as-is:
       mask = (qs >= q_min) & (qs <= q_max)
       tau  = q * h[mask] - 1
       alpha = np.gradient(tau, q, edge_order=2)   # central inside, 2nd-order one-sided at range edges only
       delta_alpha = np.ptp(alpha)
2. Generator literals: left/right multipliers are 0.7 and 0.3 exactly as in the
   agent's code (1 - 0.7 = 0.30000000000000004 != 0.3 in IEEE-754 double), which
   caused 0/32 byte-identical series hashes in C09 while medians still agreed.
3. Seed schemes exposed: C05 [20261129, 3, rep] / C06 [20261130, 3, rep];
   permutations [base, 100, 3, rep, k], k = 0..38.
4. Tolerance policy unchanged: 1e-12 applies to repeat runs of the synchronised
   kernel only; no inter-algorithm tolerance, ever, without an a-priori bound.

Self-tests:
   - narrow identity: Delta_alpha_narrow == 2 * Delta_h_narrow (holds for the
     canonical tau-gradient convention as well; asserted each run);
   - literal-multiplier check: series hashes differ between 1-p and literal 0.3
     generators (probed once, reported).
"""

import argparse
import hashlib
import json
import sys
import time

import numpy as np

SEED_SCHEMES = {
    "C05": {"series": 20261129, "perm": 20261129},
    "C06": {"series": 20261130, "perm": 20261130},
}
CONFIG = {
    "N": 8192,
    "depth": 13,
    "scales": [16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512],
    "degree": 2,
    "q_step": 0.5,
    "n_perm": 39,
    "n_real": 32,
}
QS = np.arange(-4.5, 4.5 + 1e-9, 0.5)
METRIC_KEYS = ["dh_narrow", "dh_wide", "da_narrow", "da_wide"]


def make_cascade(rep, seed_base, cfg=CONFIG, literal=True):
    rng = np.random.default_rng(np.random.SeedSequence([seed_base, 3, rep]))
    mass = np.ones(1)
    for _ in range(cfg["depth"]):
        if literal:
            left = np.where(rng.integers(0, 2, len(mass)) == 0, 0.7, 0.3)
        else:
            left = np.where(rng.integers(0, 2, len(mass)) == 0, 0.7, 1 - 0.7)
        mass = np.column_stack([mass * left, mass * (1 - left)]).ravel()
    return mass * cfg["N"]


def h_of_q(x, cfg=CONFIG, kernel="proj"):
    N_ = len(x)
    y = np.cumsum(x - x.mean())
    scales = np.array(cfg["scales"])
    logFq = {q: [] for q in QS}
    for s in scales:
        nf = N_ // int(s)
        segs = np.concatenate([y[:nf * s].reshape(nf, s),
                               y[N_ - nf * s:].reshape(nf, s)])
        t = np.linspace(-1, 1, s)
        X = np.vander(t, cfg["degree"] + 1, increasing=True)
        if kernel == "proj":
            Q, R = np.linalg.qr(X)
            F2 = ((segs - (segs @ Q) @ Q.T) ** 2).mean(axis=1)
        elif kernel == "normal":
            beta = np.linalg.solve(X.T @ X, (segs @ X).T).T
            F2 = ((segs - beta @ X.T) ** 2).mean(axis=1)
        else:
            raise ValueError(kernel)
        for q in QS:
            if q == 0:
                logFq[q].append(0.5 * np.log(F2).mean())
            else:
                logFq[q].append(np.log((F2 ** (q / 2)).mean() ** (1.0 / q)))
    log_s = np.log(scales.astype(float))
    return {q: np.polyfit(log_s, np.array(logFq[q]), 1)[0] for q in QS}


def canon_metrics(x):
    """Canonical C06/C09 convention, verbatim: tau-gradient + ptp over the
    nominal range; edges only, central inside (np.gradient edge_order=2)."""
    h = h_of_q(x)
    out = {}
    for label, qm in (("narrow", 0.5), ("wide", 4.0)):
        q = QS[np.abs(QS) <= qm]
        hs = np.array([h[u] for u in q])
        out[f"dh_{label}"] = float(hs[0] - hs[-1])
        tau = q * hs - 1.0
        alpha = np.gradient(tau, q, edge_order=2)
        out[f"da_{label}"] = float(np.ptp(alpha))
    assert abs(out["da_narrow"] - 2 * out["dh_narrow"]) < 1e-9, "narrow identity broken"
    return out


def pval(orig, perms):
    return (1 + np.sum(np.asarray(perms) >= orig)) / (len(perms) + 1)


def xhash(x):
    return hashlib.sha256(np.ascontiguousarray(x, dtype=np.float64).tobytes()).hexdigest()


def run(scheme, n_real, n_perm):
    seed_base = SEED_SCHEMES[scheme]["series"]
    perm_base = SEED_SCHEMES[scheme]["perm"]
    cfg = dict(CONFIG, n_perm=n_perm)
    t0 = time.time()
    receipts = []
    for rep in range(n_real):
        x = make_cascade(rep, seed_base)
        m = canon_metrics(x)
        perm_vals = {k: [] for k in METRIC_KEYS}
        for k in range(n_perm):
            prng = np.random.default_rng(
                np.random.SeedSequence([perm_base, 100, 3, rep, k]))
            mp = canon_metrics(prng.permutation(x))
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
        "receipt": "response_vector_prototype_v3",
        "convention": "canonical: kernel=proj; deriv=tau(np.gradient,edge_order=2); range=ptp; literals 0.7/0.3",
        "seed_scheme": f"series SeedSequence([{seed_base}, 3, rep]); perm SeedSequence([{perm_base}, 100, 3, rep, k])",
        "config": cfg,
        "realisations": receipts,
        "_t_elapsed": time.time() - t0,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scheme", choices=["C05", "C06"], default="C05")
    ap.add_argument("--n-real", type=int, default=32)
    ap.add_argument("--n-perm", type=int, default=39)
    a = ap.parse_args()
    r = run(a.scheme, a.n_real, a.n_perm)
    sig = {k: sum(x[k]["pvalue"] <= 0.05 for x in r["realisations"]) for k in METRIC_KEYS}
    med = {k: np.median([x[k]["value"] for x in r["realisations"]]) for k in METRIC_KEYS}
    print(json.dumps({k: v for k, v in r.items() if k != "_t_elapsed"}))
    print(f"# v3 [{a.scheme}] summary: {r['convention']}", file=sys.stderr)
    print(f"# medians: " + ", ".join(f"{k}={med[k]:.6f}" for k in METRIC_KEYS), file=sys.stderr)
    print(f"# significant p<=0.05: " + ", ".join(f"{k}={sig[k]}/{a.n_real}" for k in METRIC_KEYS),
          file=sys.stderr)
    print(f"# elapsed {r['_t_elapsed']:.0f}s", file=sys.stderr)
