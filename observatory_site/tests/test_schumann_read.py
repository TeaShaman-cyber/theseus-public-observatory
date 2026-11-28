import unittest
from datetime import datetime, timezone

from scripts.schumann_read import parse_matrix, read_nck

UTC = timezone.utc
START = datetime(2023, 2, 10, tzinfo=UTC)
END = datetime(2023, 2, 11, tzinfo=UTC)


def fixture():
    dates = [f"2023/02/{d:02}" for d in range(10, 21)]
    lines = ["Time [UT]\t" + "\t".join(dates) + "\t"]
    for i in range(48):
        lines.append(
            str(i / 2) + "\t" + "\t".join(["NaN" if i == 0 else "7.9"] * 11) + "\t"
        )
    return "\n".join(lines).encode()


class SchumannTests(unittest.TestCase):
    def test_matrix_uses_date_and_half_hour_tag_without_inventing_support(self):
        result = parse_matrix(fixture())
        self.assertEqual(len(result), 528)
        self.assertIsNone(result["2023-02-10T00:00:00Z"])
        self.assertEqual(result["2023-02-20T23:30:00Z"], 7.9)

    def test_rejects_malformed_grid_and_values(self):
        raw = fixture()
        for bad in (
            raw.replace(b"2023/02/11", b"2023/02/10"),
            raw.replace(b"0.5\t", b"0.0\t"),
            raw.replace(b"7.9", b"inf"),
            raw.replace(b"7.9", b"0"),
            raw[:-10],
        ):
            with self.subTest(bad=bad[:50]), self.assertRaises(ValueError):
                parse_matrix(bad)

    def test_no_outside_coverage_or_model_selection(self):
        with self.assertRaises(ValueError):
            read_nck(datetime(2023, 2, 9, tzinfo=UTC), END)
        with self.assertRaises(ValueError):
            read_nck(START, END, modes=[4])


class SchumannRemoteContractTests(unittest.TestCase):
    def asset(self, value=b"7.9"):
        raw = fixture().replace(b"7.9", value)
        # Synthetic ASCII matrix with the production byte length, not source data.
        return raw.replace(value, value + b" " * (5662 - len(raw)), 1)

    def test_bounded_verified_read_preserves_modes_missing_and_half_open_window(self):
        from datetime import timedelta
        from hashlib import sha256
        from unittest.mock import MagicMock, patch

        from scripts import schumann_read as nck

        raw = {1: self.asset(b"7.9"), 3: self.asset(b"20.1")}
        digests = {mode: sha256(data).hexdigest() for mode, data in raw.items()}
        opener = MagicMock()
        responses = []
        for mode in (1, 3):
            response = MagicMock()
            response.__enter__.return_value.read.return_value = raw[mode]
            responses.append(response)
        opener.open.side_effect = responses
        with (
            patch.object(nck, "DIGESTS", digests),
            patch.object(nck, "build_opener", return_value=opener) as build,
        ):
            result = read_nck(START, START + timedelta(hours=1), modes=[3, 1])
        self.assertEqual(build.call_count, 2)
        for call in build.call_args_list:
            self.assertIs(call.args[0], nck.NoRedirect)
        for mode, response, call in zip(
            (1, 3), responses, opener.open.call_args_list, strict=True
        ):
            self.assertEqual(
                call.args,
                (nck.BASE + f"NCK_f{mode}_2023_02_10-20.txt/content",),
            )
            self.assertEqual(call.kwargs, {"timeout": 15})
            response.__enter__.return_value.read.assert_called_once_with(5663)
            response.__exit__.assert_called_once()
        self.assertEqual(
            result["rows"],
            [
                {"sample_at": "2023-02-10T00:00:00Z", "f1_hz": None, "f3_hz": None},
                {"sample_at": "2023-02-10T00:30:00Z", "f1_hz": 7.9, "f3_hz": 20.1},
            ],
        )
        self.assertEqual(result["expected_rows"], 2)
        self.assertEqual(result["missing"], {"f3_hz": 1, "f1_hz": 1})
        self.assertEqual(result["coverage"], "partial")
        self.assertEqual(result["kind"], "measured")
        self.assertEqual(result["doi"], "10.5281/zenodo.13220677")
        self.assertEqual(result["license"], "CC BY 4.0")
        self.assertEqual(
            result["assets"],
            [
                {
                    "mode": mode,
                    "url": nck.BASE + f"NCK_f{mode}_2023_02_10-20.txt/content",
                    "sha256": digests[mode],
                    "bytes": 5662,
                }
                for mode in (1, 3)
            ],
        )

    def test_complete_window_and_invalid_assets_are_distinct(self):
        from datetime import timedelta
        from hashlib import sha256
        from unittest.mock import MagicMock, patch

        from scripts import schumann_read as nck

        valid = self.asset()
        for raw, digest, error in (
            (valid, sha256(valid).hexdigest(), None),
            (valid[:-1], sha256(valid[:-1]).hexdigest(), "asset identity mismatch"),
            (valid + b"x", sha256(valid + b"x").hexdigest(), "asset identity mismatch"),
            (valid, "0" * 64, "asset identity mismatch"),
            (
                self.asset(b"inf"),
                sha256(self.asset(b"inf")).hexdigest(),
                "invalid measured frequency",
            ),
        ):
            with self.subTest(length=len(raw), error=error):
                opener = MagicMock()
                opener.open.return_value.__enter__.return_value.read.return_value = raw
                with (
                    patch.object(nck, "DIGESTS", {1: digest}),
                    patch.object(nck, "build_opener", return_value=opener),
                ):
                    if error:
                        with self.assertRaisesRegex(ValueError, error):
                            read_nck(START, END, modes=[1])
                    else:
                        result = read_nck(START + timedelta(minutes=30), END, modes=[1])
                        self.assertEqual(result["coverage"], "complete")
                        self.assertEqual(result["expected_rows"], 47)
                        self.assertEqual(result["missing"], {"f1_hz": 0})
                        self.assertEqual(
                            result["rows"][-1]["sample_at"], "2023-02-10T23:30:00Z"
                        )

    def test_invalid_selection_never_opens_network(self):
        from datetime import timedelta
        from unittest.mock import patch

        from scripts import schumann_read as nck

        with patch.object(nck, "build_opener") as build:
            for start, end, modes in (
                (START, START, [1]),
                (START + timedelta(minutes=1), END, [1]),
                (START + timedelta(seconds=1), END, [1]),
                (START + timedelta(microseconds=1), END, [1]),
                (START.astimezone(timezone(timedelta(hours=2))), END, [1]),
                (START, END, []),
                (START, END, [1, 1]),
                (START, END, [True]),
                (START, END, [4]),
            ):
                with self.subTest(start=start, end=end, modes=modes):
                    with self.assertRaises(ValueError):
                        read_nck(start, end, modes=modes)
            build.assert_not_called()
        self.assertIsNone(
            nck.NoRedirect().redirect_request(
                None, None, 302, None, {}, "https://example.test"
            )
        )
