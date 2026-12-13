import unittest
from datetime import date

from scripts.particle_read import parse_nmdb, parse_superk


def sample(rows, averaging="Yes / 2 min"):
    return (
        "<html><pre><code>"
        "# STATION: JUNG, OULU\n"
        "# START TIME: 2026-12-12 00:00:00 UTC\n"
        "# END TIME: 2026-12-12 23:58:00 UTC\n"
        "# NMDB TABLE: original\n"
        "# DATA TYPE: corr_for_efficiency\n"
        f"# AVERAGING: {averaging}\n"
        "# ORIGINAL RES: 1 min\n"
        "# Timestamps always correspond to the beginning of the time interval\n"
        "JUNG OULU\n" + "\n".join(rows) + "\n</code></pre></html>"
    ).encode()


class ParticleReadTests(unittest.TestCase):
    def test_nmdb_column_identity_resolution_and_null(self):
        report = parse_nmdb(
            sample(["2026-12-12 00:00:00;156.1;null", "2026-12-12 00:02:00;0;103"]),
            date(2026, 12, 12),
            date(2026, 12, 13),
            ("OULU", "JUNG"),
        )
        self.assertEqual(report["step_minutes"], 2)
        self.assertEqual(report["expected_bins"], 720)
        self.assertEqual(report["valid_bins"], {"JUNG": 2, "OULU": 1})
        self.assertEqual(report["rows"][0]["rates"], {"JUNG": 156.1, "OULU": None})
        self.assertEqual(report["rows"][1]["rates"]["JUNG"], 0)

    def test_nmdb_reject_invalid_contract(self):
        for body in [
            sample(["2026-12-12 00:00:00;156;NaN"]),
            sample(["2026-12-12 00:01:00;156;103"]),
            sample(["2026-12-12 00:00:00;156;103"] * 2),
            sample(["2026-12-13 00:00:00;156;103"]),
            sample(["2026-12-12 00:00:00;156"]),
            sample(["2026-12-12 00:00:00;156;103"]).replace(b"original", b"revised"),
            sample(["2026-12-12 00:00:00;156;103"]).replace(b"JUNG OULU", b"OULU OULU"),
        ]:
            with self.subTest(body=body), self.assertRaises(ValueError):
                parse_nmdb(
                    body, date(2026, 12, 12), date(2026, 12, 13), ("OULU", "JUNG")
                )

    def test_superk_support_and_asymmetric_uncertainty(self):
        report = parse_superk(
            b"# fixture\n1000000000 200000 210000 2.4 .3 .2 1.02 2.448 .306 .204\n"
        )
        r = report["rows"][0]
        self.assertEqual(r["start_epoch_s"], 999800000)
        self.assertEqual(r["end_epoch_s"], 1000210000)
        self.assertEqual(r["flux"], 2.4)
        self.assertEqual(r["error_upper"], 0.3)
        self.assertEqual(r["error_lower"], 0.2)
        self.assertEqual(r["corrected_flux"], 2.448)
        for bad in [
            b"1000000000 1 1 2 -1 .2 1 2 .3 .2",
            b"1 0 0 2 .1 .1 1 2 .1 .1",
            b"1 1 1 NaN .1 .1 1 2 .1 .1",
        ]:
            with self.assertRaises(ValueError):
                parse_superk(bad)
