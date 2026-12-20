import numpy as np
import torch
from torch import nn

import crossband as c
from losses import BCS

torch.set_num_threads(1)
torch.use_deterministic_algorithms(True)


def patches(a, step):
    idx = (np.arange(0, 512, 8)[:, None] + step * np.arange(-4, 5)) % 512
    return a[:, idx].reshape(2, 192, 9)


def net():
    return nn.Sequential(nn.Linear(9, 16), nn.Tanh(), nn.Linear(16, 4))


def ridge(x, y, q):
    mu = x.mean(0)
    x = x - mu
    return y.mean(0) + (q - mu) @ np.linalg.solve(
        x.T @ x / len(x) + 0.05 * np.eye(x.shape[1]), x.T @ (y - y.mean(0)) / len(x)
    )


def fold(x, y, i, seed=134):
    torch.manual_seed(seed)
    pred, enc = net(), net()
    opt = torch.optim.Adam([*pred.parameters(), *enc.parameters()], lr=0.02)
    loss = BCS(num_slices=8, lmbd=10.0)
    a, b = [torch.tensor(t, dtype=torch.float32) for t in (x, y)]
    j = 1 - i
    for _ in range(48):
        opt.zero_grad()
        out = loss(pred(a[j]), enc(b[j]))
        out["loss"].backward()
        opt.step()
    with torch.no_grad():
        p = pred(a).numpy().astype(float)
        z = enc(b).numpy().astype(float)
    v = np.linalg.eigvalsh(np.cov(z[j].T, bias=True))
    diag = [np.sqrt(v.mean()), v.sum() ** 2 / max(v @ v, 1.0e-30)]
    f = np.concatenate([x, x**2], axis=2)
    delta = ridge(f[j], z[j] - p[j], f[i])
    # Decode predicted embedding to the central temperature, fit on training targets.
    raw = ridge(z[j], y[j, :, 4], p[i])
    return (
        np.array(
            [
                np.sum(r * r)
                for r in (
                    z[i] - z[j].mean(0),
                    z[i] - p[i],
                    z[i] - p[i] - delta,
                    y[i, :, 4],
                    y[i, :, 4] - raw,
                )
            ]
        ),
        diag,
        p[i],
        delta,
        raw,
        z,
    )


def score(low, high, seed=134, easy=False):
    x = patches(low, 4)
    y = x if easy else patches(high, 1)
    pairs = [fold(x, y, i, seed) for i in range(2)]
    e = np.array([p[0] for p in pairs])
    d = np.min([p[1] for p in pairs], axis=0)
    a, b, r, t, u = np.vstack([e.sum(0), e]).T
    values = np.array([1 - b / a, 1 - r / b, 1 - r / a, 1 - u / t])
    if not np.isfinite(values).all() or not np.isfinite(d).all():
        raise ValueError("invalid score")
    return values, d


def draw(cov, seed, n):
    rng = np.random.default_rng(seed)
    root = np.linalg.cholesky(cov)
    for _ in range(n):
        z = root @ rng.standard_normal((119, 6, 2))
        yield c.bands((z[..., 0] + 1j * z[..., 1]).T / np.sqrt(2), cov)


def report(label, data):
    print(label, "pooled / N / S, min spread and rank")
    print(np.round(data[0] * 100, 5), np.round(data[1], 5), flush=True)


def main():
    data = c.replay()
    cov = c.covariance(c.spectra()[0])
    low, high = c.bands(data["sky"][..., 2:121] * 1e6 / c.N, cov)
    obs, diag = score(low[0], high[0])
    report("INP", (obs, diag))
    report("raw", score(low[1], high[1]))
    report("seed135", score(low[0], high[0], 135))
    sims = [score(*a) for a in draw(cov, 13401, 199)]
    null = np.array([t[0] for t in sims])
    d = np.array([t[1] for t in sims])
    print("minimum", d.min(0), "flags", np.any(d < [0.05, 1.2], axis=1).sum())
    hits = (null[:, :, 0] >= obs[:, 0]).sum(0)
    print("hits", hits, "upper tails", (hits + 1) / 200)
    print(
        "null quantiles %",
        np.round(100 * np.quantile(null[:, :, 0], [0.025, 0.5, 0.975], axis=0), 4),
        flush=True,
    )
    for easy in (True, False):
        results = []
        for l, h in draw(cov, 13402, 32):
            results.append(score(l, h + 1.5 * c.project(l * l, 21, 120), easy=easy))
        a = np.array([t[0] for t in results])
        dd = np.array([t[1] for t in results])
        p = (1 + (null[None, :, :, 0] >= a[:, None, :, 0]).sum(1)) / 200
        ok = (p < 0.025) & (a[:, :, 1:] > 0).all(2)
        print(
            "easy",
            easy,
            "hits",
            ok.sum(0),
            "median %",
            np.round(100 * np.median(a[:, :, 0], 0), 4),
            "flags",
            np.any(dd < [0.05, 1.2], axis=1).sum(),
            flush=True,
        )
    np.savez("scores.npz", null=null, obs=obs, diag=d)


if __name__ == "__main__":
    main()
