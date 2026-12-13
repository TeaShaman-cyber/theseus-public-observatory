"""Bounded public particle-observation readers; no mirroring or scheduler."""

from datetime import date, datetime, timedelta, timezone
from html import unescape
import argparse
import hashlib
import json
import math
import re
from urllib.parse import urlencode
from urllib.request import build_opener

from .magnetic_read import NoRedirect

NMDB = "https://www.nmdb.eu/nest/draw_graph.php"
SUPERK = "https://www-sk.icrr.u-tokyo.ac.jp/sk/publications/data/sksolartimevariation5804d.txt"
SUPERK_SHA = "f29bfd099e5340e38a5077a676725d319bb759c0b05f76b64930ad2e3a08a46b"
STATIONS = ("OULU", "APTY", "JUNG", "SOPO")
MAX_BODY = 2_000_000


def bounds(start, end, stations):
    if not 1 <= (end - start).days <= 8:
        raise ValueError("require 1–8 whole UTC days")
    if (
        not stations
        or len(set(stations)) != len(stations)
        or not set(stations) <= set(STATIONS)
    ):
        raise ValueError("unsupported or repeated station")


def nmdb_url(start, end, stations, step=0):
    bounds(start, end, stations)
    if step not in (0, 2):
        raise ValueError("resolution must be best (0) or two minutes")
    params = [
        ("formchk", 1),
        ("output", "ascii"),
        ("tabchoice", "ori"),
        ("dtype", "corr_for_efficiency"),
        ("date_choice", "bydate"),
        ("tresolution", step),
        ("yunits", 0),
    ]
    for prefix, day, hour, minute in (
        ("start", start, 0, 0),
        ("end", end - timedelta(days=1), 23, 59),
    ):
        params.extend(
            (prefix + "_" + k, v)
            for k, v in (
                ("year", day.year),
                ("month", day.month),
                ("day", day.day),
                ("hour", hour),
                ("min", minute),
            )
        )
    params.extend(("stations[]", s) for s in stations)
    return NMDB + "?" + urlencode(params)


def metadata(text, key):
    values = re.findall(r"^#\s*" + re.escape(key) + r":\s*(.*?)\s*$", text, re.M)
    if len(values) != 1:
        raise ValueError("missing or ambiguous NMDB metadata: " + key)
    return values[0]


def resolution(text):
    averaging = metadata(text, "AVERAGING")
    field_text = (
        metadata(text, "ORIGINAL RES")
        if averaging == "No"
        else averaging.removeprefix("Yes / ")
    )
    match = re.fullmatch(r"(\d+) min", field_text)
    if not match or (averaging != "No" and not averaging.startswith("Yes / ")):
        raise ValueError("unsupported averaging")
    step = int(match[1])
    if step not in (1, 2, 5, 10, 30, 60):
        raise ValueError("unexpected resolution")
    return step


def parse_nmdb(raw, start, end, stations):
    bounds(start, end, stations)
    if not 0 < len(raw) <= MAX_BODY:
        raise ValueError("invalid NMDB response size")
    blocks = re.findall(
        r"<pre(?:\s[^>]*)?>(.*?)</pre>", raw.decode("utf-8"), re.S | re.I
    )
    if len(blocks) != 1:
        raise ValueError("unexpected NMDB ASCII envelope")
    text = unescape(re.sub(r"<[^>]+>", "", blocks[0]))
    if (
        metadata(text, "NMDB TABLE") != "original"
        or metadata(text, "DATA TYPE") != "corr_for_efficiency"
        or "Timestamps always correspond to the beginning of the time interval"
        not in text
    ):
        raise ValueError("unexpected NMDB product")
    step = resolution(text)
    names = metadata(text, "STATION").split(", ")
    if len(names) != len(stations) or set(names) != set(stations):
        raise ValueError("unexpected NMDB stations")
    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.startswith("#")
    ]
    if not lines or lines[0].split() != names:
        raise ValueError("station column mismatch")
    begin = datetime.combine(start, datetime.min.time(), timezone.utc)
    stop = datetime.combine(end, datetime.min.time(), timezone.utc)
    delta = timedelta(minutes=step)
    header_start = datetime.strptime(
        metadata(text, "START TIME"), "%Y-%m-%d %H:%M:%S UTC"
    ).replace(tzinfo=timezone.utc)
    header_end = datetime.strptime(
        metadata(text, "END TIME"), "%Y-%m-%d %H:%M:%S UTC"
    ).replace(tzinfo=timezone.utc)
    if not begin <= header_start <= header_end < stop:
        raise ValueError("NMDB response bounds")
    rows = []
    previous = None
    for line in lines[1:]:
        stamp, *tokens = line.split(";")
        if len(tokens) != len(names) or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:00", stamp
        ):
            raise ValueError("invalid NMDB row")
        t = datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc)
        if (
            not header_start <= t <= header_end
            or t + delta > stop
            or (t - begin) % delta
            or (previous is not None and t <= previous)
        ):
            raise ValueError("invalid NMDB time grid")
        previous = t
        rates = {}
        for name, field_text in zip(names, tokens, strict=True):
            field_text = field_text.strip()
            v = None if field_text == "null" else float(field_text)
            if v is not None and (not math.isfinite(v) or v < 0):
                raise ValueError("invalid rate")
            rates[name] = v
        rows.append(
            {
                "interval_start": t.isoformat(),
                "interval_end": (t + delta).isoformat(),
                "rates": rates,
            }
        )
    if not rows:
        raise ValueError("empty NMDB data")
    return {
        "source": "nmdb-original-efficiency-corrected",
        "units": "counts/s (NEST yunits=0)",
        "sha256": hashlib.sha256(raw).hexdigest(),
        "response_bytes": len(raw),
        "step_minutes": step,
        "expected_bins": (stop - begin) // delta,
        "valid_bins": {
            name: sum(row["rates"][name] is not None for row in rows) for name in names
        },
        "rows": rows,
    }


def parse_superk(raw):
    if not 0 < len(raw) <= MAX_BODY:
        raise ValueError("invalid Super-K response size")
    rows = []
    previous = None
    fields = (
        "flux",
        "error_upper",
        "error_lower",
        "distance_squared_au2",
        "corrected_flux",
        "corrected_error_upper",
        "corrected_error_lower",
    )
    for line in raw.decode("utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        tokens = line.split()
        if len(tokens) != 10:
            raise ValueError("invalid Super-K row width")
        mean, before, after = map(int, tokens[:3])
        values = list(map(float, tokens[3:]))
        if (
            min(before, after) <= 0
            or (previous is not None and mean <= previous)
            or not all(math.isfinite(v) for v in values)
            or any(v < 0 for v in values)
            or values[3] <= 0
        ):
            raise ValueError("invalid Super-K support or measurement")
        previous = mean
        rows.append(
            {
                "mean_epoch_s": mean,
                "start_epoch_s": mean - before,
                "end_epoch_s": mean + after,
                **dict(zip(fields, values, strict=True)),
            }
        )
    if not rows:
        raise ValueError("empty Super-K archive")
    return {
        "source": "super-k-solar-neutrino-1996-2018",
        "units": "10^6 cm^-2 s^-1",
        "sha256": hashlib.sha256(raw).hexdigest(),
        "response_bytes": len(raw),
        "rows": rows,
    }


def fetch(url):
    with build_opener(NoRedirect).open(url, timeout=25) as f:
        raw = f.read(MAX_BODY + 1)
    if len(raw) > MAX_BODY:
        raise ValueError("response exceeds bound")
    return raw


def read_nmdb(start, end, stations, step=0):
    url = nmdb_url(start, end, stations, step)
    return {
        "url": url,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        **parse_nmdb(fetch(url), start, end, stations),
    }


def read_superk():
    raw = fetch(SUPERK)
    if hashlib.sha256(raw).hexdigest() != SUPERK_SHA:
        raise ValueError("Super-K archive revision changed")
    return {
        "url": SUPERK,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        **parse_superk(raw),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="source", required=True)
    nm = sub.add_parser("nmdb")
    nm.add_argument("--start", type=date.fromisoformat, required=True)
    nm.add_argument("--end", type=date.fromisoformat, required=True)
    nm.add_argument("--stations", nargs="+", choices=STATIONS, default=list(STATIONS))
    nm.add_argument("--step", type=int, choices=(0, 2), default=0)
    sub.add_parser("superk")
    args = parser.parse_args()
    report = (
        read_nmdb(args.start, args.end, args.stations, args.step)
        if args.source == "nmdb"
        else read_superk()
    )
    print(json.dumps(report, allow_nan=False))


if __name__ == "__main__":
    main()
