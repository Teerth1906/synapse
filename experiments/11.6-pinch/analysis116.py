from lab116 import read, header, timeline, signals
from pathlib import Path
from collections import defaultdict
from statistics import median
import csv, math, sys, json
import numpy as np


def write(p, rows, cols=None):
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols or list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def numeric(x):
    return float(x) if x not in (None, "") else math.nan


def gap_ratio(a):
    if not np.isfinite(a[[0, 9, 4, 8]]).all():
        return None
    h = math.dist(a[0], a[9])
    if h <= (1e-6 if a.shape[1] == 3 else 0):
        return None
    return math.dist(a[4], a[8]) / h


def label(v):
    return "PINCH" if v <= 20 else "OPEN" if v >= 35 else "UNCERTAIN"


def timely(gap, age, dt):
    return 0 <= gap <= 150 and 0 <= age <= 150 and (dt is None or 0 < dt <= 150)


def checks():
    assert math.dist([0, 0], [3, 4]) == 5 and math.dist([0] * 3, [3, 4, 12]) == 13
    a = np.zeros((21, 3))
    a[9] = [0, 2, 0]
    a[4] = [1, 0, 2]
    for b in (a, a[:, :2]):
        assert gap_ratio(b) == gap_ratio(2 * b)
    b = a @ np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]])
    assert gap_ratio(a) == gap_ratio(b) and gap_ratio(a[:, :2]) != gap_ratio(b[:, :2])
    assert (
        gap_ratio(np.zeros_like(a)) is None
        and not timely(200, 5, 33)
        and not timely(33, 5, 0)
    )
    for i in (4, 8):
        c = a.copy()
        c[i] = np.nan
        assert gap_ratio(c) is None
    a[4] = a[8]
    assert gap_ratio(a) == 0
    assert [signals.pct(v, 0.2, 1.2) for v in (0.2, 1.2)] == [0, 100]
    assert [label(v) for v in (20, 28, 35)] == ["PINCH", "UNCERTAIN", "OPEN"]
    print("Five measurement check groups passed")


def analyze(path, out):
    out.mkdir(exist_ok=True, parents=True)
    sched = {r["id"]: r for r in read(path / "Schedule.csv")}
    phases = read(path / "Phases.csv")
    attempts = read(path / "Attempts.csv")
    lookup = {r["trial"]: r for r in attempts}

    def key(r):
        return tuple(r[k] for k in ("session", "trial", "frame"))

    pts = defaultdict(dict)
    dup = set()
    for r in read(path / "Landmarks.csv"):
        k = key(r)
        i = int(r["point"])
        if i in pts[k]:
            dup.add(k)
        pts[k][i] = [numeric(r[j]) for j in ("x_px", "y_px", "x_m", "y_m", "z_m")]
    groups = defaultdict(list)
    features = []
    seen = set()
    errors = []
    for r in read(path / "Frames.csv"):
        k = key(r)
        session, j, frame = k
        assert k not in seen and session == path.name
        seen.add(k)
        p = pts.pop(k, {})
        fail = []
        if k in dup:
            fail.append("duplicate")
        if set(p) != set(range(21)):
            fail.append("missing_point")
        xyz = np.array([p.get(i, [math.nan] * 5) for i in range(21)])
        if not np.isfinite(xyz).all():
            fail.append("nonfinite")
        a, b = xyz[:, :2], xyz[:, 2:]
        q2, q3 = gap_ratio(a), gap_ratio(b)
        if q2 is None or q3 is None:
            fail.append("ratio_unavailable")
        t, s, gap, age = [
            numeric(r[v]) for v in ("time_s", "phase_s", "read_gap_ms", "age_ms")
        ]
        prev = groups[j][-1]["time"] if groups[j] else None
        dt = None if prev is None else (t - prev) * 1000
        goodtime = math.isfinite(t) and timely(gap, age, dt)
        tracked = r["tracked"] == "1"
        n = (
            r["valid_normal"] == "1"
            and np.isfinite([numeric(r[v]) for v in ("nx", "ny", "nz")]).all()
        )
        if not tracked:
            fail.append("no_hand")
        if not goodtime:
            fail.append("timing")
        if not n:
            fail.append("normal")
        geo = []
        ext = None
        if np.isfinite(a).all():
            h = math.dist(a[0], a[9])
            w = math.dist(a[5], a[17])
            if h > 0:
                ext = sum(math.dist(a[i], a[0]) / h > 1.12 for i in (12, 16, 20))
                if ext < 2:
                    geo.append("extension")
                if r["extended"] and ext != int(r["extended"]):
                    errors.append((k, "extended"))
            if h < 30:
                geo.append("height")
            if w < 12:
                geo.append("width")
            if not h or not 0.3 <= w / h <= 1.35:
                geo.append("aspect")
            center = a[[0, 5, 9, 13, 17]].mean(axis=0)
            if any(
                not (0 <= x < 640 and 0 <= y < 480)
                for x, y in [center, *a[[0, 4, 5, 8, 9, 17]]]
            ):
                geo.append("off_image")
        else:
            geo.append("image_unavailable")
        fail.extend(geo)
        if r["valid_2d"] != "1":
            fail.append("invalid_2d")
        if not fail and (not r["ph"] or abs(q2 - float(r["ph"])) > 1e-6):
            errors.append((k, "ph"))
        row = sched[j.split("-retry")[0]]
        prompt = next(z for l, h, z in timeline(row, phases) if l <= s < h)
        angle = numeric(r["angle_deg"])
        if row["mode"] != "calibration" and not math.isfinite(angle):
            fail.append("angle")
        x = dict(
            zip(
                header("Features"),
                [
                    *k,
                    s,
                    prompt,
                    int(tracked),
                    int(goodtime),
                    int(not geo),
                    int(n),
                    ext,
                    "|".join(fail),
                    angle if math.isfinite(angle) else None,
                    q2,
                    q3,
                    None,
                    None,
                    int(not fail),
                ],
            )
        )
        x.update(time=t, gap=max(gap, dt or 0))
        groups[j].append(x)
        features.append(x)
    assert not pts and not errors, errors[:5]

    def save():
        cols = header("Features")
        write(out / "Features.csv", [{k: r[k] for k in cols} for r in features], cols)

    save()
    holds = []
    for r in attempts:
        if "accepted=True" not in r["notes"]:
            continue
        a = [
            x for x in groups[r["trial"]] if 1 <= x["phase_s"] < 2 and x["paired_valid"]
        ]
        holds.append(
            dict(
                id=r["id"],
                trial=r["trial"],
                pairs=len(a),
                **{k: median(x[k] for x in a) if a else None for k in ("q2", "q3")},
            )
        )
    holds = holds[-6:]
    if holds:
        write(out / "Endpoints.csv", holds)
    if [x["id"] for x in holds] != ["C" + str(i) for i in range(1, 7)] or min(
        x["pairs"] for x in holds
    ) < 10:
        raise ValueError(
            "Six accepted holds with at least ten paired frames each required"
        )
    for i in "23":
        k = "q" + i
        high, low = [median(x[k] for x in part) for part in (holds[:3], holds[3:])]
        print(k, "open", high, "pinch", low)
        if high - low < 0.15:
            raise ValueError(k + " endpoint separation failed")
        for x in features:
            if x["paired_valid"]:
                x["opening" + i + "_pct"] = signals.pct(x[k], low, high)
    assert all(
        (x["opening2_pct"] is not None)
        == (x["opening3_pct"] is not None)
        == bool(x["paired_valid"])
        for x in features
    )
    save()
    vis = []
    scores = []
    events = []
    for j, row in sched.items():
        if row["mode"] != "scored":
            continue
        a = groups[j]
        mode = j[0]
        start = 5 if mode in "TX" else 3
        for l, h, prompt in timeline(row, phases):
            z = [x for x in a if l <= x["phase_s"] < h]
            available = [
                x
                for x in z
                if x["normal_ok"] and x["timing_ok"] and x["angle_deg"] is not None
            ]
            above = [x for x in available if x["angle_deg"] > 30]
            vals = [
                j,
                f"{l:g} {prompt}",
                len(z),
                sum(x["tracking_ok"] for x in z),
                len(available),
                len(above),
                sum(x["paired_valid"] for x in above),
            ]
            vals.extend(
                sum(v in x["failed_checks"] for x in z)
                for v in ("extension", "aspect", "off_image", "timing")
            )
            vis.append(
                dict(
                    zip(
                        header("Visibility"),
                        vals + [sum(x["paired_valid"] for x in z), ""],
                    )
                )
            )
        z = [x for x in a if start <= x["phase_s"] < start + 1]
        b = [x for x in z if x["paired_valid"]]
        pct = 100 * len(b) / max(1, len(z))
        gap = max((x["gap"] for x in z), default=0)
        r = lookup.get(j, {})
        done = r.get("complete") == "1"
        follow = {"0": "Y", "1": "N"}.get(r.get("protocol_deviation"), "")
        reason = [
            v
            for v, bad in [
                ("incomplete", not done),
                ("no Y", follow != "Y"),
                ("<10 pairs", len(b) < 10),
                ("<50%", pct < 50),
                (
                    "edge",
                    not z
                    or z[0]["phase_s"] > start + 0.15
                    or z[-1]["phase_s"] < start + 0.85,
                ),
                ("gap", gap > 150),
            ]
            if bad
        ]
        angles = [x["angle_deg"] for x in b]
        expected = "OPEN" if mode in "OT" else "PINCH"
        med = []
        dec = []
        correct = []
        low = []
        for i in "23":
            field = "opening" + i + "_pct"
            v = median(x[field] for x in b) if b else None
            med.append(v)
            dec.append(label(v) if v is not None else "")
            correct.append(int(dec[-1] == expected) if not reason else None)
            for scope in ["return", "whole"] if mode in "OT" else ["return"]:
                seg = [x for x in a if scope == "whole" or x["phase_s"] >= start + 1]
                lows = [x for x in seg if x["paired_valid"] and x[field] <= 20]
                if scope == "return":
                    low.append(int(bool(lows)))
                span = sum(
                    y["phase_s"] - x["phase_s"]
                    for x, y in zip(seg, seg[1:])
                    if x in lows and y in lows
                )
                events.append(
                    dict(
                        trial=j,
                        scope=scope,
                        method=i + "D",
                        low_frames=len(lows),
                        first_s=lows[0]["phase_s"] if lows else None,
                        last_s=lows[-1]["phase_s"] if lows else None,
                        observed_contiguous_s=span,
                    )
                )
        scores.append(
            dict(
                zip(
                    header("Trials"),
                    [
                        j,
                        follow,
                        int(done),
                        mode,
                        start,
                        len(z),
                        len(b),
                        pct,
                        gap,
                        int(not reason),
                        " | ".join(reason),
                        median(angles) if b else None,
                        max(angles, default=None),
                        *med,
                        *dec,
                        *correct,
                        *low,
                    ],
                )
            )
        )
    for name, rows in [
        ("Visibility", vis),
        ("Trials", scores),
        ("LowReadings", events),
    ]:
        write(out / (name + ".csv"), rows)
    for mode in ["O", "P", "T", "X", "OPTX"]:
        z = [x for x in scores if x["nominal_pose"] in mode]
        b = [x for x in z if x["eligible"]]
        print(
            mode,
            len(b),
            "eligible of",
            len(z),
            "correct 2D/3D",
            *[sum(x["correct" + i] for x in b) for i in "23"],
            "unique",
            *[
                sum(x["correct" + i] > x["correct" + j] for x in b)
                for i, j in ("23", "32")
            ],
        )


if __name__ == "__main__":
    checks()
    if sys.argv[1] != "--check":
        path = Path(sys.argv[1])
        analyze(path, Path("results") / path.name)
