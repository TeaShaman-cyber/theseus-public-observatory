"""Cross-pole probability forecasts of fine amplitude for Observatory #139."""

import numpy as np

import crossband as c

THRESHOLDS = np.array([0.5, 1.0, 1.5, 2.0])


def counts(low, high):
    """Batch x pole x coarse bin x (count, four exceedance counts)."""
    if low.shape != high.shape or low.ndim != 3 or low.shape[1:] != (6, c.N):
        raise ValueError("expected matching batches of six rings")
    if not (np.isfinite(low).all() and np.isfinite(high).all()):
        raise ValueError("nonfinite data")
    lvals = low.reshape(len(low), 2, -1)
    hvals = np.abs(high.reshape(len(high), 2, -1))
    groups = np.stack((lvals < -0.75, np.abs(lvals) <= 0.75, lvals > 0.75), axis=2)
    events = hvals[..., None] > np.r_[0.0, THRESHOLDS]
    events[..., 0] = True
    return groups.astype(float) @ events.astype(float)


def rates(training):
    totals = training.sum(axis=-2, keepdims=True)

    def smooth(table):
        return (table[..., 1:] + 0.5) / (table[..., :1] + 1)

    base = smooth(totals)
    return base, np.where(training[..., :1] > 0, smooth(training), base)


def scores(low, high):
    """Report gain for pooled/N/S and pooled thresholds, one row per sky."""
    held = counts(low, high)
    base, conditional = rates(held[:, ::-1])
    hits = held[..., 1:]
    misses = held[..., :1] - hits

    def losses(p):
        per = (hits * (1 - p) ** 2 + misses * p**2).sum(axis=2)
        poles = per.sum(axis=2)
        return np.column_stack((poles.sum(axis=1), poles, per.sum(axis=1)))

    return 1 - losses(conditional) / losses(base)


def skies(cov, seed, count):
    rng = np.random.Generator(np.random.PCG64(seed))
    roots = np.linalg.cholesky(cov)
    for start in range(0, count, 32):
        u = roots @ rng.standard_normal((min(count - start, 32), 119, 6, 2))
        z = (u[..., 0] + 1j * u[..., 1]).transpose(0, 2, 1) / np.sqrt(2)
        yield c.bands(z, cov)


def control_pairs(low, high):
    yield "unchanged", high
    yield "modulation", c.project(high * (1 + 0.25 * low), 21, 120)
    yield "shape", np.where(np.abs(low) > 0.75, high * np.abs(high) / np.sqrt(3), high)


def decision(ref, rows):
    hits = (ref[:, None] >= rows[None, :, 0]).sum(axis=0)
    tail = (hits + 1) / (len(ref) + 1)
    return hits, tail, (tail < 0.05) & (rows[:, 1:3] > 0).all(axis=1)


def shifts(low, high):
    return np.concatenate(
        [
            scores(
                np.broadcast_to(low, (32, *low.shape)),
                np.stack([np.roll(high, i, axis=-1) for i in range(start, start + 32)]),
            )[:, 0]
            for start in range(0, c.N, 32)
        ]
    )


def show(label, row):
    print(label, *(f"{v:.8f}" for v in row))


def run():
    data = c.replay()
    cov = c.covariance(c.spectra()[0])
    low, high = c.bands(data["sky"][..., 2:121] * 1e6 / c.N, cov)
    obs = scores(low, high)
    print("gain fractions: pooled N S | thresholds 0.5 1 1.5 2")
    show("I_STOKES_INP", obs[0])
    show("I_STOKES", obs[1])
    ref = np.concatenate(
        [scores(lows, highs)[:, 0] for lows, highs in skies(cov, 13901, 1999)]
    )
    show("null 2.5/50/97.5 pct", np.quantile(ref, [0.025, 0.5, 0.975]))
    hits, tail, passed = decision(ref, obs)
    print("primary", hits[0], "/", len(ref), "tail", tail[0], "pass", passed[0])
    print("raw tail", tail[1])
    rotated = shifts(low[0], high[0])
    np.testing.assert_allclose(rotated[0], obs[0, 0], rtol=0, atol=1e-12)
    print(
        "shifts >= observed", np.sum(rotated >= rotated[0] - 1e-12), "/", len(rotated)
    )
    controls = {}
    for lows, highs in skies(cov, 13902, 399):
        for label, h in control_pairs(lows, highs):
            controls.setdefault(label, []).append(scores(lows, h))
    for label, parts in controls.items():
        rows = np.concatenate(parts)
        print(label, "pass", decision(ref, rows)[2].sum(), "/", len(rows))
        show(label + " median", np.median(rows, axis=0))


if __name__ == "__main__":
    run()
