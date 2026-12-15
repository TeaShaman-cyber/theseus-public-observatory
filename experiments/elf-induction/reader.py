"""Bounded ISEE induction CDF timing/spectral diagnostic, not SR mode fitting."""

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import tempfile
from urllib.request import build_opener, HTTPRedirectHandler

import numpy as np

BASE = "https://ergsc.isee.nagoya-u.ac.jp/data/ergsc/ground/geomag/isee/induction/"
STATIONS = ("ath", "hus", "rik")
FS = 64
STEP_NS = 15_625_000
WINDOW = FS * 20
MIN_WINDOWS = 10
MAX_BYTES = 8 * 1024 * 1024


def spectrum(epoch_ns, voltage, frequency, gain):
    """Return one-sided diagnostic PSD on exact-grid windows only."""
    t, x, f, g = map(np.asarray, (epoch_ns, voltage, frequency, gain))
    if (
        t.ndim != 1
        or not np.issubdtype(t.dtype, np.integer)
        or not 0 < len(t) <= FS * 3600
        or len(t) % WINDOW
        or x.shape != (len(t), 2)
    ):
        raise ValueError("unexpected time/voltage shape")
    if (
        f.ndim != 1
        or len(f) < 2
        or g.shape != (len(f), 2)
        or not np.all(np.isfinite(f))
        or not np.all(np.diff(f) > 0)
        or f[0] > 6
        or f[-1] < 25
        or not np.all(np.isfinite(g) & (g > 0))
    ):
        raise ValueError("invalid or unbracketed sensitivity curve")
    if np.any(t == np.iinfo(np.int64).min):
        raise ValueError("invalid time fill")
    tw = t.reshape(-1, WINDOW)
    exact = np.all(np.diff(tw, axis=1) == STEP_NS, axis=1)
    disjoint = np.zeros(len(tw), dtype=bool)
    last_end = None
    for i in np.flatnonzero(exact):
        start, end = int(tw[i, 0]), int(tw[i, -1])
        if last_end is None or start > last_end:
            disjoint[i] = True
            last_end = end
    xv = x.reshape(-1, WINDOW, 2).astype(float)
    valid = np.all(np.isfinite(xv) & (np.abs(xv) < 1e20), axis=1)
    hz = np.fft.rfftfreq(WINDOW, 1 / FS)
    band = (hz >= 6) & (hz <= 25)
    window = np.hanning(WINDOW)
    result = {
        "window_seconds": WINDOW / FS,
        "total_windows": len(tw),
        "exact_windows": int(exact.sum()),
        "nonoverlapping_windows": int(disjoint.sum()),
        "usable_windows": [],
        "status": [],
        "frequency_hz": hz[band].tolist(),
        "psd_nt2_per_hz": [],
    }
    for j in range(2):
        good = disjoint & valid[:, j]
        n = int(good.sum())
        result["usable_windows"].append(n)
        if n < MIN_WINDOWS:
            result["status"].append("insufficient_support")
            result["psd_nt2_per_hz"].append(None)
            continue
        v = xv[good, :, j]
        v = (v - v.mean(axis=1, keepdims=True)) * window
        raw = 2 * np.mean(abs(np.fft.rfft(v, axis=1)) ** 2, axis=0)
        raw /= FS * np.sum(window**2)
        sensitivity = np.interp(hz[band], f, g[:, j])
        corrected = raw[band] / sensitivity**2
        if not np.all(np.isfinite(corrected)):
            raise ValueError("nonfinite diagnostic spectrum")
        result["status"].append("diagnostic")
        result["psd_nt2_per_hz"].append(corrected.tolist())
    return result


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_hour(station, hour):
    import cdflib

    if (
        station not in STATIONS
        or hour.utcoffset() != timedelta(0)
        or hour.minute
        or hour.second
        or hour.microsecond
        or hour >= datetime.now(timezone.utc)
    ):
        raise ValueError("choose a fixed station and past UTC hour")
    url = (
        BASE
        + f"{station}/{hour:%Y/%m}/isee_induction_{station}_{hour:%Y%m%d%H}_v01.cdf"
    )
    with build_opener(NoRedirect).open(url, timeout=15) as response:
        body = response.read(MAX_BYTES + 1)
    retrieved = datetime.now(timezone.utc)
    if not 0 < len(body) <= MAX_BYTES:
        raise ValueError("CDF response size")
    with tempfile.TemporaryDirectory(prefix="elf-cdf-") as tmp:
        path = Path(tmp) / "hour.cdf"
        path.write_bytes(body)
        cdf = cdflib.CDF(path)
        e = cdf.varinq("epoch_db_dt")
        v = cdf.varinq("db_dt")
        f = cdf.varinq("frequency")
        g = cdf.varinq("sensitivity")
        if (
            e.Data_Type_Description != "CDF_TIME_TT2000"
            or e.Last_Rec + 1 != FS * 3600
            or e.Dim_Sizes
            or v.Last_Rec != e.Last_Rec
            or v.Dim_Sizes != [3]
            or f.Dim_Sizes
            or not 2 <= f.Last_Rec + 1 <= 256
            or g.Last_Rec != f.Last_Rec
            or g.Dim_Sizes != [3]
            or cdf.varattsget("db_dt").get("UNITS") != "V"
            or cdf.varattsget("frequency").get("UNITS") != "Hz"
            or cdf.varattsget("sensitivity").get("UNITS") != "V/nT"
            or list(cdf.varget("label_db_dt")) != ["dH/dt", "dD/dt", "dZ/dt"]
        ):
            raise ValueError("CDF schema/units changed")
        meta = cdf.globalattsget()
        if [str(x).lower() for x in meta.get("Station_code", [])] != [
            station
        ] or meta.get("Time_resolution") != ["1/64 s"]:
            raise ValueError("CDF station or cadence changed")
        t = cdf.varget("epoch_db_dt")
        if t.dtype != np.int64 or np.any(t == np.iinfo(np.int64).min):
            raise ValueError("CDF epoch fill/type")
        first, last = cdflib.cdfepoch.to_datetime(t[[0, -1]])
        earliest, latest = cdflib.cdfepoch.to_datetime(np.array([t.min(), t.max()]))
        start = np.datetime64(hour.replace(tzinfo=None), "ns")
        end = start + np.timedelta64(3600, "s")
        if (
            abs(first - start) > np.timedelta64(60, "s")
            or abs(last - end) > np.timedelta64(60, "s")
            or earliest < start - np.timedelta64(60, "s")
            or latest > end + np.timedelta64(60, "s")
        ):
            raise ValueError("hour identity mismatch")
        out = spectrum(
            t,
            cdf.varget("db_dt")[:, :2],
            cdf.varget("frequency"),
            cdf.varget("sensitivity")[:, :2],
        )
    return {
        "station": station,
        "nominal_hour_utc": hour.isoformat(),
        "retrieved_at": retrieved.isoformat(),
        "url": url,
        "bytes": len(body),
        "sha256": hashlib.sha256(body).hexdigest(),
        "first_epoch_utc": str(first),
        "last_epoch_utc": str(last),
        "channels": ["H", "D"],
        "method": "20s exact-grid Hann, linear sensitivity interpolation, no noise removal or modal fit",
        "publication_boundary": "private diagnostic; contact ISEE PI before publication/presentation",
        **out,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("station", choices=STATIONS)
    parser.add_argument("hour", help="UTC ISO timestamp (hour aligned)")
    args = parser.parse_args()
    print(
        json.dumps(
            read_hour(args.station, datetime.fromisoformat(args.hour)), allow_nan=False
        )
    )


if __name__ == "__main__":
    main()
