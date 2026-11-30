"""Offline OMNI relaxation input screen; no fitting or source reads."""

from datetime import timedelta
from itertools import pairwise

from scripts import research_execute as ex
from scripts import research_plan as rp
from scripts import science_read as science


def partition(rows, warmup, state):
    segments = []
    scored = []
    previous, length = state
    for row in sorted(rows, key=lambda row: ex.utc(row["interval_start"])):
        stamp = ex.utc(row["interval_start"])
        if any(row[k] is None for k in ("bz", "speed", "dst")):
            previous, length = None, 0
            continue
        if previous is None or stamp - previous != timedelta(hours=1):
            length = 0
            segments.append([])
        elif not segments:
            segments.append([])
        segments[-1].append(row)
        if length >= warmup:
            scored.append(row)
        length += 1
        previous = stamp
    return segments, scored, (previous, length)


def summarize(receipt, warmup, state):
    rows = receipt["rows"]
    segments, scored, state = partition(rows, warmup, state)
    valid = sum(map(len, segments))
    raw_min = min((r["dst"] for r in rows if r["dst"] is not None), default=None)
    scored_min = min((r["dst"] for r in scored), default=None)
    return {
        "segment_lengths": list(map(len, segments)),
        "missing_rows": receipt["expected_rows"] - valid,
        "warmup_excluded": valid - len(scored),
        "scored_rows": len(scored),
        "raw_dst_min": raw_min,
        "scored_dst_min": scored_min,
        "min_excluded": raw_min is not None
        and (scored_min is None or scored_min > raw_min),
    }, state


def screen(result, train_ids, holdout_ids, warmup_hours):
    """Revalidate existing receipts and expose selection losses before fitting."""
    if type(warmup_hours) is not int or not 0 <= warmup_hours <= 744:
        raise ValueError("invalid warmup")
    if result.get("status") != "INPUTS_REQUIRE_REVIEW":
        raise ValueError("input execution incomplete")
    compiled = rp.compile_plan(result["plan"])
    for key in ("plan_sha256", "catalog_sha256"):
        if result.get(key) != compiled[key]:
            raise ValueError("plan or catalog identity mismatch")
    selections = compiled["plan"]["selections"]
    ids = [s["id"] for s in selections]
    if (
        type(train_ids) is not list
        or type(holdout_ids) is not list
        or not train_ids
        or not holdout_ids
        or train_ids + holdout_ids != ids
    ):
        raise ValueError("split must partition selections in order")
    if any(ex.utc(a["end"]) > ex.utc(b["start"]) for a, b in pairwise(selections)):
        raise ValueError("overlapping or unordered windows")
    catalog = science.source_capabilities.catalog(
        science.FIELDS, science.MAX_BYTES, science.MAX_WINDOW_DAYS
    )
    windows = []
    state = (None, 0)
    for selection, entry in zip(selections, result["inputs"], strict=True):
        if (
            selection["source"] != "nasa-omni-hourly"
            or set(selection["options"]["fields"]) != {"bz", "speed", "dst"}
            or entry["id"] != selection["id"]
            or entry["state"] != "received"
        ):
            raise ValueError("invalid method input")
        receipt = entry["receipt"]
        sha = ex.check_receipt(receipt, selection, catalog[selection["source"]])
        if sha != entry["receipt_sha256"] or receipt["coverage"] != entry["coverage"]:
            raise ValueError("receipt identity mismatch")
        if entry["id"] == holdout_ids[0]:
            state = (None, 0)
        summary, state = summarize(receipt, warmup_hours, state)
        windows.append(
            {
                "id": entry["id"],
                "partition": "train" if entry["id"] in train_ids else "holdout",
                "receipt_sha256": sha,
                **summary,
            }
        )
    return {
        "schema_version": 1,
        "method": "omni-relaxation-input-screen-v1",
        "status": "INPUTS_REQUIRE_REVIEW"
        if all(
            any(w["scored_rows"] for w in windows if w["partition"] == group)
            for group in ("train", "holdout")
        )
        else "INSUFFICIENT_INPUTS",
        "inference": "NONE",
        "plan_sha256": compiled["plan_sha256"],
        "input_sha256": rp.digest(result),
        "warmup_hours": warmup_hours,
        "windows": windows,
    }
