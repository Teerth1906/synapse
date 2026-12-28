import csv
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
from collections import deque

import matplotlib.pyplot as plt

D = Path("runs/results")
F = Path("runs/figures")
HOLD_DIR = Path("inputs/holds")
BASE = Path("inputs/09")
PIN = Path("inputs/095")
P = np.array([-0.9793838618942757, 245.99703635432667])
METHODS = ["Raw", "MA5", "EMA"]
colors = ["#183651", "#c34a18", "#00796b"]


def read(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def save(name, rows):
    with (D / (name + ".csv")).open("w") as f:
        w = csv.writer(f)
        with (Path("templates") / (name + ".csv")).open() as template:
            w.writerow(next(csv.reader(template)))
        w.writerows(rows)


def signals(t, p, good):
    t = np.asarray(t)
    p = np.asarray(p, float)
    result = np.full((len(t), 3, p.shape[1]), np.nan)
    reasons = []
    warm = []
    q = deque(maxlen=5)
    for i, (s, x, g) in enumerate(zip(t, p, good, strict=True)):
        dt = s - t[i - 1] if i else 0
        reason = (
            "clock"
            if not np.isfinite(s) or i and not dt > 0
            else "gap"
            if dt > 0.150
            else "invalid"
            if not g or not np.isfinite(x).all()
            else ""
        )
        if reason:
            q.clear()
        else:
            if not q:
                ema = x.copy()
                reason = "seed"
            else:
                ema = ema + (1 - np.exp(-dt / 0.080)) * (x - ema)
            q.append(x)
            result[i] = [x, np.mean(q, axis=0), ema]
        reasons.append(reason)
        warm.append(0 < len(q) < 5)
    return result, reasons, warm


def checks():
    t = np.arange(10) / 15
    p = np.zeros((10, 2))
    g = np.ones(10, bool)
    assert np.all(signals(t, p + 3, g)[0] == 3)
    p[5:, 0] = 30
    a = signals(t, p, g)[0]
    np.testing.assert_allclose(a[5:, 1, 0], [6, 12, 18, 24, 30])
    assert abs(a[5, 2, 0] - 16.96) < 0.01 and not a[:, :, 1].any()
    for case in range(3):
        u, v, w = t.copy(), p.copy(), g.copy()
        if case == 0:
            w[4] = False
        if case == 1:
            v[4] = np.nan
        if case == 2:
            u[4:] += 0.2 - 1 / 15
        z = signals(u, v, w)[0]
        assert np.isnan(z[4]).all() and np.all(z[5] == p[5])
    p[8] = 543
    assert np.array_equal(signals(t, p, g)[0][:8], a[:8])
    (D / "Checks.txt").write_text(
        f"Constant, step, three breaks and causality passed. First EMA step {a[5, 2, 0]:.6f} mm.\n"
    )


def number(x):
    return float(x or "nan")


filtered = []


def process(rows, trial, clock, state):
    t = np.array([float(r[clock]) for r in rows])
    v = np.array([[number(r["goal_" + k + "_mm"]) for k in "yz"] for r in rows])
    good = [
        r["geometry"] == "1" and not r["issue"] and r["state"] == state for r in rows
    ]
    a, reason, warm = signals(t, v, good)
    for i in range(len(t)):
        ok = np.isfinite(a[i]).all()
        if state == "ACTIVE" and rows[i]["state"] != "ACTIVE":
            continue
        for j, m in enumerate(METHODS):
            filtered.append(
                [
                    trial,
                    t[i],
                    m,
                    *([*a[i, 0], *a[i, j]] if ok else [None] * 4),
                    int(ok),
                    int(j == 1 and warm[i]),
                    reason[i],
                ]
            )
    return t, a


def finish(name):
    plt.tight_layout()
    plt.savefig(F / (name + ".png"), dpi=160, bbox_inches="tight")
    plt.close()


def motion():
    t, a = process(read(BASE / "Frames.csv"), "Entry09", "commit_s", "ACTIVE")
    result = []
    for r in read(BASE / "Targets.csv"):
        s = float(r["cue_s"])
        end = float(r["completed_s"])
        d = np.array([float(r[k]) for k in ("dy_mm", "dz_mm")])
        length = np.linalg.norm(d)
        threshold = length / 2
        u = (a - P) @ (d / length)
        idx = np.flatnonzero((t > s) & (t <= end))
        pre = np.searchsorted(t, s - 1, side="right") - 1
        why = ""
        if pre < 0 or not np.isfinite(u[pre : idx[0]]).all():
            why = "prehistory"
        elif np.any(u[idx[0] - 1] >= threshold):
            why = "already halfway"
        times = []
        for j in range(3):
            ids = [
                i for i in idx[:-1] if u[i, j] >= threshold and u[i + 1, j] >= threshold
            ]
            if ids and not np.isfinite(u[pre : ids[0] + 2]).all():
                why = "break"
            times.append(t[ids[0]] if ids else None)
        if None in times:
            why = "missing " + ",".join(m for m, v in zip(METHODS, times) if v is None)
        delays = [1000 * (v - times[0]) if not why else None for v in times[1:]]
        result.append(
            [r["trial"], r["direction"], threshold, *times, *delays, int(not why), why]
        )
        if r["trial"] == "8":
            _fig, ax = plt.subplots(figsize=(9, 4))
            for j, (v, m, col) in enumerate(zip(times, METHODS, colors)):
                ax.plot(t[idx] - s, u[idx, j], label=m, c=col, lw=2)
                if v is not None:
                    ax.scatter(v - s, u[np.searchsorted(t, v), j], color=col, s=55)
            ax.axhline(threshold, ls="--", color="gray", label="Halfway")
            ax.set(
                xlabel="Seconds since cue",
                ylabel="Downward progress (mm)",
                title="Trial 8   /   First confirmed halfway crossing",
            )
            ax.legend()
            finish("03-Trial8")
            np.savetxt(
                D / "Trial8.csv",
                np.c_[t[idx] - s, u[idx]],
                delimiter=",",
                header="seconds,raw,ma5,ema",
                comments="",
            )
    save("Delay", result)


def pinch():
    rows = read(PIN / "Frames.csv")
    result = []
    for id in [f"I{i}" for i in range(1, 13)] + [f"G{i}" for i in range(1, 6)]:
        rs = [r for r in rows if r["id"] == id]
        t = np.array([float(r["time_s"]) for r in rs])
        phase = np.array([float(r["phase"]) for r in rs])
        a, reason, _warm = signals(
            t, [[number(r["opening_pct"])] for r in rs], [r["valid"] == "1" for r in rs]
        )
        interference = id.startswith("I")
        use = phase >= 1 if interference else phase <= 6
        if id == "I1":
            _fig, ax = plt.subplots(figsize=(9, 4))
        for j, m in enumerate(METHODS):
            states = []
            prev = None
            events = []
            for s, v in zip(phase, a[:, j, 0]):
                now = (
                    None
                    if not np.isfinite(v)
                    else "closed"
                    if v <= 20
                    else "released"
                    if v >= 35
                    else prev
                )
                if now and prev and now != prev:
                    events.append((now, float(s)))
                states.append(now)
                prev = now
            if j == 0:
                for i, r in enumerate(rs):
                    log.append(
                        [
                            id,
                            t[i],
                            phase[i],
                            r["close_state"],
                            states[i],
                            *[v if np.isfinite(v) else None for v in a[i, :, 0]],
                            reason[i],
                        ]
                    )
            n = np.isfinite(a[use, j, 0]).sum()
            total = use.sum()
            close = [v for k, v in events if k == "closed" and v <= 6]
            release = [v for k, v in events if k == "released" and v <= 6]
            clean = (
                n == total
                and states[0] == "released"
                and len(close) == len(release) == 1
                and 2 <= close[0] < 4 <= release[0] <= 6
            )
            false = (
                int(any(v == "closed" and on for v, on in zip(states, use)))
                if interference
                else None
            )
            result.append(
                [
                    id,
                    m,
                    n,
                    total,
                    n / total * 100,
                    int(n / total >= 0.5),
                    str(close),
                    str(release),
                    max(0, len(close) + len(release) - (0 if interference else 2)),
                    false,
                    ("evaluable" if n / total >= 0.5 else "inconclusive")
                    if interference
                    else (
                        "clean"
                        if clean
                        else "gap"
                        if n < total
                        else "timing or transitions"
                    ),
                ]
            )
            if id == "I1":
                ax.plot(phase, a[:, j, 0], ".-", ms=3, label=m, color=colors[j])
        if id == "I1":
            ax.set_xlim(0, 5)
            ax.fill_between(
                phase,
                0,
                1,
                where=~np.isfinite(a[:, 0, 0]),
                step="mid",
                transform=ax.get_xaxis_transform(),
                color="gray",
                alpha=0.2,
            )
            for th in (20, 35):
                ax.axhline(th, ls="--", color="gray")
            ax.set(
                xlabel="Seconds since start",
                ylabel="Requested opening (%)",
                title="I1   /   Fingertips toward lens",
            )
            ax.legend()
            finish("04-Pinch")
    save("Pinch", result)
    with (D / "PinchTrace.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "trial",
                "time",
                "phase",
                "logged_state",
                "replay_state",
                "raw",
                "ma5",
                "ema",
                "reason",
            ]
        )
        w.writerows(log)
    for m in METHODS:
        z = [r for r in result if r[1] == m and r[0][0] == "I"]
        print(
            m,
            [r[0] for r in z if r[-2]],
            sum(r[5] for r in z),
            [r[0] for r in result if r[1] == m and r[-1] == "clean"],
        )


log = []


def holds():
    schedule = read("Schedule.csv")
    summary = []
    metrics = []
    qualified = {}
    for marker in sorted(HOLD_DIR.glob("*/Markers.csv")):
        rs = read(marker.parent / "Frames.csv")
        byframe = {r["frame"]: i for i, r in enumerate(rs)}
        for mark in read(marker):
            idx = byframe[mark["marker_frame"]]
            start = float(rs[idx]["t_s"])
            end = start + 12
            k = idx
            while k < len(rs) - 1 and float(rs[k]["t_s"]) < end:
                k += 1
            sample = rs[idx : k + 1]
            id = mark["attempt"]
            label = id.split("-")[0]
            goal = next(r for r in schedule if r["id"] == label)
            expected = P + [float(goal["dy_mm"]), float(goal["dz_mm"])]
            t, a = process(sample, id, "t_s", "PAUSED")
            mask = (t >= start + 2) & (t < end)
            use = mask & np.isfinite(a[:, 0, 0])
            n = use.sum()
            total = mask.sum()
            coverage = n / max(total, 1)
            dt = np.diff(t)
            gap = max(dt[(t[1:] >= start + 2) & (t[:-1] < end)], default=0)
            offset = np.linalg.norm(a[use, 0].mean(0) - expected) if n else np.inf
            reasons = [
                s
                for bad, s in [
                    (t[-1] < end, "short"),
                    (coverage < 0.95, "coverage"),
                    (gap > 0.15, "gap"),
                    (np.any(dt <= 0), "clock"),
                    (
                        any(
                            r["state"] != "PAUSED" or r["accepted"] != "0"
                            for r in sample
                        ),
                        "motion",
                    ),
                    (offset > 8, "aim"),
                ]
                if bad
            ]
            valid = not reasons
            note = " ".join(reasons)
            if n:
                v = a[use]
                means = v.mean(0)
                jitter = np.sqrt(np.mean(np.sum((v - means) ** 2, axis=2), axis=0))
                reductions = 100 * (1 - jitter / jitter[0]) if jitter[0] else [None] * 3
                for j, m in enumerate(METHODS):
                    metrics.append(
                        [
                            id,
                            m,
                            n,
                            *means[j],
                            np.linalg.norm(means[j] - expected),
                            jitter[j],
                            reductions[j],
                        ]
                    )
                if valid and label not in qualified:
                    qualified[label] = (jitter, reductions)
                    note = "selected"
            summary.append(
                [
                    id,
                    mark["pose"],
                    marker.parent.name,
                    mark["marker_frame"],
                    start,
                    start + 2,
                    end,
                    total,
                    n,
                    100 * coverage,
                    1000 * gap,
                    offset,
                    int(valid),
                    note,
                ]
            )
    save("Holds", summary)
    save("Jitter", metrics)
    if len(qualified) == 5:
        _fig, ax = plt.subplots(figsize=(9, 4.5))
        for j, m in enumerate(METHODS):
            values = [qualified[s["id"]][0][j] for s in schedule]
            ax.bar(
                np.arange(5) + 0.25 * (j - 1),
                values,
                width=0.24,
                label=m,
                color=colors[j],
            )
        ax.set_xticks(range(5), [s["pose"].title() for s in schedule])
        ax.set_ylabel("Radial RMS jitter (mm)")
        ax.legend()
        finish("02-Jitter")
    print("Qualified holds", list(qualified))


def flow():
    _fig, ax = plt.subplots(figsize=(12, 3))
    ax.axis("off")

    def box(x, y, text):
        ax.text(
            x,
            y,
            text,
            ha="center",
            va="center",
            bbox={"boxstyle": "round,pad=.6", "fc": "#edf7f6", "ec": colors[2]},
        )

    def arrow(x, y, u, v):
        ax.annotate(
            "", (u, v), (x, y), arrowprops={"arrowstyle": "->", "color": colors[0]}
        )

    for x, label in zip(
        [0.05, 0.205, 0.375, 0.55],
        [
            "Camera",
            "Palm center\n0, 5, 9, 13, 17",
            "Calibration\n+ bounds",
            "Raw YZ\ngoal (mm)",
        ],
    ):
        box(x, 0.6, label)
    for x, u in [(0.089, 0.14), (0.275, 0.31), (0.444, 0.49)]:
        arrow(x, 0.6, u, 0.6)
    for m, y in zip(METHODS, [0.89, 0.6, 0.31]):
        box(0.735, y, m)
        arrow(0.607, 0.6, 0.69, y)
        arrow(0.78, y, 0.875, 0.6)
    box(0.937, 0.6, "Jitter\n+ delay")
    ax.text(
        0.285,
        0.14,
        "Ⅱ    Simulated arm paused   /   No IK or movement",
        ha="center",
        weight="bold",
        color=colors[1],
    )
    finish("01-Flow")


if __name__ == "__main__":
    D.mkdir(parents=True, exist_ok=True)
    F.mkdir(parents=True, exist_ok=True)
    checks()
    flow()
    motion()
    pinch()
    holds()
    save("Filtered", filtered)
    a = np.array(
        [
            [number(r[k]) for k in ("ma5_delay_ms", "ema_delay_ms")]
            for r in read(D / "Delay.csv")
            if r["paired"] == "1"
        ]
    )
    print("delay median / max", np.median(a, axis=0), a.max(axis=0))
