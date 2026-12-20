"""Direct point-by-point checks for #139."""

import unittest

import numpy as np

import chances as f


def direct(low, high):
    bins = np.where(low < -0.75, -1, np.where(low > 0.75, 1, 0))
    losses = np.zeros((2, 4, 2))
    for pole in range(2):
        test = np.arange(6) // 3 == pole
        for j, t in enumerate([0.5, 1, 1.5, 2]):
            outcome = abs(high) > t
            training = outcome[~test]
            baseline = (training.sum() + 0.5) / (training.size + 1)
            pred = np.full(outcome[test].shape, baseline)
            for value in [-1, 0, 1]:
                subset = training[bins[~test] == value]
                if subset.size:
                    pred[bins[test] == value] = (subset.sum() + 0.5) / (subset.size + 1)
            for i, p in enumerate([baseline, pred]):
                losses[pole, j, i] = ((outcome[test] - p) ** 2).sum()
    table = np.vstack([losses.sum(axis=(0, 1)), losses.sum(axis=1), losses.sum(axis=0)])
    return 1 - table[:, 1] / table[:, 0]


class TestChances(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(139)
        self.x, self.y = rng.normal(size=(2, 3, 6, 512))

    def test_brier(self):
        self.x[0, :3] = 0
        self.x[1, :, :2] = [-0.75, 0.75]
        self.y[1, :, :4] = [-0.5, 1, 1.5, -2]
        expected = [direct(x, y) for x, y in zip(self.x, self.y, strict=True)]
        np.testing.assert_allclose(f.scores(self.x, self.y), expected, atol=1e-14)

    def test_empty_groups(self):
        self.x[:, :3] = 1
        self.x[:, 3:] = -1
        np.testing.assert_array_equal(f.scores(self.x, self.y), 0)

    def test_swap_and_sign(self):
        a = f.scores(self.x, self.y)
        b = f.scores(self.x[:, ::-1], -self.y[:, ::-1])
        np.testing.assert_allclose(a, b[:, [0, 2, 1, 3, 4, 5, 6]], atol=1e-14)

    def test_conditional_success(self):
        self.y[:] = 3 * (abs(self.x) > 0.75)
        self.assertTrue(np.all(f.scores(self.x, self.y) > 0.99))

    def test_decision(self):
        ref = np.arange(19)
        rows = np.array([[19, 1, 1], [18, 1, 1], [19, 0, 1]])
        hits, p, passed = f.decision(ref, rows)
        np.testing.assert_array_equal(hits, [0, 1, 0])
        np.testing.assert_array_equal(p, [0.05, 0.1, 0.05])
        self.assertFalse(passed.any())
        np.testing.assert_array_equal(
            f.decision(np.arange(20), rows + [1, 0, 0])[2], [True, False, False]
        )

    def test_shape_keeps_second_moment(self):
        # Mean square 1 and fourth moment 3 before transformation.
        h = np.sqrt([5] + [0.5] * 8)
        h = np.tile(np.r_[h, -h], 2)
        transformed = dict(f.control_pairs(np.ones_like(h), h))["shape"]
        self.assertAlmostEqual(np.mean(transformed**2), 1)
        self.assertGreater(max(abs(transformed)), max(abs(h)))
        np.testing.assert_array_equal(
            dict(f.control_pairs(np.zeros_like(h), h))["shape"], h
        )

    def test_reject_invalid(self):
        with self.assertRaises(ValueError):
            f.scores(self.x, self.y[:, :3])
        self.y[1, 2, 5] = np.nan
        with self.assertRaises(ValueError):
            f.scores(self.x, self.y)
