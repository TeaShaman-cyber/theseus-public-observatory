import copy
import unittest

import numpy as np
from scipy.integrate import quad
from scipy.special import beta as beta_fn

from observatory_site.tests.test_relaxation_screen import fixture, split_train_fixture
from scripts import research_plan as rp
from scripts.relaxation_compare import beta_weights, compare, metrics, rc


class CompareTests(unittest.TestCase):
    def test_rc_step_matches_exact_solution(self):
        np.testing.assert_allclose(
            rc(np.ones(12), 4), 1 - np.exp(-np.arange(1, 13) / 4)
        )

    def test_beta_mass_matches_independent_quadrature(self):
        a, slow = 0.15, 10.0
        b, tau = 0.5 - 2 * a, a * slow
        weights = beta_weights(8, a, slow)
        for i, w in enumerate(weights):
            expected = quad(
                lambda t: (
                    np.exp(-a * t / tau)
                    * (-np.expm1(-t / tau)) ** (b - 1)
                    / (tau * beta_fn(a, b))
                ),
                i,
                i + 1,
            )[0]
            self.assertAlmostEqual(w, expected, places=9)
        self.assertTrue(np.all(weights >= 0))
        self.assertLessEqual(weights.sum(), 1)

    def test_holdout_outcome_cannot_change_training(self):
        data = fixture()
        first = compare(data, ["train"], ["test"], 1)
        changed = copy.deepcopy(data)
        entry = changed["inputs"][1]
        for row in entry["receipt"]["rows"]:
            row["dst"] *= 2
        entry["receipt"]["slice_sha256"] = rp.digest(entry["receipt"]["rows"])
        entry["receipt_sha256"] = rp.digest(entry["receipt"])
        second = compare(changed, ["train"], ["test"], 1)
        for lag in ("0", "1"):
            for name in first["models"][lag]:
                self.assertEqual(
                    first["models"][lag][name]["fit"],
                    second["models"][lag][name]["fit"],
                )
        self.assertNotEqual(
            first["models"]["0"]["static"]["holdout"],
            second["models"]["0"]["static"]["holdout"],
        )
        self.assertEqual(first["inference"], "NONE")

    def test_insufficient_data_never_fits(self):
        result = compare(fixture(), ["train"], ["test"], 3)
        self.assertEqual(result["status"], "INSUFFICIENT_INPUTS")
        self.assertNotIn("models", result)

    def test_contiguous_selection_split_preserves_fits_and_metrics(self):
        first = compare(fixture(), ["train"], ["test"], 1)
        second = compare(split_train_fixture(), ["train-a", "train-b"], ["test"], 1)
        self.assertEqual(first["models"], second["models"])

    def test_known_rc_recovers_time_and_gain(self):
        from datetime import datetime, timedelta
        from math import exp

        from observatory_site.tests.test_research_plan import plan, selection
        from scripts import research_execute as ex

        selections, receipts = [], []
        for name, date in (("train", "2024-01-01"), ("test", "2024-01-05")):
            s = selection(name, "nasa-omni-hourly")
            start = datetime.fromisoformat(date + "T00:00:00Z")
            end = start + timedelta(hours=48)
            s.update(
                start=start.isoformat().replace("+00:00", "Z"),
                end=end.isoformat().replace("+00:00", "Z"),
            )
            selections.append(s)
            rows = []
            x = 0.0
            for i in range(48):
                u = float((i * 7 + (3 if name == "test" else 0)) % 11)
                x = exp(-1 / 4) * x + (1 - exp(-1 / 4)) * u
                rows.append(
                    {
                        "interval_start": (start + timedelta(hours=i)).isoformat(),
                        "interval_end": (start + timedelta(hours=i + 1)).isoformat(),
                        "bz": -(u + 0.5) * 2.5,
                        "speed": 400.0,
                        "dst": -(10 + 3 * x),
                    }
                )
            receipts.append(
                {
                    "source": "nasa-omni-hourly",
                    "route": "remote-hapi",
                    "window": {k: s[k] for k in ("start", "end")},
                    "rows": rows,
                    "slice_sha256": rp.digest(rows),
                    "expected_rows": 48,
                    "coverage": "complete",
                    "missing": {"bz": 0, "speed": 0, "dst": 0},
                }
            )
        it = iter(receipts)
        out = compare(
            ex.execute(plan(*selections), lambda _: next(it)), ["train"], ["test"], 1
        )
        model = out["models"]["0"]["one"]
        self.assertEqual(model["config"], ["one", 4])
        self.assertAlmostEqual(model["fit"]["gains"][0], 3.0)
        self.assertAlmostEqual(model["fit"]["intercept"], 10.0)
        self.assertLess(model["holdout"]["rmse"], 1e-10)

    def test_empty_window_metrics_are_unknown_not_zero(self):
        self.assertEqual(metrics(np.array([])), {"n": 0, "rmse": None, "mae": None})

    def test_warmup_only_train_fragment_keeps_same_fits(self):
        first = compare(fixture(), ["train"], ["test"], 1)
        second = compare(
            split_train_fixture(cut=1), ["train-a", "train-b"], ["test"], 1
        )
        self.assertEqual(first["models"], second["models"])
