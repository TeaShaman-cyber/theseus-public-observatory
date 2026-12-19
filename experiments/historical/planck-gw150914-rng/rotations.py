"""Exact relative longitude rotations for Observatory #125. Run in the replay directory."""

import contextlib
import hashlib
import io
import runpy
from pathlib import Path

import numpy as np


def verify_inputs(root):
    """Bind the full pinned manifest to names, then verify every payload before parsing."""
    manifest = (root / "reference").read_bytes()
    if (
        hashlib.sha256(manifest).hexdigest()
        != "fd903c3d17d67e76d4affd713bf695ca4eb6af38049c08c7ee30c0fc2bf61e1c"
    ):
        raise ValueError("unexpected reference manifest")
    for line in manifest.decode("ascii").splitlines():
        name, _, size, digest = line.split()
        path = root / name
        if (
            path.stat().st_size != int(size)
            or hashlib.sha256(path.read_bytes()).hexdigest() != digest
        ):
            raise ValueError(f"{name}: size or digest mismatch")


def replay():
    if not __debug__:
        raise RuntimeError(
            "Run without -O and with PYTHONOPTIMIZE=0 to retain archival checks"
        )
    verify_inputs(Path.cwd())
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        data = runpy.run_path("compare.py")
    if output.getvalue().encode("utf-8") != Path("comparison.txt").read_bytes():
        raise ValueError("original RNG output changed, inspect the baseline first")
    if data["labels"] != ["N256", "N384", "N512", "S256", "S384", "S512"]:
        raise ValueError("unexpected ring order")
    return data


def normalized(rows):
    centered = rows - rows.mean(axis=-1, keepdims=True)
    norms = np.linalg.norm(centered, axis=-1, keepdims=True)
    if not np.all(np.isfinite(norms) & (norms > 0)):
        raise ValueError("nonfinite or constant ring")
    return centered / norms


def correlations(a, b):
    """Pearson values for roll(b, shift) against a, both centered with unit norm."""
    return np.fft.irfft(np.fft.rfft(a) * np.fft.rfft(b).conj(), n=len(a))


def pole(rows):
    # Return sums so all pairs keep equal weight even when N256 is dropped.
    ab = correlations(rows[0], rows[1])
    if len(rows) == 2:
        return ab
    ac = correlations(rows[0], rows[2])
    bc = correlations(rows[1], rows[2])
    shifts = np.arange(len(ab))
    return (
        ab[:, None] + ac[None, :] + bc[(shifts[None, :] - shifts[:, None]) % len(ab)]
    ).ravel()


def upper_count(north, south, pairs):
    # A tolerance of 1e-12 on mean r includes ties despite FFT roundoff.
    cutoff = north[0] + south[0] - pairs * 1e-12
    insertion = np.searchsorted(np.sort(south), cutoff - north, side="left")
    return int(np.sum(len(south) - insertion, dtype=np.int64))


def report(label, spectra, low=2, high=120):
    band = spectra.copy()
    band[:, :low] = 0
    band[:, high + 1 :] = 0
    x = normalized(np.fft.irfft(band, n=512))
    north = pole(x[:3])
    south = pole(x[3:])
    n_pairs = 3
    pairs = n_pairs + 3
    count = upper_count(north, south, pairs)
    total = int(north.size) * int(south.size)
    print(
        f"{label} north={north[0] / n_pairs:.8f} south={south[0] / 3:.8f} "
        f"mean={(north[0] + south[0]) / pairs:.8f} tail={count}/{total} p={count / total:.10g}"
    )
    return x


def interpolate_n256(data):
    """Replace only the six flagged native pixels, before the longitude FFT."""
    sky = data["sky"].copy()
    keep = data["masks"][0]
    if (
        len(keep) != 1024
        or np.count_nonzero(~keep) != 6
        or not np.all(np.concatenate(data["masks"][1:]))
    ):
        raise ValueError("unexpected TMASK selection")
    i = np.arange(256)
    idx = (
        data["split"](2048 - 256 + i) + 2 * data["split"](2047 - i) - (2048**2 - 512**2)
    )
    values = np.vstack(
        [
            np.memmap(f"p{face}", dtype=">f4", mode="r", shape=(512**2, 10))[idx]
            for face in range(4)
        ]
    )[:, [5, 0]].T.astype(float)

    def spectrum(rows):
        modes = np.arange(121)
        result = np.fft.rfft(rows)[:, :121] * (512 / len(keep))
        result *= np.exp(-1j * np.pi * modes / len(keep))
        result[:, :2] = 0
        return result

    np.testing.assert_allclose(spectrum(values), sky[:, 0, :121], rtol=0, atol=1e-14)
    grid = np.arange(len(keep))
    for row in values:
        row[~keep] = np.interp(grid[~keep], grid[keep], row[keep], period=len(keep))
    sky[:, 0, :121] = spectrum(values)
    return sky


def main():
    data = replay()
    sky = data["sky"]
    x = report("primary", sky[0])
    for offset in (0, 3):
        for i, j in ((0, 1), (0, 2), (1, 2)):
            a, b = x[offset + i], x[offset + j]
            direct = [a @ np.roll(b, k) for k in range(len(a))]
            np.testing.assert_allclose(correlations(a, b), direct, rtol=0, atol=1e-12)
            print(
                "NS"[offset // 3],
                (256, 384, 512)[i],
                (256, 384, 512)[j],
                f"{direct[0]:.8f}",
            )
    report("raw", sky[1])
    report("low", sky[0], high=20)
    report("high", sky[0], low=21)
    interpolated = interpolate_n256(data)
    report("interpolated", interpolated[0])
    report("interpolated-raw", interpolated[1])
    omissions = []
    for idx, label in enumerate(("N256", "N384", "N512", "S256", "S384", "S512")):
        north = pole(x[[i for i in range(3) if i != idx]])
        south = pole(x[[i for i in range(3, 6) if i != idx]])
        count = upper_count(north, south, 4)
        total = int(north.size) * int(south.size)
        omissions.append(count / total)
        print(
            f"omit {label} mean={(north[0] + south[0]) / 4:.8f} tail={count}/{total} p={count / total:.10g}"
        )
    print(f"minimum x 6 (capped)={min(1.0, 6 * min(omissions)):.10g}")


if __name__ == "__main__":
    main()
