"""Cross-band QA. No downloads required."""

import unittest
import numpy as np
from crossband import (
    N,
    PENALTY,
    bands,
    evaluate,
    features,
    predict,
    project,
    skill,
    tail,
)


class CrossBandTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(128)
        self.low = project(rng.normal(size=(2, 6, N)), 2, 20)
        self.high = project(rng.normal(size=(2, 6, N)), 21, 120)

    def test_isolation(self):
        # Alter the labels in the held pole only. Its predictions must stay fixed.
        x, p = features(self.low)
        for obj, target in [(x, self.high), (p, project(self.high**2, 1, 20))]:
            original = predict(obj, target)
            for held, train in [(slice(3), slice(3, 6)), (slice(3, 6), slice(3))]:
                changed = target.copy()
                changed[:, held] *= -3
                new = predict(obj, changed)
                np.testing.assert_array_equal(new[:, held], original[:, held])
                self.assertGreater(
                    np.max(abs(new[:, train] - original[:, train])), 1e-6
                )

    def test_lstsq_and_pooled_score(self):
        # Solve the augmented system by least squares rather than normal equations.
        x = features(self.low)[0][0]
        y = self.high[0]
        expected = np.empty_like(y)
        for train, test in [(slice(3), slice(3, 6)), (slice(3, 6), slice(3))]:
            a = x[:, train].reshape(2, -1).T
            penalty = np.sqrt(len(a) * PENALTY) * np.eye(2)
            coef = np.linalg.lstsq(
                np.vstack([a, penalty]), np.r_[y[train].ravel(), 0.0, 0.0], rcond=None
            )[0]
            expected[test] = (coef @ x[:, test].reshape(2, -1)).reshape(3, N)
        np.testing.assert_allclose(predict(x, y), expected, rtol=0, atol=1e-12)
        for val, idx in zip(
            skill(x, y), [slice(None), slice(3), slice(3, 6)], strict=True
        ):
            self.assertAlmostEqual(
                val, 1 - np.sum((expected[idx] - y[idx]) ** 2) / np.sum(y[idx] ** 2)
            )
        with self.assertRaises(ValueError):
            skill(x, np.zeros_like(y))

    def test_edges_scaling_and_orthogonality(self):
        a = 2 * np.pi * np.arange(N) / N
        z = np.zeros((6, 119), complex)
        z[:, [0, 18, 19, 118]] = 1
        cov = np.broadcast_to(np.eye(6), (119, 6, 6))
        low, high = bands(z, cov)
        np.testing.assert_allclose(
            low[0], 2 * (np.cos(2 * a) + np.cos(20 * a)) / np.sqrt(38), atol=1e-12
        )
        np.testing.assert_allclose(
            high[0], 2 * (np.cos(21 * a) + np.cos(120 * a)) / np.sqrt(200), atol=1e-12
        )
        np.testing.assert_allclose((self.low * self.high).sum(axis=-1), 0, atol=1e-11)
        x, _ = features(self.low)
        np.testing.assert_allclose(np.fft.rfft(x)[..., 61:], 0, atol=1e-11)

    def test_synthetic_transfer_and_ties(self):
        x, _ = features(self.low * 4)
        scores = evaluate(self.low * 4, x[:, 0])
        self.assertTrue(np.all(scores[:, 0] > 0.95))
        normal = evaluate(self.low, self.high)
        np.testing.assert_allclose(
            evaluate(self.low, self.high, injected=0.0), normal[:, :2], atol=1e-12
        )
        np.testing.assert_allclose(
            evaluate(self.low[:, ::-1], self.high[:, ::-1]),
            normal[:, :, [0, 2, 1]],
            atol=1e-12,
        )
        self.assertEqual(tail(np.array([1.0, 2.0, 2.0, 3.0]), 2.0), (3, 0.8))


if __name__ == "__main__":
    unittest.main()
