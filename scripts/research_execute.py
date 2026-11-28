"""Sequential research input execution against an explicitly supplied reader.

The reader is a trusted adapter to the existing science CLI contract, not
an arbitrary command executor. No network or method runs on import.
"""

from __future__ import annotations

import copy
from datetime import datetime, timedelta

if __package__:
    from . import research_plan as rp
    from . import science_read as science
    from .wglc_read import axes
else:
    import research_plan as rp
    import science_read as science
    from wglc_read import axes


def read_from_science_cli(argv):
    """Explicit trusted adapter to the existing parser and readers."""
    if not argv or argv[0] != "scripts/science_read.py":
        raise ValueError("unexpected reader entrypoint")
    return science.run(argv[1:])


def utc(value):
    if type(value) is not str:
        raise ValueError("missing row timestamp")
    dt = datetime.fromisoformat(value)
    if dt.utcoffset() != timedelta(0):
        raise ValueError("row timestamp must be UTC")
    return dt


def regular_grid(selection, begin, stop):
    """Expected support from admitted selection, not from claimed coverage."""
    source = selection["source"]
    if source == "schumann-sierra-nevada":
        return None
    if source == "wglc-daily-density":
        q = science.Selection(begin.date(), stop.date(), *selection["options"]["bbox"])
        t, y, x = axes(q)
        return {
            (begin + timedelta(days=d), -89.75 + lat * 0.5, -179.75 + lon * 0.5)
            for d in range(t.stop - t.start)
            for lat in range(y.start, y.stop)
            for lon in range(x.start, x.stop)
        }
    if source == "gfz-kp-ap":
        return {
            (begin + timedelta(hours=h),)
            for h in range((stop - begin) // timedelta(hours=1))
            if (begin + timedelta(hours=h)).hour % 3 == 0
            and begin + timedelta(hours=h + 3) <= stop
        }
    step = {
        "nasa-omni-hourly": 60,
        "intermagnet-minute": 1,
        "schumann-nck-frequency": 30,
    }[source]
    delta = timedelta(minutes=step)
    return {(begin + delta * i,) for i in range((stop - begin) // delta)}


def check_rows(rows, selection, fields, grid, begin, stop):
    seen = set()
    source = selection["source"]
    points = source in ("schumann-nck-frequency", "schumann-sierra-nevada")
    for row in rows:
        if not fields <= row.keys():
            raise ValueError("measurement fields missing")
        if any(row[k] is not None and type(row[k]) not in (int, float) for k in fields):
            raise ValueError("invalid measurement type")
        if points:
            tag = utc(row.get("sample_at"))
            if not begin <= tag < stop:
                raise ValueError("sample outside window")
        else:
            tag = utc(row.get("interval_start"))
            minutes = {
                "nasa-omni-hourly": 60,
                "gfz-kp-ap": 180,
                "intermagnet-minute": 1,
                "wglc-daily-density": 1440,
            }[source]
            end = utc(row.get("interval_end"))
            if not begin <= tag < end <= stop or end - tag != timedelta(
                minutes=minutes
            ):
                raise ValueError("interval outside support")
        key = (tag,)
        if source == "wglc-daily-density":
            lat, lon = row.get("latitude"), row.get("longitude")
            if type(lat) not in (int, float) or type(lon) not in (int, float):
                raise ValueError("invalid cell coordinates")
            key += (lat, lon)
        if key in seen or (grid is not None and key not in grid):
            raise ValueError("duplicate or off-grid measurement")
        seen.add(key)


def check_coverage(receipt, selection, caps):
    rows, missing = receipt["rows"], receipt.get("missing")
    coverage = receipt.get("coverage")
    fields = set(selection["options"].get("fields", caps["fields"]))
    # Sierra's reader counts missing frequency channels, not fit/amplitude fields.
    counted = (
        {k for k in fields if k.endswith("_hz")}
        if selection["source"] == "schumann-sierra-nevada"
        else fields
    )
    if coverage not in ("complete", "partial", "unknown"):
        raise ValueError("invalid coverage")
    if (
        type(missing) is not dict
        or missing.keys() != counted
        or any(type(count) is not int or count < 0 for count in missing.values())
    ):
        raise ValueError("invalid missing counts")
    begin, stop = (utc(selection[k]) for k in ("start", "end"))
    grid = regular_grid(selection, begin, stop)
    check_rows(rows, selection, fields, grid, begin, stop)
    expected = receipt.get("expected_rows")
    if selection["source"] == "schumann-sierra-nevada":
        if coverage != "unknown":
            raise ValueError("Sierra coverage not established")
        expected = len(rows)
    elif type(expected) is not int or expected != len(grid):
        raise ValueError("invalid expected rows")
    if any(
        missing[k] != expected - sum(row[k] is not None for row in rows)
        for k in counted
    ):
        raise ValueError("missing counts disagree with rows")
    if coverage == "complete" and (
        not rows or expected != len(rows) or any(missing.values())
    ):
        raise ValueError("inconsistent complete coverage")
    if selection["source"] == "nasa-omni-hourly":
        allowed = set(caps["fields"])
        if any((row.keys() & allowed) != fields for row in rows):
            raise ValueError("OMNI field selection mismatch")


def check_receipt(receipt, selection, caps):
    if type(receipt) is not dict:
        raise ValueError("receipt must be an object")
    if (
        receipt.get("source") != selection["source"]
        or receipt.get("route") != caps["route"]
    ):
        raise ValueError("source or route mismatch")
    if receipt.get("window") != {k: selection[k] for k in ("start", "end")}:
        raise ValueError("window mismatch")
    rows = receipt.get("rows")
    if type(rows) is not list or any(type(row) is not dict for row in rows):
        raise ValueError("invalid rows")
    if rp.digest(rows) != receipt.get("slice_sha256"):
        raise ValueError("slice digest mismatch")
    check_coverage(receipt, selection, caps)
    for name in ("station", "quality", "sensor"):
        if name in selection["options"] and (
            type(receipt.get(name)) is not type(selection["options"][name])
            or receipt[name] != selection["options"][name]
        ):
            raise ValueError("selection option mismatch")
    # Bind the entire receipt as well as the existing normalized row digest.
    return rp.digest(receipt)


def execute(plan, reader):
    """Recompile and run each selection once via a caller-owned trusted reader.

    Partial and unknown coverage are preserved, never promoted to verified
    usable inputs. A transport or receipt failure stops subsequent reads.
    The receipt is not proof of the reader's identity or scientific validity.
    """
    compiled = rp.compile_plan(plan)
    catalog = science.source_capabilities.catalog(
        science.FIELDS, science.MAX_BYTES, science.MAX_WINDOW_DAYS
    )
    inputs = []
    failed = False
    for selection, read in zip(
        compiled["plan"]["selections"], compiled["reads"], strict=True
    ):
        entry = {"id": selection["id"]}
        if failed:
            entry["state"] = "not_run"
        else:
            try:
                receipt = copy.deepcopy(reader(list(read["argv"])))
            except (Exception, SystemExit):
                entry["state"] = "read_failed"
                failed = True
            else:
                try:
                    sha = check_receipt(
                        receipt, selection, catalog[selection["source"]]
                    )
                except (ValueError, TypeError, OverflowError, RecursionError):
                    entry["state"] = "invalid_receipt"
                    failed = True
                else:
                    entry.update(
                        state="received",
                        receipt=receipt,
                        receipt_sha256=sha,
                        coverage=receipt["coverage"],
                    )
        inputs.append(entry)
    return {
        "schema_version": 1,
        "status": "READ_FAILED" if failed else "INPUTS_REQUIRE_REVIEW",
        "plan": compiled["plan"],
        "plan_sha256": compiled["plan_sha256"],
        "catalog_sha256": compiled["catalog_sha256"],
        "inputs": inputs,
        "method_validation": "not_checked",
        "inference": "NONE",
    }
