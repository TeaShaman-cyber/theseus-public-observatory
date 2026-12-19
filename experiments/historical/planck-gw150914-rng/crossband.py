"""Cross-pole prediction of fine structure from coarse ring modes, Observatory #125."""

import numpy as np
from scipy.stats import binomtest

from lcdm import covariance, spectra
from rotations import replay

PENALTY = 0.05
LABELS = ("signed", "power", "linear-power")
N = 512


def project(x, first, last):
    """Circular bandpass on the last axis, inclusive at both ends."""
    modes = np.fft.rfft(x)
    modes[..., :first] = 0
    modes[..., last + 1 :] = 0
    return np.fft.irfft(modes, n=x.shape[-1])


def bands(z, cov):
    # z is in microkelvin, with Fourier-series normalization, m=2..120.
    rows = []
    for lo, hi in ((2, 20), (21, 120)):
        part = slice(lo - 2, hi - 1)
        variance = 2 * np.diagonal(cov[part], axis1=1, axis2=2).sum(axis=0)
        if not np.all(np.isfinite(variance) & (variance > 0)):
            raise ValueError("invalid reference variance")
        padded = np.zeros(z.shape[:-1] + (N // 2 + 1,), complex)
        padded[..., lo : hi + 1] = z[..., part]
        rows.append(
            np.fft.irfft(padded, n=N, norm="forward") / np.sqrt(variance[:, None])
        )
    return rows


def fit(x, y):
    # Last axes of x are features, rings, longitude. Pool only training rings.
    gram = np.einsum("...irl,...jrl->...ij", x, x)
    rhs = np.einsum("...irl,...rl->...i", x, y)
    reg = PENALTY * y.shape[-1] * y.shape[-2] * np.eye(x.shape[-3])
    return np.linalg.solve(gram + reg, rhs[..., None])[..., 0]


def predict(x, y):
    """For each pole only the opposite pole provides labels."""
    result = np.empty_like(y, dtype=float)
    north, south = slice(0, 3), slice(3, 6)
    for train, test in ((north, south), (south, north)):
        beta = fit(x[..., train, :], y[..., train, :])
        result[..., test, :] = np.einsum("...i,...irl->...rl", beta, x[..., test, :])
    return result


def skill(x, y):
    # Pooled, held-out North, held-out South. Ratios use sums, not mean fold scores.
    estimate = predict(x, y)
    error = np.sum((y - estimate) ** 2, axis=-1)
    baseline = np.sum(y * y, axis=-1)

    def totals(a):
        return np.stack(
            (a.sum(axis=-1), a[..., :3].sum(axis=-1), a[..., 3:].sum(axis=-1)), axis=-1
        )

    denom = totals(baseline)
    if np.any(denom <= 0):
        raise ValueError("zero baseline error")
    scores = 1 - totals(error) / denom
    if not np.isfinite(scores).all():
        raise ValueError("nonfinite transfer score")
    return scores


def features(low):
    square = low**2
    signed = np.stack(
        (project(square, 21, 120), project(square * low, 21, 120)), axis=-3
    )
    power = np.stack((low, project(square, 1, 20)), axis=-3)
    return signed, power


def evaluate(low, high, injected=None):
    x, p = features(low)
    if injected is not None:
        signed_target = high + injected * x[..., 0, :, :]
        modulated = project(high * (1 + injected * low), 21, 120)
        return np.stack(
            (skill(x, signed_target), skill(p, project(modulated**2, 1, 20))), axis=-2
        )
    envelope = project(high**2, 1, 20)
    return np.stack(
        (skill(x, high), skill(p, envelope), skill(p[..., :1, :, :], envelope)), axis=-2
    )


def ensemble(cov, rng, count, injected=None):
    roots = np.linalg.cholesky(cov)
    results = []
    for start in range(0, count, 64):
        g = rng.standard_normal((min(count - start, 64), 119, 6, 2))
        u = roots @ g
        z = (u[..., 0] + 1j * u[..., 1]).transpose(0, 2, 1) / np.sqrt(2)
        results.append(evaluate(*bands(z, cov), injected=injected))
    return np.concatenate(results)


def tail(reference, target):
    hits = int(np.count_nonzero(reference >= target))
    return hits, (hits + 1) / (len(reference) + 1)


def report(label, values, observed):
    for i, case in enumerate(LABELS):
        ref = values[:, i, 0]
        hits, p = tail(ref, observed[0, i, 0])
        ci = binomtest(hits, len(ref)).proportion_ci(confidence_level=0.95)
        lo, mid, hi = np.quantile(ref, [0.025, 0.5, 0.975])
        print(
            f"{label} {case} null=[{lo:.7f},{mid:.7f},{hi:.7f}] "
            f"hits={hits}/{len(ref)} p={p:.5f} MC95=[{ci.low:.5f},{ci.high:.5f}] "
            f"raw_p={tail(ref, observed[1, i, 0])[1]:.5f}"
        )
        if i < 2 and label == "PCG64":
            adj = min(1.0, 2 * p)
            passed = adj < 0.05 and np.all(observed[0, i, 1:] > 0)
            print(
                f"{case} Bonferroni={adj:.5f} positive_both_and_adjusted_below_0.05={passed}"
            )


def main():
    data = replay()
    cov = covariance(spectra()[0])
    measured = data["sky"][..., 2:121] * 1e6 / N
    low, high = bands(measured, cov)
    observed = evaluate(low, high)
    print(
        "gain = 1 - SSE / zero-prediction SSE. Columns: pooled, held North, held South"
    )
    for field, rows in zip(("I_STOKES_INP", "I_STOKES"), observed, strict=True):
        for case, row in zip(LABELS, rows, strict=True):
            print(field, case, *(f"{v:.8f}" for v in row))
    null = ensemble(cov, np.random.Generator(np.random.PCG64(20261222)), 9999)
    report("PCG64", null, observed)
    report(
        "Philox",
        ensemble(cov, np.random.Generator(np.random.Philox(20261223)), 1999),
        observed,
    )
    # Secondary checks added after the two primary scores were known.
    shifted = np.concatenate(
        [
            evaluate(
                np.broadcast_to(low[0], (64, 6, N)),
                np.stack(
                    [np.roll(high[0], k, axis=-1) for k in range(start, start + 64)]
                ),
            )
            for start in range(0, N, 64)
        ]
    )
    np.testing.assert_allclose(shifted[0], observed[0], atol=1e-12, rtol=0)
    for i, case in enumerate(LABELS[:2]):
        hits = int(np.sum(shifted[:, i, 0] >= observed[0, i, 0] - 1e-12))
        print(f"relative shifts {case} hits={hits}/{N} fraction={hits / N:.6f}")
    for amplitude in (0.0, 0.10, 0.25, 0.50):
        pos = ensemble(
            cov, np.random.Generator(np.random.PCG64(20261224)), 999, injected=amplitude
        )
        for i, case in enumerate(LABELS[:2]):
            sorted_null = np.sort(null[:, i, 0])
            hits = len(null) - np.searchsorted(sorted_null, pos[:, i, 0], side="left")
            detected = (2 * (hits + 1) / (len(null) + 1) < 0.05) & (
                pos[:, i, 1:] > 0
            ).all(axis=1)
            print(
                f"injected {amplitude:.2f} {case} median={np.median(pos[:, i, 0]):.7f} detected={detected.sum()}/{len(pos)}"
            )


if __name__ == "__main__":
    main()
