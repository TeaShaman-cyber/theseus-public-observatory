"""Offline CLI contract tests: real argument parsing, mocked remote boundary."""

import hashlib
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from unittest.mock import patch

from scripts import science_read as cli

START = "2023-02-10T00:00:00Z"
END = "2023-02-11T00:00:00Z"


class CliTests(unittest.TestCase):
    def test_routes_preserve_arguments_and_selection_digest(self):
        w = cli.Window(START, END)
        cases = [
            ("nasa-omni-hourly", [], "read_omni", (w, list(cli.FIELDS))),
            ("nasa-omni-hourly", ["--fields", "dst"], "read_omni", (w, ["dst"])),
            ("gfz-kp-ap", [], "read_gfz", (w,)),
            (
                "intermagnet-minute",
                ["--station", "irt"],
                "read_magnetic",
                (w.begin, w.stop, "irt", "definitive"),
            ),
            (
                "intermagnet-minute",
                ["--station", "kak", "--quality", "best-avail"],
                "read_magnetic",
                (w.begin, w.stop, "kak", "best-avail"),
            ),
            ("schumann-nck-frequency", [], "read_nck", (w.begin, w.stop)),
            (
                "schumann-sierra-nevada",
                ["--sensor", "0"],
                "read_sierra",
                (w.begin, w.stop, 0),
            ),
            (
                "wglc-daily-density",
                ["--bbox", "46", "48", "16", "18"],
                "read_wglc",
                (cli.Selection(date(2023, 2, 10), date(2023, 2, 11), 46, 48, 16, 18),),
            ),
        ]
        for source, options, reader, expected in cases:
            rows = [{"value": 0}, {"value": None}]
            receipt = {"source": source, "rows": rows, "coverage": "partial"}
            out = io.StringIO()
            with (
                self.subTest(source=source, options=options),
                patch.object(cli, reader, return_value=receipt) as call,
                patch(
                    "sys.argv",
                    [
                        "science_read.py",
                        source,
                        "--start",
                        START,
                        "--end",
                        END,
                        *options,
                    ],
                ),
                redirect_stdout(out),
            ):
                cli.main()
                call.assert_called_once_with(*expected)
                result = json.loads(out.getvalue())
                self.assertEqual(result["window"], {"start": START, "end": END})
                self.assertEqual(result["rows"], rows)
                self.assertEqual(result["coverage"], "partial")
                self.assertEqual(
                    result["slice_sha256"],
                    hashlib.sha256(b'[{"value":0},{"value":null}]').hexdigest(),
                )

    def test_invalid_options_fail_before_remote_access(self):
        cases = [
            ("wglc-daily-density", [], START),
            ("gfz-kp-ap", ["--bbox", "46", "48", "16", "18"], START),
            ("schumann-sierra-nevada", [], START),
            ("gfz-kp-ap", ["--sensor", "0"], START),
            ("gfz-kp-ap", ["--fields", "dst"], START),
            ("intermagnet-minute", [], START),
            ("gfz-kp-ap", ["--station", "irt"], START),
            ("gfz-kp-ap", ["--quality", "definitive"], START),
            (
                "wglc-daily-density",
                ["--bbox", "46", "48", "16", "18"],
                "2023-02-10T01:00:00Z",
            ),
        ]
        for source, options, start in cases:
            with (
                self.subTest(source=source, options=options),
                patch(
                    "sys.argv",
                    [
                        "science_read.py",
                        source,
                        "--start",
                        start,
                        "--end",
                        END,
                        *options,
                    ],
                ),
                patch(
                    "urllib.request.OpenerDirector.open",
                    side_effect=AssertionError("network called"),
                ),
                redirect_stderr(io.StringIO()),
                redirect_stdout(io.StringIO()) as out,
            ):
                with self.assertRaises(SystemExit) as e:
                    cli.main()
                self.assertEqual(e.exception.code, 2)
                self.assertEqual(out.getvalue(), "")

    def test_transport_error_does_not_emit_success_or_fallback(self):
        with (
            patch(
                "sys.argv",
                ["science_read.py", "nasa-omni-hourly", "--start", START, "--end", END],
            ),
            patch.object(cli, "read_omni", side_effect=TimeoutError("upstream")),
            patch.object(cli, "read_gfz") as fallback,
            redirect_stdout(io.StringIO()) as out,
        ):
            with self.assertRaises(TimeoutError):
                cli.main()
            fallback.assert_not_called()
            self.assertEqual(out.getvalue(), "")

    def test_invalid_window_rejected(self):
        with (
            patch(
                "sys.argv",
                ["science_read.py", "gfz-kp-ap", "--start", END, "--end", START],
            ),
            patch.object(cli, "read_gfz") as reader,
        ):
            with self.assertRaises(ValueError):
                cli.main()
            reader.assert_not_called()


class DiscoveryTests(unittest.TestCase):
    def invoke(self, *args):
        with (
            patch("sys.argv", ["science_read.py", *args]),
            patch(
                "urllib.request.OpenerDirector.open",
                side_effect=AssertionError("network called"),
            ),
            patch.object(cli, "read_gfz", side_effect=AssertionError("storage called")),
            redirect_stdout(io.StringIO()) as out,
        ):
            cli.main()
        return json.loads(out.getvalue())

    def test_catalog_describes_exactly_existing_reader_routes_without_network(self):
        result = self.invoke("--catalog")
        self.assertEqual(result["schema_version"], 1)
        self.assertEqual(result["availability"], "not_checked")
        entries = {s["id"]: s for s in result["sources"]}
        self.assertEqual(len(result["sources"]), 6)
        self.assertEqual(
            set(entries),
            {
                "nasa-omni-hourly",
                "gfz-kp-ap",
                "intermagnet-minute",
                "schumann-nck-frequency",
                "schumann-sierra-nevada",
                "wglc-daily-density",
            },
        )
        for source, entry in entries.items():
            with self.subTest(source=source):
                self.assertEqual(entry["coverage"], "unknown")
                self.assertEqual(self.invoke("--describe", source)["source"], entry)
                self.assertTrue(entry["fields"])
                self.assertTrue(entry["time_semantics"])
                self.assertTrue(entry["access"])
                self.assertTrue(entry["redistribution"])

    def test_catalog_preserves_constraints_and_scientific_distinctions(self):
        entries = {s["id"]: s for s in self.invoke("--catalog")["sources"]}
        omni = entries["nasa-omni-hourly"]
        self.assertEqual(omni["fields"], {k: v[2] for k, v in cli.FIELDS.items()})
        self.assertEqual(omni["max_window_hours"], 31 * 24)
        self.assertEqual(omni["max_response_bytes"], cli.MAX_BYTES)
        gfz = entries["gfz-kp-ap"]
        self.assertEqual(gfz["quality"], ["definitive"])
        self.assertIsNone(gfz["max_transfer_bytes"])
        self.assertEqual(gfz["access"], "authorized-private-storage")
        mag = entries["intermagnet-minute"]
        self.assertEqual(mag["max_window_hours"], 24)
        self.assertEqual(mag["options"]["station"]["choices"], list(cli.STATIONS))
        self.assertEqual(mag["options"]["quality"]["default"], "definitive")
        nck = entries["schumann-nck-frequency"]
        self.assertEqual(
            nck["archive_bounds"], {"start": START, "end": "2023-02-21T00:00:00Z"}
        )
        sierra = entries["schumann-sierra-nevada"]
        self.assertTrue(sierra["single_calendar_month"])
        self.assertEqual(sierra["options"]["sensor"]["choices"], [0, 1])
        self.assertIsNone(sierra["fields"]["peak1"])
        wglc = entries["wglc-daily-density"]
        self.assertEqual(wglc["boundary_alignment"], "UTC-day")
        self.assertEqual(wglc["options"]["bbox"]["max_span_degrees"], 10)
        self.assertIn("internal", wglc["redistribution"])

    def test_discovery_rejects_mixed_read_arguments_and_unknown_source(self):
        for args in [
            ["--catalog", "--describe", "gfz-kp-ap"],
            ["--catalog", "gfz-kp-ap"],
            ["--catalog", "--start", START],
            ["--describe", "gfz-kp-ap", "--station", "irt"],
            ["--describe", "unknown"],
            ["gfz-kp-ap"],
        ]:
            with self.subTest(args=args), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    self.invoke(*args)
                self.assertEqual(error.exception.code, 2)

    def test_new_catalog_entry_cannot_silently_fall_back_to_gfz(self):
        original = cli.source_capabilities.catalog

        def expanded(*args):
            return {**original(*args), "unimplemented": {"id": "unimplemented"}}

        with (
            patch.object(cli.source_capabilities, "catalog", side_effect=expanded),
            redirect_stderr(io.StringIO()),
        ):
            with self.assertRaises(SystemExit) as error:
                self.invoke("unimplemented", "--start", START, "--end", END)
            self.assertEqual(error.exception.code, 2)
