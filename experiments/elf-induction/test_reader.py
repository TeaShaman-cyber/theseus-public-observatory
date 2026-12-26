"""Synthetic, offline ELF contract tests."""

import unittest
import numpy as np
from reader import spectrum, STEP_NS, WINDOW


class SpectrumTest(unittest.TestCase):
    def setUp(self):
        self.t = np.arange(WINDOW * 12, dtype=np.int64) * STEP_NS
        sec = self.t / 1e9
        self.x = np.column_stack(
            (2 * np.sin(2 * np.pi * 8 * sec), 3 * np.sin(2 * np.pi * 14 * sec))
        )
        self.freq = np.array([6, 25])
        self.gain = np.array([[2, 3], [2, 3]])

    def test_exact_grid_and_calibration(self):
        out = spectrum(self.t, self.x, self.freq, self.gain)
        self.assertEqual(out["usable_windows"], [12, 12])
        self.assertEqual(out["status"], ["diagnostic", "diagnostic"])
        for j, hz in enumerate((8, 14)):
            self.assertEqual(
                out["frequency_hz"][int(np.argmax(out["psd_nt2_per_hz"][j]))], hz
            )
            self.assertAlmostEqual(sum(out["psd_nt2_per_hz"][j]) / 20, 0.5, places=5)

    def test_timing_and_missing_are_not_zero(self):
        self.t[100] -= 20000000
        self.x[WINDOW + 1, 0] = -1e31
        out = spectrum(self.t, self.x, self.freq, self.gain)
        self.assertEqual(out["exact_windows"], 11)
        self.assertEqual(out["usable_windows"], [10, 11])

    def test_insufficient_support(self):
        out = spectrum(self.t[:WINDOW], self.x[:WINDOW], self.freq, self.gain)
        self.assertEqual(
            out["status"], ["insufficient_support", "insufficient_support"]
        )
        self.assertEqual(out["psd_nt2_per_hz"], [None, None])

    def test_repeated_windows_do_not_inflate_support(self):
        t = self.t.copy()
        for i in range(2, 11):
            t[i * WINDOW : (i + 1) * WINDOW] = t[WINDOW : 2 * WINDOW]
        out = spectrum(t, self.x, self.freq, self.gain)
        self.assertEqual(out["exact_windows"], 12)
        self.assertEqual(out["usable_windows"], [3, 3])
        self.assertEqual(out["psd_nt2_per_hz"], [None, None])

    def test_forward_gap_allowed_but_backward_window_rejected(self):
        t = self.t.copy()
        t[2 * WINDOW :] += WINDOW * STEP_NS
        t[4 * WINDOW : 5 * WINDOW] = t[:WINDOW]
        out = spectrum(t, self.x, self.freq, self.gain)
        self.assertEqual(out["usable_windows"], [11, 11])

    def test_gain_not_extrapolated(self):
        for f, g in [
            (np.array([7, 25]), self.gain),
            (self.freq, self.gain * 0),
            (np.array([25, 6]), self.gain),
        ]:
            with self.assertRaises(ValueError):
                spectrum(self.t, self.x, f, g)

    def test_wrong_shape_and_partial_window(self):
        with self.assertRaises(ValueError):
            spectrum(self.t, self.x[:, :1], self.freq, self.gain)
        with self.assertRaises(ValueError):
            spectrum(self.t[:-1], self.x[:-1], self.freq, self.gain)


if __name__ == "__main__":
    unittest.main()
