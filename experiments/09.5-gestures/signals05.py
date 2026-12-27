"""Entry 05 measurement functions. No camera loop."""

import math
from statistics import median

import numpy as np


def wrap(a):
    return (a + 180) % 360 - 180


def tilt(m):
    # Positive to the operator's right on the mirrored preview.
    return math.degrees(math.atan2(m["x0"] - m["x9"], m["y0"] - m["y9"]))


def normal(points):
    a, b = points[5] - points[0], points[17] - points[0]
    n = np.cross(a, b)
    size = np.linalg.norm(n)
    return n / size if np.isfinite(size) and size > 1e-8 else None


def zone(z):
    return 30 if z < 35 else 40 if z < 45 else 50


def pct(q, low, high):
    if high - low < 0.15:
        raise ValueError("Open and closed endpoints too close")
    return max(0.0, min(100.0, 100 * (q - low) / (high - low)))


def state(g, prev):
    if g is None:
        return None
    return "closed" if g <= 20 else "released" if g >= 35 else prev


def features(m, cal):
    if not m or not all(math.isfinite(v) for v in m.values()):
        return {}
    h, w = m["height"], m["width"]
    if min(h, w) < 1:
        return {}

    def length(i):
        return math.hypot(m[f"x{i}"] - m["x0"], m[f"y{i}"] - m["y0"]) / h

    ext = sum(length(i) > 1.12 for i in (12, 16, 20))
    valid = (
        ext >= 2
        and 0 <= m["cx"] < 640
        and 0 <= m["cy"] < 480
        and h >= 30
        and w >= 12
        and 0.30 <= w / h <= 1.35
        and all(
            0 <= m[f"x{i}"] < 640 and 0 <= m[f"y{i}"] < 480 for i in (0, 4, 5, 8, 9, 17)
        )
    )
    a = tilt(m)
    r = {
        "width": w,
        "height": h,
        "ratio": w / h,
        "angle": a,
        "pinch": m["pinch"],
        "ph": m["pinch"] / h,
        "pw": m["pinch"] / w,
        "cx": m["cx"],
        "cy": m["cy"],
        "extended": ext,
        "geometry": int(valid),
    }
    if cal:
        r.update(
            apparent_cm=40 * cal["height"] / h, projected_deg=wrap(a - cal["angle"])
        )
        if valid:
            r.update(
                depth=r["apparent_cm"],
                degrees=r["projected_deg"],
                grip=pct(r["ph"], cal["low_ph"], cal["ph"]),
                grip_w=pct(r["pw"], cal["low_pw"], cal["pw"]),
            )
    return r


def med(rows, k):
    return median(r[k] for r in rows)


def reference(rows):
    c = {
        k: med(rows[:3], k)
        for k in ("width", "height", "ratio", "angle", "pinch", "ph", "pw")
    }
    c.update({"low_" + k: med(rows[3:], k) for k in ("pinch", "ph", "pw")})
    for k in ["ph", "pw"]:
        pct(c[k], c["low_" + k], c[k])
    c["distance_cm"] = 40
    return c
