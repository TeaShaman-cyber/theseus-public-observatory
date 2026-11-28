import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import research_run as runner
from observatory_site.tests.test_research_plan import plan, selection


class RunTests(unittest.TestCase):
    def test_budget_admission_reserves_all_reads_before_execution(self):
        from scripts.research_plan import compile_plan

        compiled = compile_plan(
            plan(
                selection("a", "nasa-omni-hourly"),
                selection("b", "schumann-nck-frequency"),
            )
        )
        budget = runner.reserve(compiled)
        self.assertEqual(budget["logical_requests"], 4)
        self.assertEqual(budget["response_read_bytes"], 2097153 + 3 * 5663)
        with patch.object(runner, "MAX_READ_BYTES", 2097153):
            with self.assertRaises(ValueError):
                runner.reserve(compiled)
        with patch.object(runner, "MAX_REQUESTS", 3):
            with self.assertRaises(ValueError):
                runner.reserve(compiled)
        for source in ("gfz-kp-ap", "wglc-daily-density", "schumann-sierra-nevada"):
            with self.subTest(source=source), self.assertRaises(ValueError):
                runner.reserve(
                    {"reads": [{"argv": ["scripts/science_read.py", source]}]}
                )

    def test_pinned_run_uses_committed_fixture_not_dirty_checkout(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)

            def git(*args):
                return subprocess.check_output(["git", "-C", str(root), *args])

            git("init", "-q")
            repo = Path(__file__).resolve().parents[2]
            for rel in runner.RUN_PATHS:
                target = root / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(repo / rel, target)
            counter = root / "calls"
            # Deliberately synthetic trusted test revision. No provider I/O.
            path = root / "scripts/science_read.py"
            with path.open("a") as f:
                f.write(
                    "\ndef run(argv=None):\n"
                    "    import hashlib, json\n"
                    f"    with open({str(counter)!r}, 'a') as log: log.write(argv[0] + '\\n')\n"
                    "    if argv[0] != 'nasa-omni-hourly': raise TimeoutError('synthetic failure')\n"
                    "    rows = [{'interval_start':'2023-02-10T00:00:00Z','interval_end':'2023-02-10T01:00:00Z','bz':0,'speed':None,'dst':1}]\n"
                    "    return dict(source=argv[0],route='remote-hapi',window={'start':argv[2],'end':argv[4]},rows=rows,slice_sha256=hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()).hexdigest(),coverage='partial',expected_rows=24,missing={'bz':23,'speed':24,'dst':23})\n"
                )
            git("add", ".")
            git(
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "-qm",
                "synthetic",
            )
            rev = git("rev-parse", "HEAD").decode().strip()
            path.write_text("raise RuntimeError('dirty')\n")
            value = plan(
                selection("a", "nasa-omni-hourly"),
                selection("b", "schumann-nck-frequency"),
                selection("c", "nasa-omni-hourly"),
            )
            result = runner.run_bytes(root, rev, json.dumps(value).encode())
            self.assertEqual(result["source"]["commit"], rev)
            self.assertEqual(result["result"]["status"], "READ_FAILED")
            self.assertEqual(
                [i["state"] for i in result["result"]["inputs"]],
                ["received", "read_failed", "not_run"],
            )
            self.assertEqual(
                result["result"]["inputs"][0]["receipt"]["rows"][0]["bz"], 0
            )
            self.assertEqual(result["result_sha256"], runner.digest(result["result"]))
            self.assertEqual(result["runtime_attestation"], "not_established")
            blocked = runner.run_bytes(
                root, rev, json.dumps(plan(selection("x", "gfz-kp-ap"))).encode()
            )
            self.assertEqual(blocked["result"]["status"], "BUDGET_REJECTED")
            self.assertEqual(blocked["result"]["inputs"], [])
            # Simulate the older reviewed two-argument runner and 14-file bundle.
            old_runner = root / "scripts/research_run.py"
            with old_runner.open("a") as f:
                f.write(
                    "\n_original_worker=worker\ndef worker(raw, expected_limits): return _original_worker(raw, expected_limits)\n"
                )
            git("rm", "-q", "scripts/research_journal.py")
            git("add", "scripts/research_run.py")
            git(
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "-qm",
                "legacy fixture",
            )
            old_rev = git("rev-parse", "HEAD").decode().strip()
            # Use actual old runner source from the test checkout's first parent
            # semantics: no journal imports needed in the transient mode.
            legacy = runner.run_bytes(root, old_rev, json.dumps(value).encode())
            self.assertEqual(legacy["result"]["status"], "READ_FAILED")
            counter.unlink()
            checkpoint = root / "checkpoint"
            first = runner.run_bytes(
                root, rev, json.dumps(value).encode(), journal_path=checkpoint
            )
            self.assertEqual(first["result"]["status"], "READ_FAILED")
            self.assertEqual(first["result"]["source_sha256"], first["source_sha256"])
            self.assertEqual(
                counter.read_text().splitlines(),
                ["nasa-omni-hourly", "schumann-nck-frequency"],
            )
            resumed = runner.run_bytes(
                root,
                rev,
                json.dumps(value).encode(),
                journal_path=checkpoint,
                resume=True,
            )
            self.assertEqual(resumed, first)
            self.assertEqual(
                counter.read_text().splitlines(),
                ["nasa-omni-hourly", "schumann-nck-frequency"],
            )
            with self.assertRaises(subprocess.CalledProcessError):
                runner.run_bytes(
                    root, rev, json.dumps(value).encode(), journal_path=checkpoint
                )
            with self.assertRaises(subprocess.CalledProcessError):
                runner.run_bytes(
                    root,
                    rev,
                    json.dumps({**value, "hypothesis": "changed"}).encode(),
                    journal_path=checkpoint,
                    resume=True,
                )
            self.assertEqual(
                counter.read_text().splitlines(),
                ["nasa-omni-hourly", "schumann-nck-frequency"],
            )

    def test_child_timeout_and_output_cap(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(subprocess.TimeoutExpired):
                runner.child(Path(temp), "import time; time.sleep(5)", b"", 0.1, 1024)
            with self.assertRaises((ValueError, subprocess.CalledProcessError)):
                runner.child(Path(temp), "print('x'*100000)", b"", 5, 1024)

    def test_budget_rejection_never_calls_executor(self):
        value = plan(selection("x", "gfz-kp-ap"))
        with patch.object(
            runner.executor,
            "execute",
            side_effect=AssertionError("unexpected execution"),
        ):
            result = runner.worker(json.dumps(value).encode(), runner.limits())
        self.assertEqual(result["status"], "BUDGET_REJECTED")
        self.assertEqual(result["inputs"], [])

    def test_worker_rejects_launcher_limit_mismatch_before_execution(self):
        value = plan(selection("x", "nasa-omni-hourly"))
        with patch.object(
            runner.executor,
            "execute",
            side_effect=AssertionError("unexpected execution"),
        ):
            with self.assertRaisesRegex(ValueError, "limit contract"):
                runner.worker(
                    json.dumps(value).encode(),
                    {**runner.limits(), "logical_requests": 1},
                )

    def test_expired_inflight_receipt_is_not_accepted(self):
        from scripts import research_journal as journal
        from observatory_site.tests.test_research_execute import fixture

        with tempfile.TemporaryDirectory() as temp:
            checkpoint = {
                "path": str(Path(temp) / "run"),
                "resume": False,
                "source_sha256": "a" * 64,
            }
            value = plan(selection("a", "nasa-omni-hourly"))
            now = [0]

            def fake_child(*args, **kwargs):
                now[0] = 121_000_000_000
                return fixture()

            with (
                patch.object(
                    journal, "boot_clock", side_effect=lambda: ("boot-a", now[0])
                ),
                patch.object(runner, "child", side_effect=fake_child),
            ):
                result = runner.worker(
                    json.dumps(value).encode(), runner.limits(), checkpoint
                )
            self.assertEqual(result["status"], "READ_FAILED")
            self.assertEqual(result["inputs"][0]["state"], "read_failed")
