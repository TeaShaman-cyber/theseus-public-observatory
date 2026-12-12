import json
import unittest

from sync import records, verify


class ProjectionTest(unittest.TestCase):
    def test_provenance_and_unknown_preserved(self):
        raw = (
            b'{"collected_at":"2026-11-28T00:00:00Z","sources":[{"id":"x","ok":false}]}'
        )
        row = records(raw + b"\n", "2026-11-28", "a" * 40)[0]
        self.assertEqual(row["journal_line"], 1)
        self.assertEqual(row["receipt"], json.loads(raw))
        self.assertEqual(len(row["line_sha256"]), 64)

    def test_conflicting_existing_row_fails_readback(self):
        raw = b'{"collected_at":"2026-11-28T00:00:00Z","sources":[]}'
        row = records(raw, "2026-11-28", "a" * 40)[0]
        verify(row, dict(row, source_commit="b" * 40))
        with self.assertRaises(ValueError):
            verify(row, dict(row, receipt={}))


class BatchProjectionTest(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch

        self.patch = patch("sync.request", side_effect=self.request)
        self.mock = self.patch.start()
        self.addCleanup(self.patch.stop)
        self.rows = records(
            b'{"collected_at":"2026-07-13T00:00:00Z","sources":[]}\n'
            b'{"collected_at":"2026-07-13T01:00:00Z","sources":[]}',
            "2026-07-13",
            "a" * 40,
        )
        self.saved = {}

    def request(self, path, body=None, prefer=None):
        if body is not None:
            self.assertIsInstance(body, list)
            self.assertEqual(prefer, "resolution=ignore-duplicates,return=minimal")
            for row in body:
                self.saved.setdefault(row["journal_line"], row.copy())
            return None
        self.assertIn("journal_path=", path)
        return list(reversed(list(self.saved.values())))

    def test_batch_and_replay(self):
        from sync import sync

        sync(self.rows)
        sync(self.rows)
        self.assertEqual(len(self.saved), 2)
        self.assertEqual(self.mock.call_count, 4)

    def test_conflict_detected_without_overwrite(self):
        from sync import sync

        self.saved[1] = dict(self.rows[0], receipt={})
        with self.assertRaises(ValueError):
            sync(self.rows)
        self.assertEqual(self.saved[1]["receipt"], {})

    def test_missing_readback_rejected(self):
        from sync import sync

        self.mock.side_effect = [None, [self.rows[0]]]
        with self.assertRaises(ValueError):
            sync(self.rows)

    def test_duplicate_readback_rejected(self):
        from sync import sync

        self.mock.side_effect = [None, [self.rows[0], self.rows[0], self.rows[1]]]
        with self.assertRaises(ValueError):
            sync(self.rows)

    def test_empty_batch_no_request(self):
        from sync import sync

        sync([])
        self.mock.assert_not_called()

    def test_mixed_days_rejected_before_write(self):
        from sync import sync

        with self.assertRaises(ValueError):
            sync(
                [
                    self.rows[0],
                    dict(
                        self.rows[1], journal_path="data/2026-07-14/public-status.jsonl"
                    ),
                ]
            )
        self.mock.assert_not_called()

    def test_duplicate_input_rejected_before_write(self):
        from sync import sync

        with self.assertRaises(ValueError):
            sync([self.rows[0], self.rows[0]])
        self.mock.assert_not_called()

    def test_readback_hash_conflict_rejected(self):
        from sync import sync

        self.saved[1] = dict(self.rows[0], line_sha256="b" * 64)
        with self.assertRaises(ValueError):
            sync(self.rows)

    def test_batch_boundary(self):
        from sync import sync

        rows = [dict(self.rows[0], journal_line=i) for i in range(1, 34)]
        self.mock.side_effect = [None, rows[:32], None, rows[32:]]
        sync(rows)
        self.assertEqual(self.mock.call_count, 4)
