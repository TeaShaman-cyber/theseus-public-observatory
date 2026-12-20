"""Small offline checks for the paired JEPA pilot."""

import unittest
from unittest.mock import patch

import numpy as np
import torch

import frozen as f
import pilot


class FrozenTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(42)
        self.x, self.y = rng.standard_normal((2, 2, 192, 9))

    def test_isolation_and_frozen_target(self):
        t, p, d = f.fold(self.x, self.y, 0)
        self.y[0] += 10
        new, q, e = f.fold(self.x, self.y, 0)
        np.testing.assert_array_equal(p, q)
        np.testing.assert_array_equal(d, e)
        self.assertFalse(np.array_equal(t, new))

    def test_same_start_and_plain_mse(self):
        x = torch.tensor(self.x[0], dtype=torch.float32)
        z = torch.tensor(self.y[0, :, :4], dtype=torch.float32)
        old = z.clone()
        starts = []
        # Keep the original constructor for the independent plain-MSE training.
        constructor = pilot.net

        def factory():
            m = constructor()
            starts.append(m(x).detach().clone())
            return m

        with patch.object(f.pilot, "net", side_effect=factory):
            plain = f.forecast(x, z, False)
            regular = f.forecast(x, z, True)
        torch.testing.assert_close(starts[0], starts[1], atol=0, rtol=0)
        self.assertFalse(torch.equal(plain(x), regular(x)))
        torch.testing.assert_close(z, old, atol=0, rtol=0)
        torch.manual_seed(135)
        reference = constructor()
        opt = torch.optim.Adam(reference.parameters(), lr=0.02)
        for _ in range(48):
            opt.zero_grad()
            torch.nn.functional.mse_loss(reference(x), z).backward()
            opt.step()
        torch.testing.assert_close(plain(x), reference(x), atol=0, rtol=0)

    def test_pool_and_decomposition(self):
        # Fold errors must be pooled by energy rather than averaging percentages.
        target = np.array([[1.0, -2.0], [-1.0, 2.0]])
        pred = np.stack([target, np.zeros_like(target), target + 3])
        first = f.components(target, pred)
        second = f.components(target * 3, pred * 0)
        both = f.ratios(np.array([[first, second]]))[0]
        np.testing.assert_allclose(both[0, :, 0], [0.9, 1, 1.26])
        np.testing.assert_allclose(both[:, :, 0], 1 + both[:, :, 2] - both[:, :, 3])
        self.assertEqual(first[2, 2], first[0, 2])
        with self.assertRaises(ValueError):
            f.components(0 * target, pred)
        with self.assertRaises(ValueError):
            f.components(target, pred * np.nan)

    def test_projection_statistic_and_patches(self):
        from losses import epps_pulley

        x = self.x[0]
        t = np.linspace(-3, 3, 10)
        g = np.exp(-t * t / 2)
        cf = np.exp(1j * x[:, :, None] * t).mean(0)
        ref = np.trapz(g * abs(cf - g) ** 2, t, axis=1)
        np.testing.assert_allclose(epps_pulley(torch.tensor(x)).numpy(), ref, atol=1e-7)
        a = np.arange(6 * 512).reshape(6, 512)
        for s in (1, 4):
            b = pilot.patches(a, s)
            for k, j, i in np.ndindex(6, 64, 9):
                self.assertEqual(
                    b[k // 3, (k % 3) * 64 + j, i], a[k, (j * 8 + (i - 4) * s) % 512]
                )
