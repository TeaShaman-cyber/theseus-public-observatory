"""Run from the historical experiment directory with python -m unittest test_amplitude."""

import csv
import unittest
from fractions import Fraction
from pathlib import Path

import amplitude as a

CSV = Path(__file__).with_name("frozen.csv")


class AmplitudeTests(unittest.TestCase):
    def test_explicit_vectors(self):
        target = [2, -2, 3]
        pred = [1, -1, 0]
        fold = a.Fold(17, 2, 8)
        self.assertEqual(fold.scale(), 2)
        for k in (0, 0.1, 1, 2, 3, 10):
            actual = sum((y - k * x) ** 2 for y, x in zip(target, pred, strict=True))
            self.assertAlmostEqual(fold.base - fold.saved(k), actual)
            self.assertLessEqual(fold.saved(k), fold.saved(fold.scale()))

    def test_cannot_flip_sign(self):
        for f in (a.Fold(4, 1, -4), a.Fold(4, 0, 0)):
            self.assertEqual(f.scale(), 0)
            self.assertEqual(a.ceiling(f, f).gain, 0)

    def test_unequal_poles_and_conflicting_signs(self):
        # y = (3,-1), p = (1,1). Joint optimal forecast (1,1).
        v = a.ceiling(a.Fold(9, 1, 6), a.Fold(1, 1, -2))
        self.assertEqual(v.scale, 1)
        self.assertAlmostEqual(v.gain, 0.2)
        self.assertAlmostEqual(v.north, 5 / 9)
        self.assertEqual(v.south, -3)
        self.assertAlmostEqual(v.separate, 0.9)

    def test_ties_and_pairing(self):
        self.assertEqual(a.tail(2, [1, 2, 3]), 0.75)
        self.assertEqual(a.tail(4, [1, 2, 3]), 0.25)

    def test_corruption(self):
        with self.assertRaises(ValueError):
            a.load(CSV.read_bytes() + b"\n")

    def test_exact_from_errors(self):
        # Independently reconstruct the vertex from unit-scale SSE, never twice_inner.
        groups = a.load(CSV.read_bytes())
        sums = {}
        with CSV.open(encoding="ascii") as f:
            for r in csv.DictReader(f):
                key = r["group"], int(r["sky"]), r["method"]
                values = sums.setdefault(key, [0, 0, 0])
                for i, field in enumerate(("baseline", "error", "energy")):
                    values[i] += Fraction(r[field])
        self.assertEqual(len(sums), 792)
        for (group, i, m), (base, error, energy) in sums.items():
            v = groups[group][i][m]
            linear = max(0, base + energy - error)
            exact = linear**2 / (4 * energy * base) if energy else 0
            self.assertAlmostEqual(v.gain, float(exact), delta=1e-9)
            self.assertGreaterEqual(v.gain, 0)
            self.assertLessEqual(v.gain, v.separate + 1e-12)
            self.assertLessEqual(v.separate, 1 + 1e-12)


if __name__ == "__main__":
    unittest.main()
