from lab117 import read, header, timeline
from pathlib import Path
from collections import defaultdict, Counter
from statistics import median
import csv, math, sys
import numpy as np


def write(p, rows, cols=None):
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols or list(rows[0]), extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def num(v):
    return float(v) if v not in (None, "") else math.nan


def finite(v):
    return v is not None and math.isfinite(v)


methods = ["pass2", "pass3", "pass_pip"]


def pip(a, b, c):
    u, v = a - b, c - b
    d, e = np.linalg.norm(u), np.linalg.norm(v)
    if not finite(d + e) or min(d, e) <= 1e-6:
        return None
    return math.degrees(math.acos(np.clip(np.dot(u, v) / (d * e), -1, 1)))


def vote(x, i):
    return None if not finite(x) else int(x >= 150 if i == 2 else x > 1.12)


def decision(n):
    return "UNAVAILABLE" if n is None else "PASS" if n >= 2 else "REJECT"


def measure(p):
    a, b = p[:, :2], p[:, 2:]
    vals = []
    for base in (9, 13, 17):
        row = []
        for v, limit in [(a, 0), (b, 1e-6)]:
            h = math.dist(v[0], v[9])
            d = math.dist(v[0], v[base + 3])
            row.append(d / h if h > limit and finite(d + h) else None)
        row.append(pip(*b[base : base + 3]))
        vals.append(row)
    return vals


def mask(p, r, dt, vals, scored):
    fail = []
    a = p[:, :2]
    gap, age, t = [num(r[k]) for k in ("read_gap_ms", "age_ms", "time_s")]
    if r["tracked"] != "1":
        fail.append("untracked")
    if not np.isfinite(a).all():
        fail.append("image_missing")
    if not np.isfinite(p[:, 2:]).all():
        fail.append("world_missing")
    if not (
        finite(t)
        and finite(num(r["phase_s"]))
        and 0 <= gap <= 150
        and 0 <= age <= 150
        and (dt is None or 0 < dt <= 150)
    ):
        fail.append("timing")
    if r["valid_normal"] != "1" or not all(
        finite(num(r[k])) for k in ("nx", "ny", "nz")
    ):
        fail.append("normal")
    if scored and not finite(num(r["angle_deg"])):
        fail.append("angle")
    h = math.dist(a[0], a[9])
    w = math.dist(a[5], a[17])
    if not h >= 30:
        fail.append("height")
    if not w >= 12:
        fail.append("width")
    if not h > 0 or not 0.3 <= w / h <= 1.35:
        fail.append("aspect")
    center = a[[0, 5, 9, 13, 17]].mean(axis=0)
    if any(
        not (0 <= x < 640 and 0 <= y < 480)
        for x, y in [center, *a[[0, 4, 5, 8, 9, 17]]]
    ):
        fail.append("off_image")
    for key, col in zip(("image_ratio", "world_ratio", "pip"), zip(*vals)):
        if not all(map(finite, col)):
            fail.append(key)
    return fail


def checks():
    log = []

    def check(k, exp, obs):
        log.append(
            dict(zip(header("Tests"), [k, exp, obs, int(exp == obs), "synthetic"]))
        )

    a = np.array([-1.0, 0, 0])
    z = np.zeros(3)
    check(
        "PIP degrees",
        [180, 90, 150],
        [
            round(pip(a, z, np.array(v)))
            for v in [[1, 0, 0], [0, 1, 0], [0.866, 0.5, 0]]
        ],
    )
    check("thresholds", [0, 1, 1], [vote(1.12, 0), vote(1.121, 1), vote(150, 2)])
    check("votes", ["PASS", "REJECT"], [decision(2), decision(1)])
    p = np.tile([320.0, 300.0, 0.0, 0.0, 0.0], (21, 1))
    p[5, 0] = 280
    p[17, 0] = 360
    for i in [9, 13, 17]:
        p[i : i + 4, 1] = [200, 195, 193, 192]
        p[i : i + 4, 2:] = (
            np.array([[i, 0.0, 0], [i, 2, 1], [i, 4, 1], [i, 6, 1]]) * 0.01
        )
    q = p.copy()
    u = math.pi / 3
    c, s = math.cos(u), math.sin(u)
    q[:, 2:] = p[:, 2:] @ np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    check("rotation", True, np.allclose(measure(p), measure(q)))
    check("scale", True, np.allclose(measure(p), measure(2 * p)))
    r = dict(
        tracked="1",
        valid_normal="1",
        nx=1,
        ny=0,
        nz=0,
        phase_s=1,
        time_s=1,
        read_gap_ms=33,
        age_ms=10,
        angle_deg=0,
        valid_2d="0",
        extended=0,
    )
    for k in ["missing", "NaN", "zero segment", "gap", "old rejection"]:
        b = p.copy()
        if k == "missing":
            b[8] = np.nan
        if k == "NaN":
            b[12, 3] = np.nan
        if k == "zero segment":
            b[10] = b[9]
        check(
            k,
            k != "old rejection",
            bool(mask(b, r, 200 if k == "gap" else 33, measure(b), True)),
        )
    write(Path("results/Tests.csv"), log)
    assert all(x["passed"] for x in log), log
    print(len(log), "checks passed")


def analyze(path, out, old=False):
    out.mkdir(exist_ok=True, parents=True)
    sched = {r["id"]: r for r in read(path / "Schedule.csv")}
    ph = read(path / "Phases.csv")

    def key(r):
        return r["session"], r["trial"], r["frame"]

    points = defaultdict(dict)
    for r in read(path / "Landmarks.csv"):
        k = key(r)
        i = int(r["point"])
        assert 0 <= i < 21 and i not in points[k], (k, i)
        points[k][i] = [num(r[x]) for x in ("x_px", "y_px", "x_m", "y_m", "z_m")]
    groups = defaultdict(list)
    fingers = []
    rows = []
    diff = []
    checked = 0
    for r in read(path / "Frames.csv"):
        k = key(r)
        session, j, frame = k
        assert session == path.name and set(points[k]) == set(range(21)), k
        p = np.array([points[k][i] for i in range(21)])
        del points[k]
        t, s, angle = [num(r[x]) for x in ("time_s", "phase_s", "angle_deg")]
        dt = 1000 * (t - groups[j][-1]["time"]) if groups[j] else None
        vals = measure(p)
        row = sched[j.split("-retry")[0]]
        fail = mask(p, r, dt, vals, row["mode"] == "scored")
        votes = []
        for name, v in zip(("middle", "ring", "little"), vals):
            m = [vote(x, i) for i, x in enumerate(v)]
            votes.append(m)
            why = "|".join(
                label for label, x in zip(("image", "world", "joint"), m) if x is None
            )
            fingers.append(dict(zip(header("Fingers"), [*k, s, name, *v, *m, why])))
        counts = [sum(v) if None not in v else None for v in zip(*votes)]
        if r["extended"] != "":
            checked += 1
            if counts[0] != int(r["extended"]):
                diff.append(k)
        prompt = next((v for a, b, v in timeline(row, ph) if a <= s < b), "")
        x = dict(
            zip(
                header("Comparison"),
                [
                    *k,
                    s,
                    prompt,
                    angle if finite(angle) else None,
                    int(not fail),
                    "|".join(fail),
                    *counts,
                    *map(decision, counts),
                    int(angle > 30) if finite(angle) else None,
                    "",
                ],
            )
        )
        x.update(time=t, dt=dt, gap=max(num(r["read_gap_ms"]), dt or 0))
        groups[j].append(x)
        rows.append(x)
    assert not points and not diff, diff[:5]
    print(checked, "M1 counts verified")
    for name, items in [("Comparison", rows), ("Fingers", fingers)]:
        write(out / (name + ".csv"), items, header(name))
    if old:
        a = [
            x
            for x in rows
            if x["trial"] in ("T1", "T2", "T3", "X1", "X2") and 5 <= x["phase_s"] < 6
        ]
        b = [x for x in a if x["pass2"] == "REJECT"]
        high = [x for x in a if x["above30"]]
        assert (len(a), len(b), len(high), sum(x["pass2"] == "PASS" for x in high)) == (
            150,
            145,
            141,
            0,
        )
        report = []
        for m in methods:
            cnt = Counter(x[m] if x["base_valid"] else "UNAVAILABLE" for x in b)
            report.append(
                dict(
                    method=m,
                    old_rejects=len(b),
                    newly_admitted=cnt["PASS"],
                    rejected=cnt["REJECT"],
                    unavailable=cnt["UNAVAILABLE"],
                )
            )
        print(report)
        write(out / "Reference.csv", report)
        return
    score(path, out, groups, sched)


def score(path, out, groups, sched):
    attempts = (
        {r["trial"]: r for r in read(path / "Attempts.csv")}
        if (path / "Attempts.csv").exists()
        else {}
    )
    scores = []
    events = []
    curls = []
    for j, row in sched.items():
        if row["mode"] != "scored":
            continue
        rr = groups[j]
        att = attempts.get(j, {})
        done = att.get("complete") == "1"
        follow = {"0": "Y", "1": "N"}.get(att.get("protocol_deviation"), "")
        a = [x for x in rr if 8 <= x["phase_s"] < 9]
        b = [x for x in a if x["base_valid"]]
        cov = 100 * len(b) / max(len(a), 1)
        gap = max((x["gap"] for x in a), default=0)
        reasons = [
            s
            for s, bad in [
                ("incomplete", not done),
                ("no Y", follow != "Y"),
                ("<10 frames", len(b) < 10),
                ("<50%", cov < 50),
                (
                    "window edges",
                    not a or a[0]["phase_s"] > 8.15 or a[-1]["phase_s"] < 8.85,
                ),
                ("gap", gap > 150),
                ("clock", any(x["dt"] is not None and not x["dt"] > 0 for x in rr)),
            ]
            if bad
        ]
        pct = [
            100 * sum(x[m] == "PASS" for x in b) / len(b) if b else None
            for m in methods
        ]
        labels = [
            "UNAVAILABLE"
            if v is None
            else "PASS"
            if v >= 80
            else "REJECT"
            if v <= 20
            else "UNCERTAIN"
            for v in pct
        ]
        expected = "REJECT" if j.startswith("F") else "PASS"
        scores.append(
            dict(
                zip(
                    header("TrialScores"),
                    [
                        j,
                        follow,
                        int(done),
                        expected,
                        len(a),
                        len(b),
                        cov,
                        gap,
                        int(not reasons),
                        " | ".join(reasons),
                        median(x["angle_deg"] for x in b) if b else None,
                        sum(x["above30"] for x in b),
                        *pct,
                        *labels,
                        "unreviewed",
                    ],
                )
            )
        )
        for m in methods:
            if j[0] == "F":
                flags = [x["base_valid"] and x[m] == "PASS" for x in a]
                isolated = sum(
                    v
                    and not (i and flags[i - 1])
                    and not (i + 1 < len(flags) and flags[i + 1])
                    for i, v in enumerate(flags)
                )
                curls.append(
                    dict(
                        trial=j,
                        method=m,
                        passes=sum(flags),
                        isolated=isolated,
                        common=len(b),
                        eligible=int(not reasons),
                    )
                )
            if j[0] not in "TX":
                continue
            z = [x for x in rr if 4 <= x["phase_s"] < 9]
            high = [x for x in z if x["base_valid"] and x["above30"]]
            first = None
            run = []
            interrupted = not z or z[0]["phase_s"] > 4.075 or z[-1]["phase_s"] < 8.925
            for i, x in enumerate(z):
                if not x["base_valid"] or (i and x["gap"] > 75):
                    interrupted = True
                    run = []
                if not x["base_valid"] or x[m] != "REJECT":
                    run = []
                    continue
                run.append(x)
                if len(run) == 3 and first is None:
                    first = run.copy()
            events.append(
                dict(
                    trial=j,
                    method=m,
                    interrupted=int(interrupted),
                    status=(
                        "present at start"
                        if first[0] is z[0] and z[0]["phase_s"] <= 4.075
                        else "rejection"
                    )
                    if first
                    else "none",
                    first_s=first[0]["phase_s"] if first else None,
                    angle=first[0]["angle_deg"] if first else None,
                    frames=" ".join(x["frame"] for x in first or []),
                    above30=len(high),
                    passes_above30=sum(x[m] == "PASS" for x in high),
                )
            )
    for name, data in [("TrialScores", scores), ("Onsets", events), ("Curls", curls)]:
        write(out / (name + ".csv"), data)
    summary = []
    for ids in ["OP", "TX", "F", "OPTXF"]:
        a = [x for x in scores if x["trial"][0] in ids]
        b = [x for x in a if x["eligible"]]
        summary.append(
            dict(
                group=ids,
                attempted=len(a),
                eligible=len(b),
                above30=sum(x["angle_median_deg"] > 30 for x in b),
                **{
                    m: sum(x[m] == x["expected"] for x in b)
                    for m in ("label2", "label3", "label_pip")
                },
            )
        )
    write(out / "Summary.csv", summary)
    print(summary)


if __name__ == "__main__":
    checks()
    if sys.argv[1] == "--reference":
        analyze(
            Path("../11.6-pinch/runs/20261229-142005-525090"),
            Path("results/reference"),
            True,
        )
    elif sys.argv[1] != "--check":
        path = Path(sys.argv[1])
        analyze(path, Path("results") / path.name)
