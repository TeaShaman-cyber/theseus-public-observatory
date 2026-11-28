"""Explicit, bounded execution of a plan from trusted committed source."""

import argparse
import json
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import tempfile
import time

if __package__:
    from . import research_source as source
    from . import research_plan as plan
    from . import research_execute as executor
else:
    import research_source as source
    import research_plan as plan
    import research_execute as executor

LEGACY_RUN_PATHS = source.SOURCE_PATHS + (
    "scripts/research_source.py",
    "scripts/research_run.py",
)
RUN_PATHS = LEGACY_RUN_PATHS + ("scripts/research_journal.py",)
MAX_READ_BYTES = 16 * 1024 * 1024
MAX_REQUESTS = 32
WALL_SECONDS = 120
READ_SECONDS = 50
READ_OUTPUT = 2 * 1024 * 1024
RUN_OUTPUT = 34 * 1024 * 1024
ALLOWED = {"nasa-omni-hourly", "intermagnet-minute", "schumann-nck-frequency"}
digest = source.digest


def reserve(compiled):
    requests = size = 0
    for read in compiled["reads"]:
        if read["argv"][1] not in ALLOWED:
            raise ValueError("source outside bounded execution pilot")
        count, limit = read["max_requests"], read["max_response_bytes"]
        if type(count) is not int or type(limit) is not int or count <= 0 or limit <= 0:
            raise ValueError("unknown source budget")
        requests += count
        size += count * (limit + 1)
    if requests > MAX_REQUESTS or size > MAX_READ_BYTES:
        raise ValueError("aggregate declared read budget exceeded")
    return {"logical_requests": requests, "response_read_bytes": size}


def child(root, code, raw, timeout, output_limit, *, group=False):
    """POSIX trusted child; bound stdout on disk, kill on wall timeout."""
    bootstrap = (
        "import resource,sys; "
        "n=int(sys.argv[1]); resource.setrlimit(resource.RLIMIT_FSIZE,(n,n)); "
        "sys.path.insert(0,sys.argv[2]); " + code
    )
    with tempfile.TemporaryFile() as output:
        with subprocess.Popen(
            [
                sys.executable,
                "-I",
                "-S",
                "-B",
                "-c",
                bootstrap,
                str(output_limit),
                str(root),
            ],
            cwd=root,
            stdin=subprocess.PIPE,
            stdout=output,
            stderr=subprocess.DEVNULL,
            start_new_session=group,
        ) as process:
            try:
                process.communicate(raw, timeout=timeout)
            except subprocess.TimeoutExpired:
                if group:
                    os.killpg(process.pid, signal.SIGKILL)
                else:
                    process.kill()
                process.communicate()
                raise
            if process.returncode:
                raise subprocess.CalledProcessError(
                    process.returncode, "isolated research child"
                )
        output.seek(0)
        data = output.read(output_limit + 1)
        if len(data) >= output_limit:
            raise ValueError("child output limit reached")
    return json.loads(data)


def limits():
    return {
        "response_read_bytes": MAX_READ_BYTES,
        "logical_requests": MAX_REQUESTS,
        "read_wall_seconds": WALL_SECONDS,
        "per_read_seconds": READ_SECONDS,
        "read_output_bytes": READ_OUTPUT,
        "run_output_bytes": RUN_OUTPUT,
    }


def worker(raw, expected_limits, checkpoint=None):
    if expected_limits != limits():
        raise ValueError("launcher/worker limit contract mismatch")
    value = json.loads(
        raw, object_pairs_hook=plan.unique_object, parse_constant=plan.reject_constant
    )
    compiled = plan.compile_plan(value)
    try:
        budget = reserve(compiled)
    except ValueError:
        return {
            "status": "BUDGET_REJECTED",
            "inputs": [],
            "plan": compiled["plan"],
            "plan_sha256": compiled["plan_sha256"],
            "catalog_sha256": compiled["catalog_sha256"],
            "method_validation": "not_checked",
            "inference": "NONE",
        }
    deadline = time.monotonic() + WALL_SECONDS
    root = Path(__file__).resolve().parents[1]

    def read(argv, store=None):
        remaining = deadline - time.monotonic()
        if store is not None:
            remaining = min(remaining, store.remaining())
        if remaining <= 0:
            raise TimeoutError("aggregate read deadline")
        receipt = child(
            root,
            "import json; from scripts.research_execute import read_from_science_cli; "
            "print(json.dumps(read_from_science_cli(json.load(sys.stdin)),allow_nan=False))",
            json.dumps(argv).encode(),
            min(READ_SECONDS, remaining),
            READ_OUTPUT,
        )
        if store is not None and store.remaining() <= 0:
            raise TimeoutError("durable read deadline elapsed")
        return receipt

    if checkpoint is None:
        result = executor.execute(value, read)
    else:
        if __package__:
            from . import research_journal as journal
        else:
            import research_journal as journal
        identity = {
            "plan_sha256": compiled["plan_sha256"],
            "catalog_sha256": compiled["catalog_sha256"],
            "source_sha256": checkpoint["source_sha256"],
        }
        ids = [s["id"] for s in compiled["plan"]["selections"]]
        open_store = (
            journal.Journal.open if checkpoint["resume"] else journal.Journal.create
        )
        with open_store(
            checkpoint["path"], identity, ids, budget_seconds=WALL_SECONDS
        ) as store:
            result = journal.execute(value, lambda argv: read(argv, store), store)
    result["reserved"] = budget
    return result


def run_bytes(root, revision, raw, *, journal_path=None, resume=False):
    if len(raw) > source.MAX_INPUT_BYTES:
        raise ValueError("plan exceeds byte limit")
    if resume and journal_path is None:
        raise ValueError("resume requires journal path")
    manifest, blobs = source.capture(
        root,
        revision,
        paths=RUN_PATHS if journal_path is not None else LEGACY_RUN_PATHS,
    )
    checkpoint = (
        None
        if journal_path is None
        else {
            "path": str(Path(journal_path).absolute()),
            "resume": resume,
            "source_sha256": digest(manifest),
        }
    )
    with tempfile.TemporaryDirectory(prefix="observatory-run-") as temp:
        snapshot = Path(temp)
        for name, data in blobs.items():
            path = snapshot / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as handle:
                handle.write(data)
        worker_args = f"sys.stdin.buffer.read(),{limits()!r}"
        if checkpoint is not None:
            worker_args += f",{checkpoint!r}"
        result = child(
            snapshot,
            "import json; from scripts.research_run import worker; "
            f"print(json.dumps(worker({worker_args}),allow_nan=False))",
            raw,
            WALL_SECONDS + 15,
            RUN_OUTPUT,
            group=True,
        )
        if result["plan_sha256"] != digest(result["plan"]):
            raise ValueError("result plan hash mismatch")
        if checkpoint is not None and result["status"] != "BUDGET_REJECTED":
            if result.get("source_sha256") != checkpoint["source_sha256"]:
                raise ValueError("journal source identity mismatch")
        for name, data in blobs.items():
            path = snapshot / name
            if path.is_symlink() or not path.is_file() or path.read_bytes() != data:
                raise ValueError("source changed during execution")
    return {
        "schema_version": 1,
        "source": manifest,
        "source_sha256": digest(manifest),
        "python": platform.python_version(),
        "result": result,
        "result_sha256": digest(result),
        "runtime_attestation": "not_established",
        "wire_bytes": "unknown",
        "limits": limits(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--execute", action="store_true", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--journal", type=Path)
    mode.add_argument("--resume", type=Path)
    args = parser.parse_args()
    try:
        result = run_bytes(
            Path(__file__).resolve().parents[1],
            args.revision,
            sys.stdin.buffer.read(source.MAX_INPUT_BYTES + 1),
            journal_path=args.journal or args.resume,
            resume=args.resume is not None,
        )
    except (
        ValueError,
        OSError,
        subprocess.SubprocessError,
        KeyError,
        TypeError,
    ) as exc:
        print(f"research run failed: {type(exc).__name__}", file=sys.stderr)
        return 2
    print(json.dumps(result, allow_nan=False))
    return 0 if result["result"]["status"] == "INPUTS_REQUIRE_REVIEW" else 1


if __name__ == "__main__":
    raise SystemExit(main())
