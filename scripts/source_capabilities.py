"""Offline descriptions of the existing science CLI; not availability probes."""

if __package__:
    from . import magnetic_read as magnetic
    from . import remote_zip, schumann_read as nck, wglc_read as wglc
else:
    import magnetic_read as magnetic
    import remote_zip
    import schumann_read as nck
    import wglc_read as wglc


def catalog(omni_fields, omni_max_bytes, max_window_days):
    sources = {
        "nasa-omni-hourly": {
            "route": "remote-hapi",
            "fields": {k: v[2] for k, v in omni_fields.items()},
            "time_semantics": "hourly UTC support; source midpoint; retrospective",
            "quality": ["not-established-definitive"],
            "options": {
                "fields": {
                    "choices": list(omni_fields),
                    "default": list(omni_fields),
                    "unique": True,
                }
            },
            "max_response_bytes": omni_max_bytes,
            "max_requests": 1,
            "access": "public-no-credentials",
            "redistribution": "check provider terms and cite source before reuse",
        },
        "gfz-kp-ap": {
            "route": "remote-parquet",
            "fields": {"kp": "dimensionless ordinal index", "ap": "index"},
            "time_semantics": "fully contained definitive UTC 3-hour intervals",
            "quality": ["definitive"],
            "access": "authorized-private-storage",
            "redistribution": "check GFZ terms; private projection is not public access",
        },
        "intermagnet-minute": {
            "route": "remote-hapi",
            "fields": dict.fromkeys(magnetic.FIELDS, "nT"),
            "time_semantics": "UTC minute-start intervals; retrospective",
            "quality": list(magnetic.QUALITIES),
            "max_window_hours": 24,
            "max_response_bytes": magnetic.MAX_BODY,
            "max_requests": 1,
            "options": {
                "station": {"required": True, "choices": list(magnetic.STATIONS)},
                "quality": {
                    "choices": list(magnetic.QUALITIES),
                    "default": "definitive",
                },
            },
            "access": "public-no-credentials",
            "redistribution": "research use under INTERMAGNET data conditions; no bulk publication",
        },
        "schumann-nck-frequency": {
            "route": "remote-versioned-text",
            "fields": {f"f{m}_hz": "Hz" for m in sorted(nck.DIGESTS)},
            "time_semantics": "UTC half-hour labels; averaging support not established",
            "selection_notes": "CLI returns all three measured frequency modes",
            "archive_bounds": {"start": nck.iso(nck.START), "end": nck.iso(nck.END)},
            "max_window_hours": int((nck.END - nck.START).total_seconds() // 3600),
            "max_response_bytes": 5662,
            "max_requests": len(nck.DIGESTS),
            "access": "public-no-credentials",
            "redistribution": "CC BY 4.0; cite dataset",
        },
        "schumann-sierra-nevada": {
            "route": "remote-zip-member",
            "fields": {
                **{f"f{m}_hz": "Hz" for m in (1, 2, 3)},
                **{f"peak{m}": None for m in (1, 2, 3)},
                "saturation_pct": "%",
                "fit_chi2": None,
            },
            "time_semantics": "exact UTC start tags; nominal ten-minute support; irregular grid",
            "selection_notes": "sensor 0 NS, 1 EW; fitted spectral peaks are not raw field magnitudes; fit/saturation flags not interpreted",
            "archive_bounds": {
                "start": "2013-03-01T00:00:00Z",
                "end": "2017-03-01T00:00:00Z",
            },
            "single_calendar_month": True,
            "max_transfer_bytes": remote_zip.BUDGET,
            "max_requests": 64,
            "options": {"sensor": {"required": True, "choices": [0, 1]}},
            "access": "public-no-credentials",
            "redistribution": "CC BY-NC-ND 3.0; internal noncommercial research only; no adapted data publication",
        },
        "wglc-daily-density": {
            "route": "remote-hdf5-range",
            "fields": {"density": "strokes km-2 d-1"},
            "time_semantics": "UTC daily intervals, 0.5 degree cell centers",
            "selection_notes": "density only; zero is valid; no cells outside the half-open bounding box",
            "archive_bounds": {
                "start": wglc.START.isoformat() + "T00:00:00Z",
                "end": wglc.END.isoformat() + "T00:00:00Z",
            },
            "boundary_alignment": "UTC-day",
            "max_transfer_bytes": wglc.BUDGET,
            "max_requests": 128,
            "options": {
                "bbox": {
                    "required": True,
                    "order": ["south", "north", "west", "east"],
                    "max_span_degrees": 10,
                    "non_wrapping": True,
                    "cell_center_selection": "half-open",
                }
            },
            "access": "public-no-credentials; optional pinned HDF5 environment required",
            "redistribution": "internal research only pending CC BY versus CC BY-SA clarification",
        },
    }
    defaults = {
        "coverage": "unknown",
        "selection_notes": None,
        "archive_bounds": None,
        "max_window_hours": max_window_days * 24,
        "boundary_alignment": "UTC-hour",
        "single_calendar_month": False,
        "max_response_bytes": None,
        "max_transfer_bytes": None,
        "max_requests": None,
        "quality": None,
        "options": {},
    }
    return {key: {"id": key, **defaults, **value} for key, value in sources.items()}
