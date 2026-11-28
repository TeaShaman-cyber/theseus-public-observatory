"""Capture the committed research source bundle and run offline preflight."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
from pathlib import Path

# The v1 local research path, including the private GFZ object's descriptor.
SOURCE_PATHS = (
    "scripts/research_plan.py",
    "scripts/research_execute.py",
    "scripts/science_read.py",
    "scripts/source_capabilities.py",
    "scripts/magnetic_read.py",
    "scripts/schumann_read.py",
    "scripts/sierra_read.py",
    "scripts/remote_zip.py",
    "scripts/wglc_read.py",
    "experiments/historical/gfz/storage.json",
    "experiments/wglc/requirements.txt",
    "observatory_site/requirements.txt",
)
MAX_INPUT_BYTES = 65536
MAX_SOURCE_BYTES = 1024 * 1024


def digest(value):
    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode()
    ).hexdigest()


def git(root, *args):
    # Disable replacement refs and use the selected repository, not an
    # inherited alternate index/worktree/object store.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    return subprocess.check_output(
        ["git", "-C", str(root), *args],
        env=env,
        stderr=subprocess.PIPE,
        timeout=15,
    )


def capture(root, revision, *, paths=SOURCE_PATHS):
    """Read regular committed blobs at a full commit ID, never checkout bytes."""
    if type(revision) is not str or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("full SHA-1 commit required")
    if (
        git(root, "rev-parse", "--verify", revision + "^{commit}").decode().strip()
        != revision
    ):
        raise ValueError("commit identity mismatch")
    tree = git(root, "rev-parse", revision + "^{tree}").decode().strip()
    listing = git(root, "ls-tree", "-r", "-z", revision, "--", *paths)
    files, blobs = {}, {}
    total = 0
    for record in listing.split(b"\0"):
        if not record:
            continue
        meta, name = record.split(b"\t", 1)
        mode, kind, oid = meta.decode("ascii").split()
        path = name.decode("utf-8")
        if (
            path not in paths
            or path in files
            or mode not in ("100644", "100755")
            or kind != "blob"
        ):
            raise ValueError("unexpected or nonregular source path")
        size = int(git(root, "cat-file", "-s", oid))
        total += size
        if total > MAX_SOURCE_BYTES:
            raise ValueError("source bundle exceeds byte limit")
        data = git(root, "cat-file", "blob", oid)
        if len(data) != size:
            raise ValueError("blob size mismatch")
        blobs[path] = data
        files[path] = {
            "blob": oid,
            "bytes": size,
            "sha256": hashlib.sha256(data).hexdigest(),
        }
    if set(files) != set(paths):
        raise ValueError("incomplete committed source bundle")
    return {
        "schema_version": 1,
        "commit": revision,
        "tree": tree,
        "files": files,
    }, blobs


def preflight_bytes(root, revision, raw):
    if len(raw) > MAX_INPUT_BYTES:
        raise ValueError("plan exceeds byte limit")
    manifest, blobs = capture(root, revision)
    with tempfile.TemporaryDirectory(prefix="observatory-source-") as temp:
        snapshot = Path(temp)
        for name, data in blobs.items():
            path = snapshot / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as f:
                f.write(data)
        # Isolated mode excludes the script directory. Insert only the
        # private captured root, and import the committed module explicitly.
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-S",
                "-B",
                "-c",
                "import sys; sys.path.insert(0, sys.argv[1]); "
                "from scripts.research_plan import main; raise SystemExit(main())",
                str(snapshot),
            ],
            input=raw,
            capture_output=True,
            cwd=snapshot,
            timeout=30,
            check=True,
        )
        compiled = json.loads(result.stdout)
        if compiled.get("status") != "SELECTIONS_VALIDATED":
            raise ValueError("unexpected preflight status")
        if compiled.get("plan_sha256") != digest(compiled.get("plan")):
            raise ValueError("preflight plan hash mismatch")
        for name, data in blobs.items():
            path = snapshot / name
            if path.is_symlink() or not path.is_file() or path.read_bytes() != data:
                raise ValueError("source changed during preflight")
    return {
        "schema_version": 1,
        "source": manifest,
        "source_sha256": digest(manifest),
        "python": platform.python_version(),
        "preflight": compiled,
        "preflight_sha256": digest(compiled),
        "execution": "NOT_RUN",
        "runtime_attestation": "not_established",
    }


def preflight(root, revision, value):
    return preflight_bytes(root, revision, json.dumps(value, allow_nan=False).encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        result = preflight_bytes(root, args.revision, raw)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print(f"source preflight failed: {type(exc).__name__}", file=sys.stderr)
        return 2
    print(json.dumps(result, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
