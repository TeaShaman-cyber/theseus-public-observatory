"""Offline agreement of documented scientific routes and executable catalog."""

import re
import unittest
from pathlib import Path

from scripts import science_read

REGISTRY = Path(__file__).resolve().parents[2] / "docs/research/source-registry.md"


class RegistryTests(unittest.TestCase):
    def test_direct_routes_match_catalog_exactly(self):
        section = (
            REGISTRY.read_text(encoding="utf-8")
            .split("### Direct scientific reads (implemented)\n", 1)[1]
            .split("\n### ", 1)[0]
        )
        ids = re.findall(r"^\| `([a-z0-9-]+)` \|", section, re.MULTILINE)
        expected = [entry["id"] for entry in science_read.run(["--catalog"])["sources"]]
        self.assertCountEqual(ids, expected)

    def test_relative_links_resolve(self):
        for link in re.findall(r"\]\(([^)]+)\)", REGISTRY.read_text(encoding="utf-8")):
            if link.startswith(("https://", "http://", "#")):
                continue
            with self.subTest(link=link):
                self.assertTrue((REGISTRY.parent / link.split("#", 1)[0]).exists())
