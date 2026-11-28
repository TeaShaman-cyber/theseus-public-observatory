"""Compile a bounded research plan; never execute a source read or method."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timedelta

if __package__:
    from . import science_read as science
    from .magnetic_read import validate_window
else:
    import science_read as science
    from magnetic_read import validate_window


MAX_INPUT_BYTES = 65536
MAX_SELECTIONS = 16
PLAN_KEYS = {
    "schema_version",
    "question",
    "hypothesis",
    "method",
    "controls",
    "stop_rule",
    "selections",
}
SELECTION_KEYS = {"id", "source", "start", "end", "options"}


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


def require_keys(value, keys, label):
    if type(value) is not dict or value.keys() != keys:
        raise ValueError(f"invalid {label} keys")


def require_text(value, label):
    if type(value) is not str or not value.strip() or len(value) > 4096:
        raise ValueError(f"invalid {label} text")
    # Reject unpaired Unicode surrogates rather than preserving invalid text.
    value.encode("utf-8")
    return value


def normalize_options(source, options, capabilities):
    spec = capabilities["options"]
    if type(options) is not dict or not options.keys() <= spec.keys():
        raise ValueError("unsupported selection options")
    result = {}
    for name, rule in spec.items():
        if name not in options and rule.get("required"):
            raise ValueError(f"missing required option: {name}")
        if name not in options and "default" not in rule:
            continue
        value = options.get(name, rule.get("default"))
        if name == "fields":
            if type(value) is not list or not all(type(x) is str for x in value):
                raise ValueError("fields must be a list of strings")
            result[name] = science.selected(value)
            continue
        if name == "bbox":
            if (
                type(value) is not list
                or len(value) != 4
                or any(
                    type(x) not in (int, float) or not -180 <= x <= 180 for x in value
                )
            ):
                raise ValueError("bbox must contain four finite coordinates")
            result[name] = [float(x) for x in value]
            continue
        expected_type = int if name == "sensor" else str
        if type(value) is not expected_type or value not in rule["choices"]:
            raise ValueError(f"invalid {source} option: {name}")
        result[name] = value
    return result


def check_window(source, window, options, caps):
    if window.stop - window.begin > timedelta(hours=caps["max_window_hours"]):
        raise ValueError("window exceeds source limit")
    bounds = caps["archive_bounds"]
    if bounds and not (
        datetime.fromisoformat(bounds["start"])
        <= window.begin
        < window.stop
        <= datetime.fromisoformat(bounds["end"])
    ):
        raise ValueError("window outside admitted archive bounds")
    if caps["single_calendar_month"] and (
        window.begin.strftime("%Y-%m")
        != (window.stop - datetime.resolution).strftime("%Y-%m")
    ):
        raise ValueError("one calendar month per selection")
    if source == "intermagnet-minute":
        validate_window(window.begin, window.stop)
    if source == "wglc-daily-density":
        if window.begin.hour or window.stop.hour:
            raise ValueError("WGLC requires whole UTC days")
        science.Selection(window.begin.date(), window.stop.date(), *options["bbox"])


def compile_selection(request, catalog):
    require_keys(request, SELECTION_KEYS, "selection")
    name = request["id"]
    if type(name) is not str or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", name
    ):
        raise ValueError("invalid selection id")
    source = request["source"]
    if type(source) is not str or source not in catalog:
        raise ValueError("unknown source")
    caps = catalog[source]
    if any(type(request[k]) is not str for k in ("start", "end")):
        raise ValueError("window bounds must be UTC strings")
    window = science.Window(request["start"], request["end"])
    options = normalize_options(source, request["options"], caps)
    check_window(source, window, options, caps)
    argv = [
        "scripts/science_read.py",
        source,
        "--start",
        window.start,
        "--end",
        window.end,
    ]
    for key, value in options.items():
        argv.extend(
            ["--" + key, *map(str, value if isinstance(value, list) else [value])]
        )
    normalized = {**request, "options": options}
    read = {
        "id": name,
        "argv": argv,
        "coverage": "unknown",
        "access": caps["access"],
        "redistribution": caps["redistribution"],
        "time_semantics": caps["time_semantics"],
        "max_response_bytes": caps["max_response_bytes"],
        "max_transfer_bytes": caps["max_transfer_bytes"],
        "max_requests": caps["max_requests"],
    }
    return normalized, read


def compile_plan(value):
    require_keys(value, PLAN_KEYS, "plan")
    if type(value["schema_version"]) is not int or value["schema_version"] != 1:
        raise ValueError("unsupported plan schema version")
    for key in ("question", "hypothesis", "method", "stop_rule"):
        require_text(value[key], key)
    controls = value["controls"]
    if type(controls) is not list or not 1 <= len(controls) <= 16:
        raise ValueError("one to sixteen controls required")
    for control in controls:
        require_text(control, "control")
    requests = value["selections"]
    if type(requests) is not list or not 1 <= len(requests) <= MAX_SELECTIONS:
        raise ValueError("one to sixteen selections required")
    catalog = science.source_capabilities.catalog(
        science.FIELDS, science.MAX_BYTES, science.MAX_WINDOW_DAYS
    )
    selections, reads = [], []
    seen = set()
    for request in requests:
        normalized, read = compile_selection(request, catalog)
        if normalized["id"] in seen:
            raise ValueError("duplicate selection id")
        seen.add(normalized["id"])
        selections.append(normalized)
        reads.append(read)
    plan = {**value, "controls": list(controls), "selections": selections}
    return {
        "schema_version": 1,
        "status": "SELECTIONS_VALIDATED",
        "availability": "not_checked",
        "method_validation": "not_checked",
        "inference": "NONE",
        "plan": plan,
        "plan_sha256": digest(plan),
        "catalog_sha256": digest(catalog),
        "reads": reads,
    }


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def reject_constant(_):
    raise ValueError("nonfinite JSON constant")


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        if len(raw) > MAX_INPUT_BYTES:
            raise ValueError("plan exceeds input byte limit")
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=unique_object,
            parse_constant=reject_constant,
        )
        result = compile_plan(value)
        print(json.dumps(result, allow_nan=False))
        return 0
    except (ValueError, OverflowError, RecursionError) as exc:
        print(f"invalid research plan: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
