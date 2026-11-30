import copy
import unittest
from datetime import datetime, timedelta

from observatory_site.tests.test_research_plan import plan, selection
from scripts import research_execute as ex
from scripts import research_plan as rp
from scripts.relaxation_screen import screen


def fixture():
    selections = []
    receipts = []
    for name, date in (("train", "2024-01-01"), ("test", "2024-01-02")):
        s = selection(name, "nasa-omni-hourly")
        s.update(start=date + "T00:00:00Z", end=date + "T06:00:00Z")
        selections.append(s)
        start = datetime.fromisoformat(s["start"])
        rows = []
        for i in range(6):
            row = {
                "interval_start": (start + timedelta(hours=i)).isoformat(),
                "interval_end": (start + timedelta(hours=i + 1)).isoformat(),
                "bz": -5,
                "speed": 400,
                "dst": -10 - i,
            }
            if name == "test" and i == 2:
                row.update(speed=None, dst=-100)
            rows.append(row)
        receipts.append(
            {
                "source": "nasa-omni-hourly",
                "route": "remote-hapi",
                "window": {k: s[k] for k in ("start", "end")},
                "rows": rows,
                "slice_sha256": rp.digest(rows),
                "expected_rows": 6,
                "coverage": "partial" if name == "test" else "complete",
                "missing": {"bz": 0, "speed": int(name == "test"), "dst": 0},
            }
        )
    it = iter(receipts)
    return ex.execute(plan(*selections), lambda _: next(it))


def split_train_fixture(cut=4):
    original = fixture()
    train, holdout = original["plan"]["selections"]
    receipt = original["inputs"][0]["receipt"]
    first = {**train, "id": "train-a", "end": f"2024-01-01T{cut:02d}:00:00Z"}
    second = {**train, "id": "train-b", "start": first["end"]}

    def part(sel, rows):
        return {
            **receipt,
            "window": {k: sel[k] for k in ("start", "end")},
            "rows": rows,
            "slice_sha256": rp.digest(rows),
            "expected_rows": len(rows),
        }

    inputs = iter(
        [
            part(first, receipt["rows"][:cut]),
            part(second, receipt["rows"][cut:]),
            original["inputs"][1]["receipt"],
        ]
    )
    return ex.execute(plan(first, second, holdout), lambda _: next(inputs))


class RelaxationScreenTests(unittest.TestCase):
    def test_gap_resets_warmup_and_reports_lost_extreme(self):
        r = screen(fixture(), ["train"], ["test"], 1)
        self.assertEqual(r["status"], "INPUTS_REQUIRE_REVIEW")
        self.assertEqual(r["inference"], "NONE")
        self.assertEqual(r["windows"][0]["scored_rows"], 5)
        test = r["windows"][1]
        self.assertEqual(test["segment_lengths"], [2, 3])
        self.assertEqual(test["scored_rows"], 3)
        self.assertEqual(test["missing_rows"], 1)
        self.assertEqual(test["warmup_excluded"], 2)
        self.assertEqual(test["raw_dst_min"], -100)
        self.assertEqual(test["scored_dst_min"], -15)
        self.assertTrue(test["min_excluded"])

    def test_receipt_mutation_rejected(self):
        r = fixture()
        r["inputs"][1]["receipt"]["rows"][0]["dst"] = -999
        with self.assertRaises(ValueError):
            screen(r, ["train"], ["test"], 1)

    def test_split_must_be_disjoint_chronological_and_complete(self):
        for train, test in (
            (["test"], ["train"]),
            (["train"], ["train"]),
            (["train"], []),
        ):
            with self.subTest(train=train, test=test), self.assertRaises(ValueError):
                screen(fixture(), train, test, 1)

    def test_no_scored_holdout_is_insufficient(self):
        r = screen(fixture(), ["train"], ["test"], 3)
        self.assertEqual(r["status"], "INSUFFICIENT_INPUTS")
        self.assertEqual(r["windows"][1]["scored_rows"], 0)

    def test_failed_or_reordered_inputs_rejected(self):
        for change in ("failed", "reordered"):
            r = copy.deepcopy(fixture())
            if change == "failed":
                r["status"] = "READ_FAILED"
            else:
                r["inputs"].reverse()
            with self.assertRaises(ValueError):
                screen(r, ["train"], ["test"], 1)

    def test_adjacent_train_windows_share_warmup(self):
        r = screen(split_train_fixture(), ["train-a", "train-b"], ["test"], 3)
        self.assertEqual([w["scored_rows"] for w in r["windows"][:2]], [1, 2])
        self.assertEqual(r["windows"][1]["warmup_excluded"], 0)

    def test_warmup_continues_across_short_first_window(self):
        r = screen(split_train_fixture(), ["train-a", "train-b"], ["test"], 5)
        self.assertEqual([w["scored_rows"] for w in r["windows"][:2]], [0, 1])

    def test_adjacent_holdout_never_inherits_train_state(self):
        r = screen(split_train_fixture(), ["train-a"], ["train-b", "test"], 1)
        self.assertEqual([w["scored_rows"] for w in r["windows"][:2]], [3, 1])

    def test_warmup_only_fragment_does_not_invalidate_partition(self):
        r = screen(split_train_fixture(cut=1), ["train-a", "train-b"], ["test"], 1)
        self.assertEqual(r["status"], "INPUTS_REQUIRE_REVIEW")
        self.assertEqual([w["scored_rows"] for w in r["windows"][:2]], [0, 5])
