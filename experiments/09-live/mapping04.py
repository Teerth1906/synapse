"""Entry 04 calibration and normalized coordinates."""

import csv
import math
from pathlib import Path

POSES = ["neutral", "left", "right", "up", "down"]


def validate_calibration(c):
    for k in POSES:
        if k not in c or not all(math.isfinite(a) for a in c[k]):
            raise ValueError("Missing calibration point")
    x, y = c["neutral"]
    if (c["left"][0] - x) * (c["right"][0] - x) >= 0:
        raise ValueError("Neutral must be between left and right")
    if not c["up"][1] < y < c["down"][1]:
        raise ValueError("Neutral must be between up and down")
    return c


def load_calibration(path):
    with Path(path).open() as f:
        return validate_calibration(
            {
                r["pose"]: (float(r["median_cx_px"]), float(r["median_cy_px"]))
                for r in csv.DictReader(f)
            }
        )


def map_axis(p, c, pos, neg):
    if (pos - c) * (neg - c) >= 0:
        raise ValueError("Invalid endpoints")
    return (
        100 * (p - c) / (pos - c)
        if (p - c) * (pos - c) >= 0
        else -100 * (p - c) / (neg - c)
    )


def map_position(point, c):
    if point is None or not all(map(math.isfinite, point)):
        return None
    x, y = c["neutral"]
    return (
        map_axis(point[0], x, c["right"][0], c["left"][0]),
        map_axis(point[1], y, c["up"][1], c["down"][1]),
    )


def limit_position(p):
    return tuple(max(-100, min(100, a)) for a in p)
