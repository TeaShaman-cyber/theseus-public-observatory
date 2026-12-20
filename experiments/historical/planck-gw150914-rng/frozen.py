"""Paired, frozen-target forecast experiment for Observatory #135."""

import csv
from pathlib import Path

import numpy as np
import torch

import crossband as c
import pilot
from losses import BCS

METHODS = ("BCS", "MSE", "ridge")
N_NULL = 199
N_CONTROL = 32


def forecast(x, target, regularize):
    """Both predictors see the same training inputs and frozen target only."""
    torch.manual_seed(135)
    model = pilot.net()
    opt = torch.optim.Adam(model.parameters(), lr=0.02)
    criterion = BCS(num_slices=8, lmbd=10.0)
    for _ in range(48):
        opt.zero_grad()
        out = criterion(model(x), target)
        loss = out["loss" if regularize else "invariance_loss"]
        loss.backward()
        opt.step()
    return model.eval()


def fold(x, y, held):
    _, diag, _, _, _, z = pilot.fold(x, y, held)
    train = 1 - held
    a = torch.tensor(x, dtype=torch.float32)
    b = torch.tensor(z[train], dtype=torch.float32)
    preds = []
    for reg in (True, False):
        model = forecast(a[train], b, reg)
        with torch.no_grad():
            preds.append(model(a[held]).numpy().astype(float))
    f = np.concatenate([x, x**2], axis=2)
    preds.append(pilot.ridge(f[train], z[train], f[held]))
    center = z[train].mean(0)
    return z[held] - center, np.stack(preds) - center, diag


def components(target, preds):
    # All quantities are sums, so folds can be added before division.
    base = np.sum(target**2)
    if base <= 0:
        raise ValueError("constant baseline with zero error")
    sse = np.sum((target - preds) ** 2, axis=(1, 2))
    var = np.sum((preds - preds.mean(1, keepdims=True)) ** 2, axis=(1, 2))
    energy = np.sum(preds**2, axis=(1, 2))
    cross = 2 * np.sum(preds * target, axis=(1, 2))
    out = np.stack([np.full(len(preds), base), sse, var, energy, cross], axis=1)
    if not np.isfinite(out).all():
        raise ValueError("nonfinite fold")
    return out


def measure(low, high, easy=False):
    x = pilot.patches(low, 4)
    y = x if easy else pilot.patches(high, 1)
    values = []
    for i in range(2):
        t, p, d = fold(x, y, i)
        values.append(np.column_stack([components(t, p), np.tile(d, (3, 1))]))
    return np.stack(values)


def ratios(data):
    # Sky x held pole x method x quantity. Pool before dividing.
    pooled = data[:, :, :, :5].sum(axis=1, keepdims=True)
    total = np.concatenate([pooled, data[:, :, :, :5]], axis=1)
    return total[:, :, :, 1:] / total[:, :, :, 0:1]


def report(label, data):
    r = ratios(data)
    spread = data[:, :, :1, 5:]
    flags = np.any(spread < [0.05, 1.2], axis=(1, 2, 3))
    paired = r[:, :, 0, :2] - r[:, :, 1, :2]
    print(
        label,
        len(data),
        "flagged",
        flags.sum(),
        "min spread/rank",
        spread.min(axis=(0, 1, 2)).round(5),
    )
    print("both improved pooled/N/S", np.all(paired > 0, axis=2).sum(0))
    print(
        "median paired error and variance differences",
        np.median(paired[:, 0], axis=0).round(6),
    )
    for k, name in enumerate(METHODS):
        print(
            name,
            "median pooled",
            np.median(r[:, 0, k], axis=0).round(6),
            "error N/S",
            np.median(r[:, 1:, k, 0], axis=0).round(6),
            "beat mean pooled/both",
            np.sum(r[:, 0, k, 0] < 1),
            np.sum(np.all(r[:, 1:, k, 0] < 1, axis=1)),
        )
    return r


def run():
    cov = c.covariance(c.spectra()[0])
    low, high = c.bands(c.replay()["sky"][0, ..., 2:121] * 1e6 / c.N, cov)
    observed = measure(low, high)[None]
    obs = report("Planck", observed)
    null = np.stack([measure(l, h) for l, h in pilot.draw(cov, 13501, N_NULL)])
    ref = report("Gaussian", null)
    hits = np.sum(ref[:, 0, 1, 0] <= obs[0, 0, 1, 0])
    print("MSE hits and tail", hits, (hits + 1) / (N_NULL + 1))
    groups = {"Planck": observed, "Gaussian": null}
    for easy, label in ((False, "quadratic"), (True, "shared")):
        vals = [
            measure(l, h + 1.5 * c.project(l * l, 21, 120), easy)
            for l, h in pilot.draw(cov, 13502, N_CONTROL)
        ]
        groups[label] = np.stack(vals)
        report(label, groups[label])
    return groups


def save(groups, path):
    with path.open("w", newline="", encoding="ascii") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(
            ["group", "sky", "held", "method", "baseline", "error", "variation", "energy", "twice_inner", "spread", "rank"]
        )
        for label, group in groups.items():
            for n, sky in enumerate(group):
                for pole, rows in zip("NS", sky, strict=True):
                    for name, row in zip(METHODS, rows, strict=True):
                        writer.writerow(
                            [label, n, pole, name, *[f"{v:.12g}" for v in row]]
                        )


if __name__ == "__main__":
    save(run(), Path("frozen.csv"))
