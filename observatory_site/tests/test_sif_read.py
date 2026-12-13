import unittest
from datetime import date

from scripts.sif_read import days, summarize_cells, compare_cells


class SifReadTests(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(
            days(date(2026, 12, 7), date(2026, 12, 9)),
            [date(2026, 12, 7), date(2026, 12, 8)],
        )
        with self.assertRaises(ValueError):
            days(date(2026, 12, 1), date(2026, 12, 10))

    def test_missing_is_not_zero_and_negative_is_allowed(self):
        self.assertEqual(
            summarize_cells({}, 4),
            {
                "valid_cells": 0,
                "total_cells": 4,
                "median_sif": None,
                "median_uncertainty": None,
            },
        )
        result = summarize_cells({1: (-0.2, 0.3), 2: (0.0, 0.1)}, 4)
        self.assertAlmostEqual(result["median_sif"], -0.1)
        self.assertEqual(result["valid_cells"], 2)

    def test_matched_changes_not_difference_of_unmatched_medians(self):
        before = {1: (1.0, 0.2), 2: (5.0, 0.2), 3: (100.0, 0.2)}
        after = {1: (2.0, 0.2), 2: (4.0, 0.2), 4: (0.0, 0.2)}
        self.assertEqual(
            compare_cells(before, after, min_cells=2),
            {"matched_cells": 2, "median_delta": 0.0},
        )
        self.assertEqual(
            compare_cells(before, after, min_cells=3),
            {"matched_cells": 2, "median_delta": None},
        )
        self.assertEqual(
            compare_cells({}, after), {"matched_cells": 0, "median_delta": None}
        )
