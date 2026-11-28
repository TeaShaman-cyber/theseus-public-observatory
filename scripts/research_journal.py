"""Local durable research checkpoint journal; trusted POSIX filesystem only."""

import fcntl
import json
import os
import re
import sqlite3
import time
from pathlib import Path

if __package__:
    from . import research_execute as executor
    from . import research_plan as rp
    from . import science_read as science
else:
    import research_execute as executor
    import research_plan as rp
    import science_read as science

MAX_ENTRY_BYTES = 3 * 1024 * 1024
IDENTITY_KEYS = {"plan_sha256", "catalog_sha256", "source_sha256"}
TERMINAL = {"received", "read_failed", "invalid_receipt"}


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def validate_identity(identity, ids):
    if (
        type(identity) is not dict
        or identity.keys() != IDENTITY_KEYS
        or any(
            type(v) is not str or not re.fullmatch(r"[0-9a-f]{64}", v)
            for v in identity.values()
        )
    ):
        raise ValueError("invalid journal identity")
    if (
        type(ids) is not list
        or not 1 <= len(ids) <= 16
        or any(
            type(v) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", v)
            for v in ids
        )
        or len(set(ids)) != len(ids)
    ):
        raise ValueError("invalid selection order")


def boot_clock():
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    if not re.fullmatch(r"[0-9a-f-]{36}", boot):
        raise ValueError("boot identity unavailable")
    return boot, time.clock_gettime_ns(time.CLOCK_BOOTTIME)


class Journal:
    def __init__(self, path, identity, ids, *, create, budget_seconds=None):
        validate_identity(identity, ids)
        if budget_seconds is not None and (
            type(budget_seconds) is not int or not 1 <= budget_seconds <= 120
        ):
            raise ValueError("invalid journal budget")
        self.budget = None
        self.path = Path(path)
        self.identity = dict(identity)
        self.ids = list(ids)
        self.db = None
        self.lock = None
        if create:
            self.path.mkdir(mode=0o700)
        if (
            self.path.is_symlink()
            or not self.path.is_dir()
            or self.path.stat().st_mode & 0o077
        ):
            raise ValueError("journal requires private directory")
        try:
            self.lock = os.open(
                self.path / "lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600
            )
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            dbpath = self.path / "journal.sqlite"
            if dbpath.is_symlink() or (not create and not dbpath.is_file()):
                raise ValueError("missing or nonregular journal database")
            if create:
                fd = os.open(
                    dbpath, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600
                )
                os.close(fd)
            self.db = sqlite3.connect(dbpath)
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("PRAGMA journal_mode=DELETE")
            if create:
                if budget_seconds is not None:
                    boot, now = boot_clock()
                    self.budget = {
                        "boot": boot,
                        "start_ns": now,
                        "seconds": budget_seconds,
                    }
                with self.db:
                    self.db.execute("CREATE TABLE budget (payload TEXT NOT NULL)")
                    self.db.execute(
                        "INSERT INTO budget VALUES (?)", (encode(self.budget),)
                    )
                    self.db.execute("CREATE TABLE identity (payload TEXT NOT NULL)")
                    self.db.execute(
                        "CREATE TABLE events (seq INTEGER PRIMARY KEY, id TEXT NOT NULL, state TEXT NOT NULL, payload TEXT NOT NULL)"
                    )
                    self.db.execute(
                        "INSERT INTO identity VALUES (?)",
                        (encode({"identity": identity, "ids": ids}),),
                    )
                for directory in (self.path, self.path.parent):
                    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
                    try:
                        os.fsync(fd)
                    finally:
                        os.close(fd)
            expected = [(encode({"identity": identity, "ids": ids}),)]
            if self.db.execute("SELECT payload FROM identity").fetchall() != expected:
                raise ValueError("journal identity/order mismatch")
            has_budget = self.db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='budget'"
            ).fetchone()
            if has_budget:
                records = self.db.execute("SELECT payload FROM budget").fetchall()
                if len(records) != 1:
                    raise ValueError("invalid journal budget record")
                self.budget = json.loads(
                    records[0][0],
                    object_pairs_hook=rp.unique_object,
                    parse_constant=rp.reject_constant,
                )
            else:
                self.budget = None
            if self.budget is None:
                if budget_seconds is not None:
                    raise ValueError("journal budget mismatch")
            elif (
                type(self.budget) is not dict
                or set(self.budget) != {"boot", "start_ns", "seconds"}
                or type(self.budget["boot"]) is not str
                or type(self.budget["start_ns"]) is not int
                or self.budget["start_ns"] < 0
                or type(self.budget["seconds"]) is not int
                or self.budget["seconds"] != budget_seconds
            ):
                raise ValueError("journal budget mismatch")
            self.states()
        except BaseException:
            self.close()
            raise

    @classmethod
    def create(cls, path, identity, ids, *, budget_seconds=None):
        return cls(path, identity, ids, create=True, budget_seconds=budget_seconds)

    @classmethod
    def open(cls, path, identity, ids, *, budget_seconds=None):
        return cls(path, identity, ids, create=False, budget_seconds=budget_seconds)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        if self.db is not None:
            self.db.close()
            self.db = None
        if self.lock is not None:
            os.close(self.lock)
            self.lock = None

    def states(self):
        result = []
        events = self.db.execute(
            "SELECT seq,id,state,payload FROM events ORDER BY seq LIMIT 33"
        ).fetchall()
        active = None
        for index, (seq, name, state, payload) in enumerate(events, 1):
            if seq != index or len(payload.encode()) > MAX_ENTRY_BYTES:
                raise ValueError("invalid journal sequence or size")
            entry = json.loads(
                payload,
                object_pairs_hook=rp.unique_object,
                parse_constant=rp.reject_constant,
            )
            if (
                type(entry) is not dict
                or entry.get("id") != name
                or entry.get("state") != state
            ):
                raise ValueError("journal entry mismatch")
            if active is None:
                if (
                    len(result) >= len(self.ids)
                    or name != self.ids[len(result)]
                    or state != "started_unknown"
                    or set(entry) != {"id", "state"}
                    or (result and result[-1]["state"] != "received")
                ):
                    raise ValueError("invalid start transition")
                active = name
                continue
            if name != active or state not in TERMINAL:
                raise ValueError("invalid terminal transition")
            result.append(entry)
            active = None
        if active is not None:
            result.append({"id": active, "state": "started_unknown"})
        return result

    def append(self, name, entry):
        payload = encode(entry)
        if len(payload.encode()) > MAX_ENTRY_BYTES:
            raise ValueError("journal entry exceeds limit")
        with self.db:
            self.db.execute(
                "INSERT INTO events (id,state,payload) VALUES (?,?,?)",
                (name, entry["state"], payload),
            )

    def remaining(self):
        if self.budget is None:
            return float("inf")
        boot, now = boot_clock()
        start = self.budget["start_ns"]
        if boot != self.budget["boot"] or now < start:
            return 0
        return max(0, self.budget["seconds"] - (now - start) / 1_000_000_000)

    def start(self, name):
        states = self.states()
        if (
            len(states) >= len(self.ids)
            or name != self.ids[len(states)]
            or any(e["state"] != "received" for e in states)
        ):
            raise ValueError("selection is not untouched next input")
        self.append(name, {"id": name, "state": "started_unknown"})

    def finish(self, name, entry):
        states = self.states()
        if (
            not states
            or states[-1] != {"id": name, "state": "started_unknown"}
            or entry.get("id") != name
            or entry.get("state") not in TERMINAL
        ):
            raise ValueError("selection has no active start")
        self.append(name, entry)


def execute(value, reader, store):
    compiled = rp.compile_plan(value)
    selections = compiled["plan"]["selections"]
    if store.ids != [s["id"] for s in selections] or any(
        store.identity[k] != compiled[k] for k in ("plan_sha256", "catalog_sha256")
    ):
        raise ValueError("compiled plan differs from journal")
    catalog = science.source_capabilities.catalog(
        science.FIELDS, science.MAX_BYTES, science.MAX_WINDOW_DAYS
    )
    inputs = store.states()
    # Validate the entire retained prefix before any new read.
    for entry, selection in zip(inputs, selections):
        if entry["state"] == "received":
            sha = executor.check_receipt(
                entry["receipt"], selection, catalog[selection["source"]]
            )
            if (
                sha != entry.get("receipt_sha256")
                or entry.get("coverage") != entry["receipt"]["coverage"]
            ):
                raise ValueError("retained receipt hash/coverage mismatch")
        elif set(entry) != {"id", "state"}:
            raise ValueError("failure entry contains unexpected data")
    status = "INPUTS_REQUIRE_REVIEW"
    for selection, read in zip(
        selections[len(inputs) :], compiled["reads"][len(inputs) :], strict=True
    ):
        if inputs and inputs[-1]["state"] != "received":
            break
        if store.remaining() <= 0:
            status = "BUDGET_EXHAUSTED"
            break
        name = selection["id"]
        store.start(name)
        entry = executor.attempt(selection, read, catalog[selection["source"]], reader)
        store.finish(name, entry)
        inputs.append(entry)
    if inputs and inputs[-1]["state"] == "started_unknown":
        status = "INTERRUPTED_UNKNOWN"
    elif inputs and inputs[-1]["state"] != "received":
        status = "READ_FAILED"
    inputs.extend(
        {"id": s["id"], "state": "not_run"} for s in selections[len(inputs) :]
    )
    return {
        "schema_version": 1,
        "status": status,
        "plan": compiled["plan"],
        "plan_sha256": compiled["plan_sha256"],
        "catalog_sha256": compiled["catalog_sha256"],
        "source_sha256": store.identity["source_sha256"],
        "inputs": inputs,
        "method_validation": "not_checked",
        "inference": "NONE",
    }
