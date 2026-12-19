"""Offline checks for the model, independent of the Planck downloads."""

import hashlib
from pathlib import Path
import tempfile
import unittest

import numpy as np

from lcdm import covariance, direct_check, harmonic_check, pinned, scores


class ModelTests(unittest.TestCase):
    def test_pure_quadrupole(self):
        # P2(A+B cos φ) has complex m=2 coefficient 3 B²/8.
        cov = covariance(np.array([0.0, 0.0, 1.0]), 256)
        radii = np.array([256, 384, 512] * 2, dtype=float)
        s2 = 1 - (1 - radii**2 / (3 * 2048**2)) ** 2
        np.testing.assert_allclose(cov[0], 3 * np.outer(s2, s2) / 8, atol=1e-14, rtol=0)
        np.testing.assert_allclose(cov[1:], 0, atol=1e-14, rtol=0)
        with self.assertRaises(ValueError):
            covariance(np.ones(33), 152)

    def test_odd_and_even_multipoles(self):
        harmonic_check(np.arange(33, dtype=float) ** 2)

    def test_band_edges_and_sign(self):
        z = np.zeros((1, 6, 119), complex)
        z[0, :, [0, 18]] = 1
        z[0, :, 19] = [1, -1, 1, 1, -1, 1]
        z[0, :, -1] = [1, -1, 1, 1, -1, 1]
        direct_check(z)
        np.testing.assert_allclose(scores(z)[0], [1 / 3, 1, -1 / 3, 4 / 3], atol=1e-12)

    def test_cached_corruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "spectrum"
            path.write_bytes(b"abc")
            with self.assertRaises(ValueError):
                pinned(path, ("unused", 3, hashlib.sha256(b"xyz").hexdigest()))


if __name__ == "__main__":
    unittest.main()
