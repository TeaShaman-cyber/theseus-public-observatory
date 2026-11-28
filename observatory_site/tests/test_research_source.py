import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from scripts import research_source as source
from scripts.research_plan import compile_plan
from observatory_site.tests.test_research_plan import plan, selection


class SourceBundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.git("init", "-q")
        for name in source.SOURCE_PATHS:
            dest = self.root / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(Path(__file__).resolve().parents[2] / name, dest)
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "fixture",
        )
        self.head = self.git("rev-parse", "HEAD").decode().strip()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args])

    def test_capture_committed_bytes_not_dirty_checkout(self):
        file = self.root / "scripts/research_plan.py"
        original = file.read_bytes()
        file.write_text("raise RuntimeError('dirty checkout')\n")
        manifest, blobs = source.capture(self.root, self.head)
        self.assertEqual(manifest["commit"], self.head)
        self.assertEqual(
            manifest["tree"], self.git("rev-parse", "HEAD^{tree}").decode().strip()
        )
        self.assertEqual(blobs["scripts/research_plan.py"], original)
        self.assertEqual(
            manifest["files"]["scripts/research_plan.py"]["sha256"],
            hashlib.sha256(original).hexdigest(),
        )
        self.assertEqual(set(blobs), set(source.SOURCE_PATHS))

    def test_ref_alias_and_missing_blob_rejected(self):
        with self.assertRaises(ValueError):
            source.capture(self.root, "HEAD")
        self.git("rm", "-q", "scripts/research_plan.py")
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "missing",
        )
        with self.assertRaises(ValueError):
            source.capture(self.root, self.git("rev-parse", "HEAD").decode().strip())

    def test_git_symlink_rejected(self):
        path = self.root / "scripts/research_plan.py"
        path.unlink()
        path.symlink_to("science_read.py")
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "link",
        )
        with self.assertRaises(ValueError):
            source.capture(self.root, self.git("rev-parse", "HEAD").decode().strip())

    def test_preflight_uses_captured_compiler_and_binds_result(self):
        value = plan(selection("kp", "gfz-kp-ap"))
        expected = compile_plan(value)
        (self.root / "scripts/research_plan.py").write_text(
            "raise RuntimeError('dirty')\n"
        )
        result = source.preflight(self.root, self.head, value)
        self.assertEqual(result["preflight"], expected)
        self.assertEqual(result["source"]["commit"], self.head)
        self.assertEqual(result["execution"], "NOT_RUN")
        self.assertEqual(result["runtime_attestation"], "not_established")
        self.assertEqual(result["source_sha256"], source.digest(result["source"]))

    def test_replace_ref_does_not_change_captured_revision(self):
        original = (self.root / "scripts/research_plan.py").read_bytes()
        (self.root / "scripts/research_plan.py").write_text(
            "raise RuntimeError('replacement')\n"
        )
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "replacement",
        )
        replacement = self.git("rev-parse", "HEAD").decode().strip()
        self.git("replace", self.head, replacement)
        manifest, blobs = source.capture(self.root, self.head)
        self.assertEqual(manifest["commit"], self.head)
        self.assertEqual(blobs["scripts/research_plan.py"], original)

    def test_oversize_bundle_rejected(self):
        path = self.root / "scripts/research_plan.py"
        path.write_bytes(b"x" * (source.MAX_SOURCE_BYTES + 1))
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "oversized",
        )
        with self.assertRaisesRegex(ValueError, "byte limit"):
            source.capture(self.root, self.git("rev-parse", "HEAD").decode().strip())

    def test_invalid_plan_does_not_emit_success(self):
        import json

        with self.assertRaises(subprocess.CalledProcessError):
            source.preflight(self.root, self.head, {"schema_version": 1})
        with self.assertRaisesRegex(ValueError, "byte limit"):
            source.preflight_bytes(
                self.root, self.head, b" " * (source.MAX_INPUT_BYTES + 1)
            )
        # Child parser must reject duplicate keys, not silently normalize them.
        raw = json.dumps(plan(selection("kp", "gfz-kp-ap"))).encode()
        raw = raw.replace(
            b'"schema_version": 1', b'"schema_version": 2, "schema_version": 1'
        )
        with self.assertRaises(subprocess.CalledProcessError):
            source.preflight_bytes(self.root, self.head, raw)
