"""Bounded regional summaries of FMI TROPOMI daily SIF; no raw mirror."""

import argparse
from datetime import date, datetime, timedelta, timezone
import gzip
import hashlib
import io
import json
import math
from statistics import median
from urllib.error import HTTPError
from urllib.request import build_opener

from .schumann_read import NoRedirect

BASE = "https://tropomi-sif-l3.data.lit.fmi.fi/S5P_OFFL_L3_SIF_dailycomposite_"
INFO = "https://sampo.fmi.fi/tropomi_l3/info.php"
REGIONS = {
    "Amazon": (-5, 0, -65, -60),
    "Congo": (-2, 2, 20, 25),
    "SE_Australia": (-35, -30, 145, 150),
}
UNITS = "mW/m2/sr/nm"
MAX_COMPRESSED = 60_000_000
MAX_EXPANDED = 400_000_000
MIN_MATCHED = 100
EPOCH = datetime(2000, 1, 1, tzinfo=timezone.utc)


def days(start, end):
    if not date(2018, 4, 30) <= start < end or (end - start).days > 8:
        raise ValueError("choose 1–8 days from 2018-04-30 onward; end exclusive")
    return [start + timedelta(days=i) for i in range((end - start).days)]


def summarize_cells(cells, total):
    return {
        "valid_cells": len(cells),
        "total_cells": total,
        "median_sif": median(v[0] for v in cells.values()) if cells else None,
        "median_uncertainty": median(v[1] for v in cells.values()) if cells else None,
    }


def compare_cells(before, after, min_cells=MIN_MATCHED):
    common = before.keys() & after.keys()
    return {
        "matched_cells": len(common),
        "median_delta": median(after[k][0] - before[k][0] for k in common)
        if len(common) >= min_cells
        else None,
    }


def decode_grid(raw, day):
    # Optional scientific reader dependencies; not required by the site.
    import numpy as np
    from scipy.io import netcdf_file

    if not 0 < len(raw) <= MAX_COMPRESSED:
        raise ValueError("SIF compressed response size")
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        expanded = stream.read(MAX_EXPANDED + 1)
    if len(expanded) > MAX_EXPANDED or not expanded.startswith(b"CDF\x01"):
        raise ValueError("unsupported or excessive SIF grid")
    with netcdf_file(io.BytesIO(expanded), "r", mmap=False) as ds:
        if ds.dimensions != {"time": 1, "latitude": 3600, "longitude": 3600}:
            raise ValueError("unexpected FMI grid dimensions")
        v = ds.variables
        history = ds._attributes.get("history", b"")
        if b"solar_induced_fluorescence_validity>50" not in history:
            raise ValueError("SIF validity selection changed")
        for field in (
            "solar_induced_fluorescence",
            "solar_induced_fluorescence_uncertainty",
            "weight",
        ):
            if v[field].dimensions != ("time", "latitude", "longitude") or v[
                field
            ].shape != (1, 3600, 3600):
                raise ValueError("invalid SIF variable shape")
        for field in (
            "solar_induced_fluorescence",
            "solar_induced_fluorescence_uncertainty",
        ):
            if v[field].units != UNITS.encode():
                raise ValueError("SIF units changed")
        coords = []
        for field, lower, spacing, units in (
            ("latitude", -90, 0.05, b"degree_north"),
            ("longitude", -180, 0.1, b"degree_east"),
        ):
            axis = v[field].data.astype(float)
            expected = lower + (np.arange(3600) + 0.5) * spacing
            if (
                axis.shape != (3600,)
                or v[field].units != units
                or not np.allclose(axis, expected, rtol=0, atol=0.00005)
            ):
                raise ValueError("SIF coordinates changed")
            coords.append(axis)
        lat, lon = coords
        support = []
        for field in ("datetime_start", "datetime_stop"):
            if v[field].shape != (1,) or v[field].units != b"days since 2000-01-01":
                raise ValueError("SIF time units changed")
            value = float(v[field].data[0])
            if not math.isfinite(value):
                raise ValueError("invalid SIF temporal support")
            support.append(EPOCH + timedelta(days=value))
        if not (
            day <= support[0].date() <= day + timedelta(days=1)
            and support[0] < support[1]
            and support[1].date() <= day + timedelta(days=1)
        ):
            raise ValueError("unexpected SIF daily support")
        grid = hashlib.sha256(
            lat.astype(">f8").tobytes() + lon.astype(">f8").tobytes()
        ).hexdigest()
        regions = {}
        for name, (south, north, west, east) in REGIONS.items():
            i = np.flatnonzero((lat >= south) & (lat < north))
            j = np.flatnonzero((lon >= west) & (lon < east))
            ix = np.ix_(i, j)
            value = v["solar_induced_fluorescence"].data[0][ix].astype(float)
            err = v["solar_induced_fluorescence_uncertainty"].data[0][ix].astype(float)
            weight = v["weight"].data[0][ix].astype(float)
            valid = (
                np.isfinite(value)
                & np.isfinite(err)
                & (err >= 0)
                & np.isfinite(weight)
                & (weight > 0)
            )
            cells = {
                int(a) * 3600 + int(b): (float(value[p, q]), float(err[p, q]))
                for p, q in zip(*np.nonzero(valid), strict=True)
                for a, b in [(i[p], j[q])]
            }
            regions[name] = (cells, int(value.size))
        return regions, grid, [t.isoformat() for t in support]


def read_sif(start, end):
    selected = days(start, end)
    rows = []
    changes = []
    previous = None
    grid_identity = None
    for day in selected:
        url = BASE + day.strftime("%Y%m%d") + ".nc.gz"
        row = {"date_label": day.isoformat(), "url": url}
        try:
            with build_opener(NoRedirect).open(url, timeout=25) as f:
                raw = f.read(MAX_COMPRESSED + 1)
        except HTTPError as exc:
            if exc.code != 404:
                raise
            rows.append({**row, "outcome": "not_available"})
            previous = None
            continue
        regions, grid, support = decode_grid(raw, day)
        if grid_identity is not None and grid != grid_identity:
            raise ValueError("inconsistent SIF grid identity")
        grid_identity = grid
        rows.append(
            {
                **row,
                "outcome": "available",
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "response_bytes": len(raw),
                "global_support": support,
                "regions": {
                    name: summarize_cells(cells, total)
                    for name, (cells, total) in regions.items()
                },
            }
        )
        if previous is not None:
            changes.append(
                {
                    "from": (day - timedelta(days=1)).isoformat(),
                    "to": day.isoformat(),
                    "regions": {
                        name: compare_cells(previous[name][0], regions[name][0])
                        for name in REGIONS
                    },
                }
            )
        previous = regions
    return {
        "source": "fmi-tropomi-sif-l3-daily",
        "source_info": INFO,
        "units": UNITS,
        "region_bounds_south_north_west_east": REGIONS,
        "minimum_matched_cells": MIN_MATCHED,
        "grid_sha256": grid_identity,
        "rows": rows,
        "adjacent_changes": changes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, required=True)
    args = parser.parse_args()
    print(json.dumps(read_sif(args.start, args.end), allow_nan=False))


if __name__ == "__main__":
    main()
