import copy
import unittest
from unittest.mock import Mock, patch

from scripts import research_execute as executor
from scripts.research_plan import compile_plan, digest
from observatory_site.tests.test_research_plan import plan, selection, START, END


def fixture(source="nasa-omni-hourly", coverage="partial"):
    rows = [
        {
            "interval_start": START,
            "interval_end": "2023-02-10T01:00:00Z",
            "bz": 0,
            "speed": None,
            "dst": 1,
        }
    ]
    return {
        "source": source,
        "route": "remote-hapi",
        "window": {"start": START, "end": END},
        "rows": rows,
        "slice_sha256": digest(rows),
        "coverage": coverage,
        "expected_rows": 24,
        "missing": {"bz": 23, "speed": 24, "dst": 23},
    }


class ExecutorTests(unittest.TestCase):
    def test_partial_and_unknown_coverage_are_retained_not_inferred(self):
        value = plan(selection("omni", "nasa-omni-hourly"))
        data = fixture()
        reader = Mock(return_value=data)
        result = executor.execute(value, reader)
        self.assertEqual(result["status"], "INPUTS_REQUIRE_REVIEW")
        self.assertEqual(result["inference"], "NONE")
        self.assertEqual(result["plan_sha256"], compile_plan(value)["plan_sha256"])
        self.assertEqual(result["inputs"][0]["receipt"], data)
        self.assertEqual(result["inputs"][0]["receipt_sha256"], digest(data))
        self.assertEqual(result["inputs"][0]["coverage"], "partial")
        reader.assert_called_once_with(compile_plan(value)["reads"][0]["argv"])
        data["rows"][0]["bz"] = 999
        self.assertEqual(result["inputs"][0]["receipt"]["rows"][0]["bz"], 0)

    def test_bad_receipt_stops_remaining_reads_and_preserves_prior_receipt(self):
        value = plan(*(selection(str(i), "nasa-omni-hourly") for i in range(3)))
        good = fixture()
        bad = copy.deepcopy(good)
        bad["rows"][0]["bz"] = 7
        reader = Mock(side_effect=[good, bad, good])
        result = executor.execute(value, reader)
        self.assertEqual(result["status"], "READ_FAILED")
        self.assertEqual(
            [r["state"] for r in result["inputs"]],
            ["received", "invalid_receipt", "not_run"],
        )
        self.assertEqual(reader.call_count, 2)
        self.assertEqual(result["inputs"][0]["receipt_sha256"], digest(good))
        self.assertNotIn("receipt", result["inputs"][1])
        self.assertNotIn("receipt", result["inputs"][2])

    def test_transport_failure_has_no_measurement_and_no_retry(self):
        value = plan(
            selection("a", "nasa-omni-hourly"), selection("b", "nasa-omni-hourly")
        )
        reader = Mock(side_effect=TimeoutError("private failure text"))
        result = executor.execute(value, reader)
        self.assertEqual(result["status"], "READ_FAILED")
        self.assertEqual(
            [r["state"] for r in result["inputs"]], ["read_failed", "not_run"]
        )
        self.assertEqual(reader.call_count, 1)
        self.assertNotIn("private failure text", str(result))

    def test_mismatched_identity_window_and_coverage_rejected(self):
        value = plan(selection("omni", "nasa-omni-hourly"))
        for change in [
            {"source": "gfz-kp-ap"},
            {"route": "remote-parquet"},
            {"window": {"start": END, "end": END}},
            {"coverage": "available"},
            {"rows": {}},
            {"missing": {"bz": -1}},
            {"coverage": "complete"},
        ]:
            with self.subTest(change=change):
                result = executor.execute(
                    value, Mock(return_value={**fixture(), **change})
                )
                self.assertEqual(result["inputs"][0]["state"], "invalid_receipt")

    def test_bad_plan_does_not_call_reader(self):
        reader = Mock()
        with self.assertRaises(ValueError):
            executor.execute(plan(selection("x", "unknown")), reader)
        reader.assert_not_called()

    def test_selected_station_quality_and_sensor_must_match(self):
        value = plan(selection("mag", "intermagnet-minute", {"station": "irt"}))
        data = fixture("intermagnet-minute")
        data.update(station="had", quality="definitive")
        result = executor.execute(value, Mock(return_value=data))
        self.assertEqual(result["inputs"][0]["state"], "invalid_receipt")

    def test_wrong_field_or_time_with_valid_digest_is_rejected(self):
        value = plan(selection("omni", "nasa-omni-hourly", {"fields": ["dst"]}))
        data = fixture()
        self.assertEqual(
            executor.execute(value, Mock(return_value=data))["inputs"][0]["state"],
            "invalid_receipt",
        )
        value = plan(selection("omni", "nasa-omni-hourly"))
        data["rows"][0]["interval_start"] = END
        data["rows"][0]["interval_end"] = "2023-02-11T01:00:00Z"
        data["slice_sha256"] = digest(data["rows"])
        self.assertEqual(
            executor.execute(value, Mock(return_value=data))["inputs"][0]["state"],
            "invalid_receipt",
        )

    def test_complete_claim_must_match_rows_and_missing_counts(self):
        value = plan(selection("omni", "nasa-omni-hourly"))
        data = fixture("nasa-omni-hourly", "complete")
        data["missing"] = {"bz": 0, "speed": 0, "dst": 0}
        self.assertEqual(
            executor.execute(value, Mock(return_value=data))["inputs"][0]["state"],
            "invalid_receipt",
        )

    def test_real_cli_adapter_preserves_reader_boundary_and_digest(self):
        from scripts import science_read as cli

        value = plan(selection("omni", "nasa-omni-hourly"))
        data = fixture()
        data.pop("window")
        data.pop("slice_sha256")
        with patch.object(cli, "read_omni", return_value=data) as read:
            result = executor.execute(value, executor.read_from_science_cli)
        read.assert_called_once_with(cli.Window(START, END), list(cli.FIELDS))
        self.assertEqual(result["inputs"][0]["state"], "received")
        self.assertEqual(
            result["inputs"][0]["receipt"]["slice_sha256"], digest(data["rows"])
        )

    def test_wglc_bbox_must_match_selected_cells(self):
        value = plan(selection("w", "wglc-daily-density", {"bbox": [46, 48, 16, 18]}))
        rows = [
            {
                "interval_start": START,
                "interval_end": END,
                "latitude": 40.25,
                "longitude": 16.25,
                "density": 0,
            }
        ]
        data = {
            "source": "wglc-daily-density",
            "route": "remote-hdf5-range",
            "window": {"start": START, "end": END},
            "rows": rows,
            "slice_sha256": digest(rows),
            "coverage": "partial",
            "expected_rows": 16,
            "missing": {"density": 15},
        }
        self.assertEqual(
            executor.execute(value, Mock(return_value=data))["inputs"][0]["state"],
            "invalid_receipt",
        )

    def test_complete_receipt_cannot_invent_smaller_grid(self):
        value = plan(selection("omni", "nasa-omni-hourly"))
        data = fixture()
        data["rows"][0]["speed"] = 1
        data.update(
            expected_rows=1,
            missing={"bz": 0, "speed": 0, "dst": 0},
            coverage="complete",
        )
        data["slice_sha256"] = digest(data["rows"])
        self.assertEqual(
            executor.execute(value, Mock(return_value=data))["inputs"][0]["state"],
            "invalid_receipt",
        )

    def test_duplicate_temporal_identity_is_not_another_measurement(self):
        value = plan(selection("omni", "nasa-omni-hourly"))
        data = fixture()
        data["rows"].append(copy.deepcopy(data["rows"][0]))
        data["missing"] = {"bz": 22, "speed": 24, "dst": 22}
        data["slice_sha256"] = digest(data["rows"])
        self.assertEqual(
            executor.execute(value, Mock(return_value=data))["inputs"][0]["state"],
            "invalid_receipt",
        )

    def test_all_six_routes_accept_synthetic_reader_receipts_without_network(self):
        from scripts import science_read as cli

        requests = [
            selection("omni", "nasa-omni-hourly"),
            selection("kp", "gfz-kp-ap"),
            selection("mag", "intermagnet-minute", {"station": "irt"}),
            selection("nck", "schumann-nck-frequency"),
            selection(
                "sierra",
                "schumann-sierra-nevada",
                {"sensor": 0},
                "2017-02-01T00:00:00Z",
                "2017-02-02T00:00:00Z",
            ),
            selection("lightning", "wglc-daily-density", {"bbox": [46, 48, 16, 18]}),
        ]
        partial = [
            ("read_omni", fixture()),
            (
                "read_gfz",
                {
                    "route": "remote-parquet",
                    "rows": [
                        {
                            "interval_start": START,
                            "interval_end": "2023-02-10T03:00:00Z",
                            "kp": 0,
                            "ap": 0,
                            "source_line": 1,
                        }
                    ],
                    "expected_rows": 8,
                    "missing": {"kp": 7, "ap": 7},
                },
            ),
            (
                "read_magnetic",
                {
                    "route": "remote-hapi",
                    "station": "irt",
                    "quality": "definitive",
                    "rows": [
                        {
                            "interval_start": START,
                            "interval_end": "2023-02-10T00:01:00Z",
                            "x": 1,
                            "y": 2,
                            "z": 3,
                            "f": 4,
                        }
                    ],
                    "expected_rows": 1440,
                    "missing": dict.fromkeys(("x", "y", "z", "f"), 1439),
                },
            ),
            (
                "read_nck",
                {
                    "route": "remote-versioned-text",
                    "rows": [
                        {"sample_at": START, "f1_hz": 7.9, "f2_hz": 14, "f3_hz": 20}
                    ],
                    "expected_rows": 48,
                    "missing": dict.fromkeys(("f1_hz", "f2_hz", "f3_hz"), 47),
                },
            ),
            (
                "read_sierra",
                {
                    "route": "remote-zip-member",
                    "sensor": 0,
                    "coverage": "unknown",
                    "rows": [
                        {
                            "sample_at": "2017-02-01T02:24:21.355000Z",
                            "f1_hz": 8,
                            "f2_hz": 14,
                            "f3_hz": 20,
                            "peak1": 1,
                            "peak2": 2,
                            "peak3": 3,
                            "saturation_pct": 0,
                            "fit_chi2": 1,
                        }
                    ],
                    "missing": dict.fromkeys(("f1_hz", "f2_hz", "f3_hz"), 0),
                },
            ),
            (
                "read_wglc",
                {
                    "route": "remote-hdf5-range",
                    "rows": [
                        {
                            "interval_start": START,
                            "interval_end": END,
                            "latitude": 46.25,
                            "longitude": 16.25,
                            "density": 0,
                        }
                    ],
                    "expected_rows": 16,
                    "missing": {"density": 15},
                },
            ),
        ]
        for request, (reader_name, data) in zip(requests, partial, strict=True):
            receipt = {
                **data,
                "source": request["source"],
                "coverage": data.get("coverage", "partial"),
            }
            receipt.pop("window", None)
            receipt.pop("slice_sha256", None)
            with (
                self.subTest(source=request["source"]),
                patch.object(cli, reader_name, return_value=receipt) as read,
            ):
                result = executor.execute(plan(request), executor.read_from_science_cli)
                read.assert_called_once()
                self.assertEqual(result["status"], "INPUTS_REQUIRE_REVIEW")
                self.assertEqual(result["inputs"][0]["coverage"], receipt["coverage"])
                self.assertEqual(
                    result["inputs"][0]["receipt"]["rows"], receipt["rows"]
                )

    def test_non_numeric_measurement_with_valid_digest_is_rejected(self):
        value = plan(selection("omni", "nasa-omni-hourly"))
        for invalid in (True, "0", {}):
            data = fixture()
            data["rows"][0]["bz"] = invalid
            data["slice_sha256"] = digest(data["rows"])
            with self.subTest(invalid=invalid):
                self.assertEqual(
                    executor.execute(value, Mock(return_value=data))["inputs"][0][
                        "state"
                    ],
                    "invalid_receipt",
                )
