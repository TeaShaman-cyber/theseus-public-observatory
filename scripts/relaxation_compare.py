"""Registered exploratory OMNI model comparison; offline, no source writes."""

import platform

import numpy as np
import scipy
from scipy.optimize import nnls
from scipy.signal import lfilter
from scipy.special import betainc

from scripts import research_plan as rp
from scripts.relaxation_screen import partition, screen

TIMES = (1, 2, 4, 6, 7.7, 10, 15, 20, 30, 48, 72, 96)
SHAPES = (0.02, 0.05, 0.1, 0.15, 0.2, 0.24, 0.249)


def rc(u, hours):
    r = np.exp(-1 / hours)
    return lfilter([1 - r], [1, -r], u)


def beta_weights(n, a, slow):
    survival = betainc(a, 0.5 - 2 * a, np.exp(-np.arange(n + 1) / (a * slow)))
    w = survival[:-1] - survival[1:]
    if (
        not np.all(np.isfinite(w))
        or np.any(w < 0)
        or not np.isclose(w.sum() + survival[-1], 1, atol=1e-12, rtol=0)
    ):
        raise ValueError("invalid beta masses")
    return w


def variable(u):
    out = []
    x = 0.0
    for v in u:
        tau = 2.4 * np.exp(9.74 / (4.69 + v + 0.5))
        d = np.exp(-1 / tau)
        x = d * x + tau * (-np.expm1(-1 / tau)) * v
        out.append(x)
    return np.array(out)


def candidates():
    yield ("static",)
    yield ("variable",)
    yield from (("one", t) for t in TIMES)
    yield from (("two", t, q) for i, t in enumerate(TIMES) for q in TIMES[i + 1 :])
    yield from (("beta", a, t) for a in SHAPES for t in TIMES)


def episodes(result, ids, warmup):
    rows = []
    labels = {}
    for entry in result["inputs"]:
        if entry["id"] in ids:
            for row in entry["receipt"]["rows"]:
                rows.append(row)
                labels[row["interval_start"]] = entry["id"]
    segments, _, _ = partition(rows, warmup, (None, 0))
    data = []
    for seg in segments:
        if len(seg) <= warmup:
            continue
        with np.errstate(over="raise", invalid="raise"):
            values = np.array(
                [(r["bz"], r["speed"], r["dst"]) for r in seg], dtype=float
            )
            u = np.maximum(0, -values[:, 0] * values[:, 1] / 1000 - 0.5)
        if not np.all(np.isfinite(u)):
            raise ValueError("nonfinite driver")
        data.append(
            (u, -values[:, 2], [labels[r["interval_start"]] for r in seg[warmup:]])
        )
    return data


def design(data, config, lag, warmup):
    features, targets, labels = [], [], []
    kind = config[0]
    for u, y, ids in data:
        if lag:
            u = np.r_[0.0, u[:-1]]
        if kind == "static":
            x = [u]
        elif kind == "variable":
            x = [variable(u)]
        elif kind == "beta":
            x = [np.convolve(u, beta_weights(len(u), *config[1:]))[: len(u)]]
        else:
            x = [rc(u, t) for t in config[1:]]
        features.append(np.stack(x, axis=1)[warmup:])
        targets.append(y[warmup:])
        labels.extend(ids)
    return np.concatenate(features), np.concatenate(targets), np.array(labels)


def fit(x, y):
    mu, mean = x.mean(axis=0), y.mean()
    w = nnls(x - mu, y - mean)[0]
    intercept = mean - mu @ w
    return {
        "gains": w.tolist(),
        "intercept": float(intercept),
        "train_rmse": float(np.sqrt(np.mean((x @ w + intercept - y) ** 2))),
    }


def metrics(e):
    if len(e) == 0:
        return {"n": 0, "rmse": None, "mae": None}
    return {
        "n": len(e),
        "rmse": float(np.sqrt(np.mean(e**2))),
        "mae": float(np.mean(abs(e))),
    }


def compare_lag(train, holdout, holdout_ids, lag, warmup):
    best = {}
    for config in candidates():
        x, y, _ = design(train, config, lag, warmup)
        f = fit(x, y)
        kind = config[0]
        if kind not in best or f["train_rmse"] < best[kind][1]["train_rmse"]:
            best[kind] = (config, f)
    out = {}
    for kind, (config, f) in best.items():
        x, y, labels = design(holdout, config, lag, warmup)
        e = x @ np.array(f["gains"]) + f["intercept"] - y
        out[kind] = {
            "config": list(config),
            "fit": f,
            "holdout": metrics(e),
            "windows": {i: metrics(e[labels == i]) for i in holdout_ids},
        }
    return out


def compare(result, train_ids, holdout_ids, warmup_hours):
    audit = screen(result, train_ids, holdout_ids, warmup_hours)
    out = {
        "schema_version": 1,
        "method": "omni-relaxation-compare-v1",
        "status": audit["status"],
        "inference": "NONE",
        "audit": audit,
        "runtime": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
        },
    }
    if audit["status"] == "INSUFFICIENT_INPUTS":
        return out
    train = episodes(result, train_ids, warmup_hours)
    holdout = episodes(result, holdout_ids, warmup_hours)
    for data, ids in ((train, train_ids), (holdout, holdout_ids)):
        counts = {i: sum(labels.count(i) for _, _, labels in data) for i in ids}
        if counts != {
            w["id"]: w["scored_rows"] for w in audit["windows"] if w["id"] in ids
        }:
            raise ValueError("scoring differs from input audit")
    with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
        out["models"] = {
            str(lag): compare_lag(train, holdout, holdout_ids, lag, warmup_hours)
            for lag in (0, 1)
        }
    out["status"] = "EXPLORATORY_RESULTS_REQUIRE_REVIEW"
    out["method_config_sha256"] = rp.digest(
        {
            "candidates": list(candidates()),
            "lags": [0, 1],
            "warmup_hours": warmup_hours,
            "driver": "max(0,-V*Bz/1000-0.5)",
            "initial_state": "zero",
        }
    )
    rp.digest(out)  # Reject nonfinite output before returning a result.
    return out
