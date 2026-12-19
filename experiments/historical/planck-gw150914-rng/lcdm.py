"""Signal-only Gaussian Planck TT reference for the six fixed rings in #125."""

import hashlib
from pathlib import Path
import subprocess

import numpy as np
from scipy.special import sph_harm
from scipy.stats import binomtest

from rotations import replay

THEORY = (
    "https://irsa.ipac.caltech.edu/data/Planck/release_3/ancillary-data/cosmoparams/COM_PowerSpect_CMB-base-plikHM-TTTEEE-lowl-lowE-lensing-minimum-theory_R3.01.txt",
    205647,
    "50eecd4422e22026070bdacf9fa8a7e7ef3badf4fa50fffea040df669715cf51",
)
PIXEL = (
    "https://healpy.github.io/healpy-data/pixel_window_functions/pixel_window_n2048.fits",
    138240,
    "15ec2d48a18dd6ef22bc92386c1971a209641b3a087e0b403ee84a47611c0113",
)
NORTH = 1 - np.array([256, 384, 512], dtype=float) ** 2 / (3 * 2048**2)
COS_THETA = np.r_[NORTH, -NORTH]
LEFT = [0, 0, 1, 3, 3, 4]
RIGHT = [1, 2, 2, 4, 5, 5]
BANDS = (("all", 2, 120), ("low", 2, 20), ("high", 21, 120))


def pinned(name, product):
    url, size, digest = product
    p = Path(name)
    if not p.exists():
        subprocess.run(
            [
                "curl",
                "-fsSL",
                "--max-filesize",
                str(size),
                "--max-time",
                "45",
                "--retry",
                "2",
                url,
                "-o",
                name,
            ],
            check=True,
        )
    if p.stat().st_size != size or hashlib.sha256(p.read_bytes()).hexdigest() != digest:
        raise ValueError(f"{name}: wrong input, remove it before refetching")
    return p


def spectra():
    ell, dl = np.loadtxt(pinned("theory.txt", THEORY), usecols=(0, 1), unpack=True)
    np.testing.assert_array_equal(ell, np.arange(2, 2509))
    # Pinned FITS BINTABLE: 2 header blocks, 8193 rows, two float64 columns.
    pixel = np.fromfile(
        pinned("pix.fits", PIXEL), dtype=">f8", offset=5760, count=8193 * 2
    ).reshape(-1, 2)[:, 0]
    np.testing.assert_allclose(pixel[0], 1, atol=1e-8, rtol=0)
    if not (np.all(dl > 0) and np.all((pixel > 0) & (pixel <= 1.000001))):
        raise ValueError("invalid TT or pixel window")
    sigma = np.deg2rad(5 / 60) / np.sqrt(8 * np.log(2))
    beam2 = np.exp(-ell * (ell + 1) * sigma**2)
    cl = 2 * np.pi * dl / (ell * (ell + 1))
    coeff = np.r_[0.0, 0.0, (2 * ell + 1) / (4 * np.pi) * cl * beam2]
    return coeff * pixel[: len(coeff)] ** 2, coeff


def covariance(coeff, grid=4096):
    # The kernel is a trigonometric polynomial of degree <= lmax.
    # grid > lmax + 120 avoids folding into any retained mode.
    if grid <= len(coeff) - 1 + 120:
        raise ValueError("longitude grid too short")
    sin_theta = np.sqrt(1 - COS_THETA**2)
    cosine = np.cos(2 * np.pi * np.arange(grid) / grid)
    out = np.empty((119, 6, 6))
    for i in range(6):
        for j in range(i + 1):
            arg = COS_THETA[i] * COS_THETA[j] + sin_theta[i] * sin_theta[j] * cosine
            kernel = np.polynomial.legendre.legval(np.clip(arg, -1, 1), coeff)
            if i == j:
                np.testing.assert_allclose(kernel[0], coeff.sum(), rtol=1e-9)
            ft = np.fft.rfft(kernel) / grid
            np.testing.assert_allclose(ft.imag, 0, rtol=0, atol=1e-8)
            out[:, i, j] = out[:, j, i] = ft.real[2:121]
    return out


def harmonic_check(coeff):
    # Direct, independent sum over spherical harmonics at longitude zero.
    short = coeff[:33]
    cov = covariance(short, 256)
    for m in range(2, len(short)):
        ell = np.arange(m, len(short))
        cl = short[m:] * 4 * np.pi / (2 * ell + 1)
        y = sph_harm(m, ell[:, None], 0, np.arccos(COS_THETA)).real
        np.testing.assert_allclose(cov[m - 2], (y.T * cl) @ y, rtol=1e-9, atol=1e-8)


def scores(z):
    """Mean within-pole r via Parseval. Last axes are ring and positive m=2..120."""
    results = []
    for _, lo, hi in BANDS:
        v = z[..., lo - 2 : hi - 1]
        v = v / np.linalg.norm(v, axis=-1, keepdims=True)
        cross = np.einsum(
            "...im,...im->...i", v[..., LEFT, :], v[..., RIGHT, :].conj()
        ).real
        results.append(cross.mean(axis=-1))
    return np.stack([*results, results[1] - results[2]], axis=-1)


def direct_check(z):
    for k, (_, lo, hi) in enumerate(BANDS):
        padded = np.zeros(z.shape[:-1] + (257,), complex)
        padded[..., lo : hi + 1] = z[..., lo - 2 : hi - 1]
        rows = np.fft.irfft(padded)
        actual = np.array([np.corrcoef(x)[LEFT, RIGHT].mean() for x in rows])
        np.testing.assert_allclose(scores(z)[:, k], actual, atol=1e-12, rtol=0)


def simulate(cov, rng, n, scan=None):
    """Draw joint complex Fourier coefficients, independently across positive m."""
    roots = np.linalg.cholesky(cov)
    observed = np.zeros_like(cov)
    stats = []
    maxima = []
    for start in range(0, n, 128):
        size = min(128, n - start)
        g = rng.standard_normal((size, 119, 6, 2))
        u = np.einsum("mij,bmjk->bimk", roots, g)
        z = (u[..., 0] + 1j * u[..., 1]) / np.sqrt(2)
        if start == 0:
            direct_check(z[:5])
        observed += np.einsum("bim,bjm->mij", z, z.conj()).real
        stats.append(scores(z))
        if scan is not None and start < 3999:
            sample = z[: 3999 - start]
            for i in range(0, len(sample), 16):
                padded = np.pad(sample[i : i + 16], ((0, 0), (0, 0), (2, 136)))
                maxima.extend(scan(padded).max(axis=(1, 2, 3)))
    diag = np.diagonal(cov, axis1=1, axis2=2)
    error = (observed / n - cov) / np.sqrt(diag[:, :, None] * diag[:, None, :] / n)
    if not np.isfinite(error).all() or np.max(np.abs(error)) > 7:
        raise ValueError("empirical covariance check failed")
    print(f"max standardized covariance error {np.max(np.abs(error)):.3f}")
    return np.concatenate(stats), np.array(maxima)


def summarize(name, values, target, raw):
    if not np.all(np.isfinite(values)) or not np.isfinite([target, raw]).all():
        raise ValueError("nonfinite statistic")
    n = len(values)
    hits = int(np.sum(values >= target))
    lo, mid, hi = np.quantile(values, [0.025, 0.5, 0.975])
    ci = binomtest(hits, n).proportion_ci(confidence_level=0.95)
    print(
        f"{name} obs={target:.8f} model=[{lo:.6f},{mid:.6f},{hi:.6f}] "
        f"hits={hits}/{n} p={(hits + 1) / (n + 1):.6f} MC95=[{ci.low:.5f},{ci.high:.5f}] "
        f"raw_p={(1 + np.sum(values >= raw)) / (n + 1):.6f}"
    )


def main():
    data = replay()
    z = data["sky"][:, :, 2:121]
    direct_check(z)
    targets = scores(z)
    np.testing.assert_allclose(
        targets[0, :3], [0.05928292, 0.11603822, -0.02767470], rtol=0, atol=5.1e-9
    )
    base, beam = spectra()
    harmonic_check(base)
    cov = covariance(base)
    np.testing.assert_allclose(cov, covariance(base, 8192), atol=1e-8, rtol=1e-9)
    print(f"signal rms before longitude cuts {np.sqrt(base.sum()):.3f} uK")
    print(f"minimum eigenvalue {np.linalg.eigvalsh(cov).min():.6g}")
    print("PCG64 seed 20261220")
    draws, peaks = simulate(
        cov, np.random.default_rng(np.random.PCG64(20261220)), 49999, data["statistic"]
    )
    for k, label in enumerate(["all", "low", "high", "low-high"]):
        summarize(label, draws[:, k], *targets[:, k])
    print(f"descriptive low > high: {np.count_nonzero(draws[:, 3] > 0)}/{len(draws)}")
    if len(peaks) != 3999:
        raise ValueError("incomplete template scan")
    template = data["statistic"](data["sky"]).max(axis=(1, 2, 3))
    np.testing.assert_allclose(template[0], 3.905017819313678, rtol=1e-12)
    summarize("template", peaks, *template)
    print("Philox seed 20261221")
    other, _ = simulate(cov, np.random.default_rng(np.random.Philox(20261221)), 9999)
    summarize("low-high", other[:, 3], *targets[:, 3])
    print("PCG64 seed 20261220 paired window check")
    summarize("with-pixel", draws[:9999, 3], *targets[:, 3])
    alt, _ = simulate(
        covariance(beam), np.random.default_rng(np.random.PCG64(20261220)), 9999
    )
    summarize("no-pixel", alt[:, 3], *targets[:, 3])


if __name__ == "__main__":
    main()
