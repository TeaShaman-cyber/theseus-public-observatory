"""Retrospective amplitude ceilings for #137. No fit is deployable."""

import csv
import hashlib
import io
from math import isclose, isfinite
from pathlib import Path
from statistics import median
from typing import NamedTuple

DIGEST = "b3759b62a8b5d55eff3fdea0e02b67947af8bc604461c7bdd17f6f538e73a460"
METHODS = ("BCS", "MSE", "ridge")
COUNTS = {"Planck": 1, "Gaussian": 199, "quadratic": 32, "shared": 32}


class Fold(NamedTuple):
    base: float
    energy: float
    twice_inner: float

    def scale(self):
        return max(0.0, self.twice_inner) / (2 * self.energy) if self.energy else 0.0

    def saved(self, a):
        return a * (self.twice_inner - a * self.energy) if a else 0.0


class Ceiling(NamedTuple):
    scale: float
    gain: float
    north: float
    south: float
    separate: float


def ceiling(n, s):
    total = Fold(*(x + y for x, y in zip(n, s, strict=True)))
    a = total.scale()
    separate = n.saved(n.scale()) + s.saved(s.scale())
    return Ceiling(
        a,
        total.saved(a) / total.base,
        n.saved(a) / n.base,
        s.saved(a) / s.base,
        separate / total.base,
    )


def load(raw):
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("unexpected frozen.csv digest")
    rows = {}
    for row in csv.DictReader(io.StringIO(raw.decode("ascii"))):
        key = row["group"], int(row["sky"]), row["method"], row["held"]
        b, e, c, error = (
            float(row[k]) for k in ("baseline", "energy", "twice_inner", "error")
        )
        if key in rows or not all(map(isfinite, (b, e, c, error))) or b <= 0 or e < 0:
            raise ValueError(key)
        if c * c > 4 * b * e * (1 + 1e-9) or not isclose(
            b + e - c, error, abs_tol=1e-7
        ):
            raise ValueError(key)
        rows[key] = Fold(b, e, c)
    if len(rows) != sum(COUNTS.values()) * len(METHODS) * 2:
        raise ValueError("wrong number of folds")
    groups = {}
    for group, count in COUNTS.items():
        skies = []
        for i in range(count):
            values = {}
            for m in METHODS:
                n, s = (rows[group, i, m, p] for p in "NS")
                values[m] = ceiling(n, s)
            skies.append(values)
        groups[group] = skies
    return groups


def tail(score, reference):
    return (1 + sum(x >= score for x in reference)) / (1 + len(reference))


def best(sky):
    return max(v.gain for v in sky.values())


def report(groups):
    null = groups["Gaussian"]
    joint = list(map(best, null))
    print("Planck method | scale gain N S separate | method tail")
    for m, result in groups["Planck"][0].items():
        print(
            m,
            *(f"{v:.8f}" for v in result),
            f"{tail(result.gain, [sky[m].gain for sky in null]):.3f}",
        )
    for label, skies in groups.items():
        scores = list(map(best, skies))
        print(label, len(skies), "median best", f"{median(scores):.8f}")
        if label == "Planck":
            print(
                "joint hits",
                sum(x >= scores[0] for x in joint),
                "tail",
                f"{tail(scores[0], joint):.3f}",
            )
        elif label != "Gaussian":
            print("joint tail < 0.05", sum(tail(x, joint) < 0.05 for x in scores))
        print("method | median gain, median separate, both positive")
        for m in METHODS:
            vals = [sky[m] for sky in skies]
            print(
                m,
                f"{median(v.gain for v in vals):.8f}",
                f"{median(v.separate for v in vals):.8f}",
                sum(min(v.north, v.south) > 0 for v in vals),
            )


if __name__ == "__main__":
    report(load(Path(__file__).with_name("frozen.csv").read_bytes()))
