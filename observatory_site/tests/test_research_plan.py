import copy
import hashlib
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from scripts import research_plan as rp

START = "2023-02-10T00:00:00Z"
END = "2023-02-11T00:00:00Z"


def selection(name, source, options=None, start=START, end=END):
    return {
        "id": name,
        "source": source,
        "start": start,
        "end": end,
        "options": options or {},
    }


def plan(*selections):
    return {
        "schema_version": 1,
        "question": "Can the inputs support a comparison?",
        "hypothesis": "Frequency and magnetic context may covary.",
        "method": "Predeclared interval comparison; descriptive only.",
        "controls": ["Account for missingness and temporal support."],
        "stop_rule": "Stop if coverage or support is insufficient.",
        "selections": list(selections),
    }


class ResearchPlanTests(unittest.TestCase):
    def test_compiles_existing_routes_without_reading_or_claiming_availability(self):
        requests = (
            selection("omni", "nasa-omni-hourly", {"fields": ["dst", "bz"]}),
            selection("kp", "gfz-kp-ap"),
            selection("mag", "intermagnet-minute", {"station": "kak"}),
            selection("nck", "schumann-nck-frequency"),
            selection(
                "sierra",
                "schumann-sierra-nevada",
                {"sensor": 0},
                "2017-02-01T00:00:00Z",
                "2017-02-02T00:00:00Z",
            ),
            selection("lightning", "wglc-daily-density", {"bbox": [46, 48, 16, 18]}),
        )
        with patch(
            "urllib.request.OpenerDirector.open", side_effect=AssertionError("network")
        ):
            result = rp.compile_plan(plan(*requests))
        self.assertEqual(result["status"], "SELECTIONS_VALIDATED")
        self.assertEqual(result["availability"], "not_checked")
        self.assertEqual(result["inference"], "NONE")
        self.assertEqual(result["method_validation"], "not_checked")
        self.assertEqual(len(result["reads"]), 6)
        self.assertEqual(
            result["plan"]["selections"][0]["options"]["fields"], ["bz", "dst"]
        )
        self.assertEqual(
            result["plan"]["selections"][2]["options"]["quality"], "definitive"
        )
        self.assertEqual(
            result["reads"][2]["argv"],
            [
                "scripts/science_read.py",
                "intermagnet-minute",
                "--start",
                START,
                "--end",
                END,
                "--station",
                "kak",
                "--quality",
                "definitive",
            ],
        )
        self.assertEqual(result["reads"][4]["argv"][-2:], ["--sensor", "0"])
        self.assertEqual(
            result["reads"][5]["argv"][-5:], ["--bbox", "46.0", "48.0", "16.0", "18.0"]
        )
        self.assertIsNone(result["reads"][1]["max_transfer_bytes"])

    def test_normalized_plan_hash_binds_content_and_catalog(self):
        original = plan(selection("mag", "intermagnet-minute", {"station": "irt"}))
        result = rp.compile_plan(original)
        explicit = copy.deepcopy(original)
        explicit["selections"][0]["options"]["quality"] = "definitive"
        self.assertEqual(result, rp.compile_plan(explicit))
        self.assertEqual(
            result["plan_sha256"],
            hashlib.sha256(
                json.dumps(
                    result["plan"],
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=True,
                    allow_nan=False,
                ).encode()
            ).hexdigest(),
        )
        self.assertRegex(result["catalog_sha256"], r"^[0-9a-f]{64}$")
        explicit["hypothesis"] = "Different hypothesis."
        self.assertNotEqual(
            result["plan_sha256"], rp.compile_plan(explicit)["plan_sha256"]
        )

    def test_invalid_selections_fail_closed(self):
        cases = [
            selection(
                "x", "schumann-nck-frequency", start="2023-02-09T00:00:00Z", end=START
            ),
            selection(
                "x",
                "schumann-sierra-nevada",
                {"sensor": 0},
                "2017-03-01T00:00:00Z",
                "2017-03-02T00:00:00Z",
            ),
            selection("x", "unknown"),
            selection("x", "gfz-kp-ap", {"fields": ["dst"]}),
            selection("x", "nasa-omni-hourly", {"fields": ["dst", "dst"]}),
            selection("x", "nasa-omni-hourly", {"fields": "--help"}),
            selection("x", "intermagnet-minute"),
            selection(
                "x",
                "intermagnet-minute",
                {"station": "kak"},
                end="2023-02-12T00:00:00Z",
            ),
            selection(
                "x", "intermagnet-minute", {"station": "kak", "quality": "whatever"}
            ),
            selection("x", "schumann-nck-frequency", end="2023-02-22T00:00:00Z"),
            selection(
                "x",
                "schumann-sierra-nevada",
                {"sensor": False},
                "2017-02-01T00:00:00Z",
                "2017-02-02T00:00:00Z",
            ),
            selection(
                "x",
                "schumann-sierra-nevada",
                {"sensor": 0},
                "2017-01-31T00:00:00Z",
                "2017-02-02T00:00:00Z",
            ),
            selection("x", "wglc-daily-density", {"bbox": [0, 11, 0, 1]}),
            selection("x", "wglc-daily-density", {"bbox": [0, 0.1, 0, 0.1]}),
            selection("x", "wglc-daily-density", {"bbox": [0, 1, 0, float("nan")]}),
            selection(
                "x",
                "wglc-daily-density",
                {"bbox": [0, 1, 0, 1]},
                "2023-02-10T01:00:00Z",
            ),
        ]
        for request in cases:
            with self.subTest(request=request), self.assertRaises(ValueError):
                rp.compile_plan(plan(request))

    def test_rejects_unbounded_or_ambiguous_plan_structure(self):
        valid = selection("x", "gfz-kp-ap")
        for candidate in [
            plan(),
            plan(valid, valid),
            plan(*[selection(str(i), "gfz-kp-ap") for i in range(17)]),
            {**plan(valid), "schema_version": True},
            {**plan(valid), "controls": []},
            {**plan(valid), "method": ""},
            {**plan(valid), "command": "anything"},
            plan({**valid, "url": "https://example.invalid"}),
        ]:
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                rp.compile_plan(candidate)

    def test_cli_rejects_duplicate_json_keys_and_oversize_with_no_success_stdout(self):
        valid = json.dumps(plan(selection("kp", "gfz-kp-ap"))).encode()
        for raw in [
            valid.replace(
                b'"schema_version": 1', b'"schema_version": 2, "schema_version": 1'
            ),
            valid.replace(
                b'"options": {}', b'"options": {"ignored": 1}, "options": {}'
            ),
            valid + b" " * (65537 - len(valid)),
            b'{"x":NaN}',
        ]:
            with self.subTest(length=len(raw)):
                r = subprocess.run(
                    [sys.executable, "scripts/research_plan.py"],
                    input=raw,
                    capture_output=True,
                )
                self.assertEqual(r.returncode, 2)
                self.assertEqual(r.stdout, b"")

    def test_cli_emits_same_receipt_as_library(self):
        value = plan(selection("kp", "gfz-kp-ap"))
        r = subprocess.run(
            [sys.executable, "-S", "scripts/research_plan.py"],
            input=json.dumps(value).encode(),
            capture_output=True,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), rp.compile_plan(value))

    def test_generated_argv_is_accepted_by_real_reader_parser(self):
        from contextlib import ExitStack, redirect_stdout
        import io

        from scripts import science_read as cli

        cases = [
            (selection("omni", "nasa-omni-hourly"), "read_omni"),
            (selection("kp", "gfz-kp-ap"), "read_gfz"),
            (
                selection("mag", "intermagnet-minute", {"station": "irt"}),
                "read_magnetic",
            ),
            (selection("nck", "schumann-nck-frequency"), "read_nck"),
            (
                selection(
                    "sierra",
                    "schumann-sierra-nevada",
                    {"sensor": 1},
                    "2017-02-01T00:00:00Z",
                    "2017-02-02T00:00:00Z",
                ),
                "read_sierra",
            ),
            (
                selection("wglc", "wglc-daily-density", {"bbox": [-5, -3, 25, 27]}),
                "read_wglc",
            ),
        ]
        compiled = rp.compile_plan(plan(*(request for request, _ in cases)))
        for (request, reader), read in zip(cases, compiled["reads"], strict=True):
            with self.subTest(source=request["source"]), ExitStack() as stack:
                calls = {
                    name: stack.enter_context(
                        patch.object(
                            cli, name, side_effect=AssertionError("unexpected read")
                        )
                    )
                    for _, name in cases
                }
                calls[reader].side_effect = None
                calls[reader].return_value = {
                    "source": request["source"],
                    "rows": [],
                    "coverage": "partial",
                }
                stack.enter_context(patch("sys.argv", read["argv"]))
                out = stack.enter_context(redirect_stdout(io.StringIO()))
                cli.main()
                calls[reader].assert_called_once()
                self.assertEqual(
                    json.loads(out.getvalue())["source"], request["source"]
                )
                for name, call in calls.items():
                    if name != reader:
                        call.assert_not_called()

    def test_receipt_does_not_alias_callers_mutable_controls(self):
        value = plan(selection("mag", "intermagnet-minute", {"station": "irt"}))
        receipt = rp.compile_plan(value)
        original = copy.deepcopy(receipt)
        value["controls"].append("Changed after compilation.")
        value["selections"][0]["options"]["station"] = "had"
        self.assertEqual(receipt, original)
        self.assertEqual(receipt["plan_sha256"], rp.digest(receipt["plan"]))
