"""Replay both decisions from numeric trial logs before scoring."""

import csv
import gzip
import itertools
import json
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from lab11 import PILOT, Pair, angle, header, normal, read, signals


def replay(out):
    rows = read(out / "Frames.csv")
    groups = defaultdict(list)
    cal = (
        json.loads((out / "Calibration.json").read_text())
        if (out / "Calibration.json").exists()
        else None
    )
    mismatch = []
    with open(out / "Landmarks.csv") as f:
        blocks = itertools.groupby(
            csv.DictReader(f), lambda x: (x["trial"], x["frame"])
        )
        for r, (key, group) in zip(rows, blocks, strict=True):
            pts = list(group)
            assert key == (r["trial"], r["frame"]) and len(pts) == 21
            if not groups[key[0]]:
                pair = Pair()
            world = np.array(
                [[float(p[k + "_m"] or "nan") for k in "xyz"] for p in pts]
            )
            n = normal(world)
            a = angle(n, cal["n0"] if cal and not key[0].startswith("C") else None)
            g = None
            if r["valid_2d"] == "1" and cal and not key[0].startswith("C"):
                xy = np.array([[float(p[k + "_px"]) for k in "xy"] for p in pts])
                ph = np.linalg.norm(xy[4] - xy[8]) / np.linalg.norm(xy[0] - xy[9])
                g = signals.pct(ph, cal["low_ph"], cal["ph"])
            states = pair.step(
                g, a, r["valid_2d"] == "1", float(r["read_gap_ms"]), float(r["age_ms"])
            )
            if states != (r["state_a"], r["state_b"]):
                mismatch.append([*key, *states, r["state_a"], r["state_b"]])
            groups[key[0]].append(r)
    with (out / "Replay.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(
            ["trial", "frame", "expected_a", "expected_b", "recorded_a", "recorded_b"]
        )
        w.writerows(mismatch)
    print(len(rows), "frames;", len(mismatch), "discrepancies")
    if mismatch:
        raise ValueError("Resolve replay discrepancies before scoring")
    return groups


def evaluate(rows, positive):
    t = np.array([float(r["phase_s"]) for r in rows])
    gaps = np.array([float(r["read_gap_ms"]) for r in rows])
    va = np.array([r["valid_2d"] == "1" for r in rows])
    joint = va & np.array([r["valid_normal"] == "1" for r in rows])
    masks = [(t >= s) & (t < s + 2) for s in (0, 2, 4)]

    def enough(k):
        x = masks[k]
        return bool(
            x.any()
            and t[x][0] <= 2 * k + 0.15
            and t[x][-1] >= 2 * k + 1.85
            and joint[x].mean() >= 0.5
            and max(gaps[x]) <= 150
        )

    action = masks[1]
    eligible = all(enough(k) for k in range(3)) if positive else enough(1)
    result = {
        "evaluable": int(eligible),
        "action_rows": int(action.sum()),
        "valid_a": int(va[action].sum()),
        "valid_joint": int(joint[action].sum()),
        "coverage_pct": 100 * joint[action].mean() if action.any() else 0,
    }
    result["max_gap_ms"] = max(gaps if positive else gaps[action], default=None)
    for j in "ab":
        states = np.array([r["state_" + j] for r in rows])
        prev = np.r_[[None], states[:-1].astype(object)]
        closed = states == "CLOSED"
        events = np.flatnonzero(closed & (prev != "CLOSED"))
        starts = np.flatnonzero((states == "OPEN") & (prev != "OPEN"))
        result["preclose_" + j] = int(closed[masks[0]].any())
        result["false_" + j] = int(not positive and closed[t >= 2].any())
        result["close_" + j + "_s"] = t[events[0]] if len(events) else None
        clean = False
        if (
            positive
            and eligible
            and states[0] == "OPEN"
            and len(events) == 1
            and 2 <= t[events[0]] < 4
        ):
            ret = starts[starts > events[0]]
            clean = (
                len(ret) == 1
                and 4 <= t[ret[0]] < 6
                and closed[events[0] : ret[0]].all()
            )
        result["clean_" + j] = int(clean)
    if result["clean_a"] and result["clean_b"]:
        result["delay_ms"] = 1000 * (result["close_b_s"] - result["close_a_s"])
    for key in ["blocked", "unknown"]:
        result[key + "_pct"] = (
            100 * (states[action] == key.upper()).mean() if action.any() else None
        )
    result["confirmed_block"] = int(
        eligible
        and result["false_a"]
        and not result["false_b"]
        and all(
            r["state_b"] == "BLOCKED"
            for r in rows
            if float(r["phase_s"]) >= 2 and r["state_a"] == "CLOSED"
        )
    )
    return result


if __name__ == "__main__":
    if len(sys.argv) > 1:
        out = Path(sys.argv[1])
    else:
        out = Path("runs") / PILOT.name
        out.mkdir(parents=True, exist_ok=True)
        for name in ["Frames.csv", "Attempts.csv", "Calibration.json", "Schedule.csv"]:
            shutil.copy(PILOT / name, out)
        with (
            gzip.open(PILOT / "Landmarks.csv.gz", "rb") as inp,
            (out / "Landmarks.csv").open("wb") as dest,
        ):
            shutil.copyfileobj(inp, dest)
    groups = replay(out)
    attempts = {x["trial"]: x for x in read(out / "Attempts.csv")}
    stats = []
    for s in read("Schedule.csv"):
        k = s["id"]
        if s["mode"] != "scored" or k not in groups:
            continue
        z = evaluate(groups[k], k.startswith("P"))
        z.update(
            session=out.name,
            trial=k,
            gesture=s["gesture"],
            distance_cm=s["distance_cm"],
            attempt=1,
            protocol_deviation=attempts.get(k, {}).get("protocol_deviation", ""),
            notes="complete"
            if attempts.get(k, {}).get("complete") == "1"
            else "partial",
        )
        stats.append(z)
    with (out / "Trials.csv").open("w") as f:
        w = csv.DictWriter(f, fieldnames=header("Trials"))
        w.writeheader()
        w.writerows(stats)
    print("Scored", len(stats))
