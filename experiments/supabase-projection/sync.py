"""Import a frozen Git journal day through the attached Supabase REST proxy."""

import argparse
import hashlib
import json
import subprocess
from datetime import date, datetime
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE = "https://supabase.int.exe.xyz/rest/v1/"


def records(raw, day, commit):
    if date.fromisoformat(day).isoformat() != day:
        raise ValueError("invalid day")
    result = []
    for line_number, line in enumerate(raw.splitlines(), 1):
        receipt = json.loads(line)
        stamp = datetime.fromisoformat(receipt["collected_at"].replace("Z", "+00:00"))
        if stamp.tzinfo is None or not isinstance(receipt["sources"], list):
            raise ValueError("invalid receipt")
        result.append(
            {
                "journal_path": f"data/{day}/public-status.jsonl",
                "journal_line": line_number,
                "line_sha256": hashlib.sha256(line).hexdigest(),
                "source_commit": commit,
                "receipt": receipt,
            }
        )
    return result


def verify(expected, actual):
    # A later Git ref may contain the identical original line.
    for key in ("journal_path", "journal_line", "line_sha256", "receipt"):
        if expected[key] != actual.get(key):
            raise ValueError(f"projection mismatch: {key}")


def request(path, body=None, prefer=None):
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if prefer:
        headers["Prefer"] = prefer
    req = Request(
        BASE + path,
        data=None if body is None else json.dumps(body, allow_nan=False).encode(),
        headers=headers,
    )
    with urlopen(req, timeout=30) as response:
        data = response.read()
        return json.loads(data) if data else None


def sync(rows):
    if not rows:
        return
    path = rows[0]["journal_path"]
    keys = [row["journal_line"] for row in rows]
    if any(row["journal_path"] != path for row in rows) or len(set(keys)) != len(keys):
        raise ValueError("expected distinct rows from one journal day")
    # Bounded batches preserve the original immutable key and readback contract.
    for offset in range(0, len(rows), 32):
        batch = rows[offset : offset + 32]
        request(
            "observatory_journal?on_conflict=journal_path,journal_line",
            batch,
            "resolution=ignore-duplicates,return=minimal",
        )
        query = urlencode(
            {
                "journal_path": "eq." + path,
                "journal_line": "in.("
                + ",".join(str(row["journal_line"]) for row in batch)
                + ")",
                "select": "*",
                "limit": len(batch) + 1,
            }
        )
        existing = request("observatory_journal?" + query)
        by_line = {row["journal_line"]: row for row in existing}
        if len(existing) != len(batch) or set(by_line) != {
            row["journal_line"] for row in batch
        }:
            raise ValueError("missing, extra or duplicate projection readback")
        for row in batch:
            verify(row, by_line[row["journal_line"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day", required=True, type=date.fromisoformat)
    parser.add_argument("--ref", default="origin/main")
    args = parser.parse_args()
    commit = subprocess.check_output(
        ["git", "rev-parse", "--verify", args.ref + "^{commit}"], text=True
    ).strip()
    day = args.day.isoformat()
    raw = subprocess.check_output(
        ["git", "show", f"{commit}:data/{day}/public-status.jsonl"]
    )
    rows = records(raw, day, commit)
    sync(rows)
    print(json.dumps({"verified": len(rows), "source_commit": commit, "day": day}))


if __name__ == "__main__":
    main()
