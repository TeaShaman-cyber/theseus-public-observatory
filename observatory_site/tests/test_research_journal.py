import copy
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock

from scripts import research_journal as journal
from scripts.research_plan import compile_plan, digest
from observatory_site.tests.test_research_execute import fixture
from observatory_site.tests.test_research_plan import plan, selection


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "run"
        self.value = plan(*(selection(x, "nasa-omni-hourly") for x in ("a", "b", "c")))
        self.compiled = compile_plan(self.value)
        self.identity = {
            "plan_sha256": self.compiled["plan_sha256"],
            "catalog_sha256": self.compiled["catalog_sha256"],
            "source_sha256": "a" * 64,
        }

    def test_completed_selection_survives_reopen_and_is_not_read_again(self):
        with journal.Journal.create(self.path, self.identity, ["a", "b", "c"]) as store:
            store.start("a")
            receipt = fixture()
            store.finish(
                "a",
                {
                    "id": "a",
                    "state": "received",
                    "receipt": receipt,
                    "receipt_sha256": digest(receipt),
                    "coverage": "partial",
                },
            )
        reader = Mock(return_value=fixture())
        with journal.Journal.open(self.path, self.identity, ["a", "b", "c"]) as store:
            result = journal.execute(self.value, reader, store)
        self.assertEqual(reader.call_count, 2)
        self.assertEqual([x["state"] for x in result["inputs"]], ["received"] * 3)
        self.assertEqual(result["status"], "INPUTS_REQUIRE_REVIEW")
        reader.reset_mock()
        with journal.Journal.open(self.path, self.identity, ["a", "b", "c"]) as store:
            self.assertEqual(journal.execute(self.value, reader, store), result)
        reader.assert_not_called()

    def test_process_exit_after_start_is_ambiguous_and_never_replayed(self):
        with journal.Journal.create(self.path, self.identity, ["a", "b", "c"]):
            pass
        code = (
            "from scripts.research_journal import Journal; import os,sys,json;"
            "j=Journal.open(sys.argv[1],json.loads(sys.argv[2]),['a','b','c']);"
            "j.start('a'); os._exit(91)"
        )
        import json

        r = subprocess.run(
            [sys.executable, "-c", code, str(self.path), json.dumps(self.identity)]
        )
        self.assertEqual(r.returncode, 91)
        reader = Mock()
        with journal.Journal.open(self.path, self.identity, ["a", "b", "c"]) as store:
            result = journal.execute(self.value, reader, store)
        reader.assert_not_called()
        self.assertEqual(result["status"], "INTERRUPTED_UNKNOWN")
        self.assertEqual(
            [x["state"] for x in result["inputs"]],
            ["started_unknown", "not_run", "not_run"],
        )

    def test_failure_is_terminal_and_previous_result_preserved(self):
        with journal.Journal.create(self.path, self.identity, ["a", "b", "c"]) as store:
            result = journal.execute(
                self.value, Mock(side_effect=[fixture(), TimeoutError()]), store
            )
        self.assertEqual(result["status"], "READ_FAILED")
        reader = Mock()
        with journal.Journal.open(self.path, self.identity, ["a", "b", "c"]) as store:
            self.assertEqual(journal.execute(self.value, reader, store), result)
        reader.assert_not_called()

    def test_identity_order_exclusive_lock_and_no_clobber(self):
        with journal.Journal.create(self.path, self.identity, ["a", "b", "c"]) as store:
            self.assertEqual(os.stat(self.path).st_mode & 0o777, 0o700)
            with self.assertRaises(FileExistsError):
                journal.Journal.create(self.path, self.identity, ["a", "b", "c"])
            with self.assertRaises(BlockingIOError):
                journal.Journal.open(self.path, self.identity, ["a", "b", "c"])
            with self.assertRaises(ValueError):
                store.start("b")
        with self.assertRaises(ValueError):
            journal.Journal.open(
                self.path, {**self.identity, "source_sha256": "b" * 64}, ["a", "b", "c"]
            )
        with self.assertRaises(ValueError):
            journal.Journal.open(self.path, self.identity, ["b", "a", "c"])

    def test_tampered_receipt_rejected_before_new_read(self):
        with journal.Journal.create(self.path, self.identity, ["a", "b", "c"]) as store:
            store.start("a")
            data = fixture()
            bad = copy.deepcopy(data)
            bad["rows"][0]["bz"] = 42
            store.finish(
                "a",
                {
                    "id": "a",
                    "state": "received",
                    "receipt": bad,
                    "receipt_sha256": digest(data),
                    "coverage": "partial",
                },
            )
        reader = Mock()
        with journal.Journal.open(self.path, self.identity, ["a", "b", "c"]) as store:
            with self.assertRaises(ValueError):
                journal.execute(self.value, reader, store)
        reader.assert_not_called()

    def test_process_exit_after_committed_receipt_resumes_only_untouched(self):
        import json

        with journal.Journal.create(self.path, self.identity, ["a", "b", "c"]):
            pass
        code = (
            "from scripts.research_journal import Journal; import os,sys,json;"
            "j=Journal.open(sys.argv[1],json.loads(sys.argv[2]),['a','b','c']);"
            "j.start('a'); j.finish('a',json.loads(sys.argv[3])); os._exit(92)"
        )
        data = fixture()
        entry = {
            "id": "a",
            "state": "received",
            "receipt": data,
            "receipt_sha256": digest(data),
            "coverage": "partial",
        }
        r = subprocess.run(
            [
                sys.executable,
                "-c",
                code,
                str(self.path),
                json.dumps(self.identity),
                json.dumps(entry),
            ]
        )
        self.assertEqual(r.returncode, 92)
        reader = Mock(return_value=fixture())
        with journal.Journal.open(self.path, self.identity, ["a", "b", "c"]) as store:
            result = journal.execute(self.value, reader, store)
        self.assertEqual(result["inputs"][0], entry)
        self.assertEqual(reader.call_count, 2)
        self.assertEqual(result["status"], "INPUTS_REQUIRE_REVIEW")

    def test_inconsistent_event_sequence_fails_closed(self):
        with journal.Journal.create(self.path, self.identity, ["a", "b", "c"]) as store:
            store.start("a")
            store.db.execute("UPDATE events SET seq=2")
            store.db.commit()
        with self.assertRaisesRegex(ValueError, "sequence"):
            journal.Journal.open(self.path, self.identity, ["a", "b", "c"])

    def test_compiled_plan_identity_mismatch_precedes_read(self):
        with journal.Journal.create(self.path, self.identity, ["a", "b", "c"]) as store:
            reader = Mock()
            with self.assertRaises(ValueError):
                journal.execute({**self.value, "hypothesis": "changed"}, reader, store)
            reader.assert_not_called()

    def test_retained_receipt_metadata_digest_checked_separately(self):
        with journal.Journal.create(self.path, self.identity, ["a", "b", "c"]) as store:
            store.start("a")
            data = fixture()
            changed = {**data, "retrieved_at": "2023-02-11T12:00:00Z"}
            store.finish(
                "a",
                {
                    "id": "a",
                    "state": "received",
                    "receipt": changed,
                    "receipt_sha256": digest(data),
                    "coverage": "partial",
                },
            )
        reader = Mock()
        with journal.Journal.open(self.path, self.identity, ["a", "b", "c"]) as store:
            with self.assertRaisesRegex(ValueError, "retained receipt hash"):
                journal.execute(self.value, reader, store)
        reader.assert_not_called()

    def test_deadline_does_not_reset_on_resume(self):
        from unittest.mock import patch

        with patch.object(
            journal, "boot_clock", return_value=("boot-a", 10_000_000_000)
        ):
            with journal.Journal.create(
                self.path, self.identity, ["a", "b", "c"], budget_seconds=120
            ) as store:
                self.assertEqual(store.remaining(), 120)
                store.start("a")
                data = fixture()
                store.finish(
                    "a",
                    {
                        "id": "a",
                        "state": "received",
                        "receipt": data,
                        "receipt_sha256": digest(data),
                        "coverage": "partial",
                    },
                )
        with patch.object(
            journal, "boot_clock", return_value=("boot-a", 100_000_000_000)
        ):
            with journal.Journal.open(
                self.path, self.identity, ["a", "b", "c"], budget_seconds=120
            ) as store:
                self.assertEqual(store.remaining(), 30)
        with patch.object(
            journal, "boot_clock", return_value=("boot-a", 131_000_000_000)
        ):
            reader = Mock()
            with journal.Journal.open(
                self.path, self.identity, ["a", "b", "c"], budget_seconds=120
            ) as store:
                result = journal.execute(self.value, reader, store)
            reader.assert_not_called()
            self.assertEqual(result["status"], "BUDGET_EXHAUSTED")
            self.assertEqual(
                [x["state"] for x in result["inputs"]],
                ["received", "not_run", "not_run"],
            )

    def test_other_boot_or_rollback_cannot_grant_new_budget(self):
        from unittest.mock import patch

        with patch.object(
            journal, "boot_clock", return_value=("boot-a", 10_000_000_000)
        ):
            with journal.Journal.create(
                self.path, self.identity, ["a", "b", "c"], budget_seconds=120
            ):
                pass
        for boot, now in [("boot-b", 11_000_000_000), ("boot-a", 9_000_000_000)]:
            with patch.object(journal, "boot_clock", return_value=(boot, now)):
                reader = Mock()
                with journal.Journal.open(
                    self.path, self.identity, ["a", "b", "c"], budget_seconds=120
                ) as store:
                    self.assertEqual(store.remaining(), 0)
                    self.assertEqual(
                        journal.execute(self.value, reader, store)["status"],
                        "BUDGET_EXHAUSTED",
                    )
                reader.assert_not_called()
        with self.assertRaises(ValueError):
            journal.Journal.open(
                self.path, self.identity, ["a", "b", "c"], budget_seconds=121
            )
        with self.assertRaises(ValueError):
            journal.Journal.open(self.path, self.identity, ["a", "b", "c"])

    def test_legacy_budgetless_journal_remains_readable(self):
        with journal.Journal.create(self.path, self.identity, ["a", "b", "c"]) as store:
            store.db.execute("DROP TABLE budget")
            store.db.commit()
        with journal.Journal.open(self.path, self.identity, ["a", "b", "c"]) as store:
            self.assertEqual(store.states(), [])
        with self.assertRaises(ValueError):
            journal.Journal.open(
                self.path, self.identity, ["a", "b", "c"], budget_seconds=120
            )
