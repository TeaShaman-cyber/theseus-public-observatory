"""Run in the replay directory after verifying the archived inputs."""

import itertools
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from rotations import normalized, pole, upper_count, verify_inputs


def direct(rows):
    scores = []
    for i, j in itertools.product(range(rows.shape[1]), repeat=2):
        a, b, c = rows[0], np.roll(rows[1], i), np.roll(rows[2], j)
        scores.append(a @ b + b @ c + c @ a)
    return np.array(scores)


class RotationTests(unittest.TestCase):
    def test_brute_force_and_common_rotation(self):
        rows = normalized(np.random.default_rng(42).normal(size=(6, 9)))
        north, south = pole(rows[:3]), pole(rows[3:])
        a, b = direct(rows[:3]), direct(rows[3:])
        np.testing.assert_allclose(north, a, rtol=0, atol=1e-12)
        np.testing.assert_allclose(south, b, rtol=0, atol=1e-12)
        np.testing.assert_allclose(
            pole(np.roll(rows[:3], 3, axis=1)), a, rtol=0, atol=1e-12
        )
        two = np.array([rows[0] @ np.roll(rows[1], k) for k in range(9)])
        for x, pairs in [(a, 6), (two, 4)]:
            y = b
            expected = sum(u + v >= x[0] + y[0] - pairs * 1e-12 for u in x for v in y)
            self.assertEqual(
                upper_count(north if pairs == 6 else pole(rows[:2]), south, pairs),
                expected,
            )

    def test_phase_controls(self):
        k = np.arange(16)
        orthogonal = normalized(np.cos(np.outer([2, 3, 5], k) * (2 * np.pi / 16)))
        null = pole(orthogonal)
        self.assertEqual(upper_count(null, null, 6), 16**4)
        aligned = pole(normalized(np.tile(k**2, (3, 1))))
        self.assertEqual(upper_count(aligned, aligned, 6), 1)
        with self.assertRaises(ValueError):
            normalized(np.ones((3, 16)))

    def test_swapped_payloads(self):
        verify_inputs(Path.cwd())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for row in Path("reference").read_text().splitlines():
                name = row.split()[0]
                (root / name).symlink_to(
                    Path.cwd() / {"p0": "p1", "p1": "p0"}.get(name, name)
                )
            (root / "reference").write_bytes(Path("reference").read_bytes())
            with self.assertRaisesRegex(ValueError, "p0:"):
                verify_inputs(root)

    def test_optimized_python_fails_closed(self):
        run = subprocess.run(
            [sys.executable, "-O", "rotations.py"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("PYTHONOPTIMIZE=0", run.stderr)


if __name__ == "__main__":
    unittest.main()
