"""Synapse 11. Classification only. No raw image storage."""

import sys, csv, shutil, json, hashlib
from datetime import datetime
from time import perf_counter as clock
from pathlib import Path
import cv2
import numpy as np

sys.path.insert(0, "../09.5-gestures")
import hand_lab as hand, signals05 as signals

TITLE = "Synapse 11.7 | Grip signal lab"
settings = dict(
    angle_max=30,
    close=20,
    open=35,
    max_age_ms=150,
    ready_s=1,
    frame=[640, 480],
    camera=0,
)
fields = "width height ratio angle pinch ph pw".split()


def read(p):
    import gzip

    if not Path(p).exists() and Path(str(p) + ".gz").exists():
        with gzip.open(str(p) + ".gz", "rt", newline="") as f:
            return list(csv.DictReader(f))
    with open(p, newline="") as f:
        return list(csv.DictReader(f))


def header(name):
    return Path("templates", name + ".csv").read_text().strip().split(",")


def line(path, keys, row):
    assert len(keys) == len(row)
    with path.open("a", newline="") as f:
        w = csv.writer(f)
        if f.tell() == 0:
            w.writerow(keys)
        w.writerow(row)


def angle(n, n0):
    if n is None or n0 is None:
        return None
    return float(np.rad2deg(np.arccos(np.clip(np.dot(n, n0), -1, 1))))


def normal(points):
    if points is None or not np.isfinite(points).all():
        return None
    return signals.normal(points)


class Pair:
    def __init__(self):
        self.a = self.b = None

    def step(self, g, deviation, valid=True, gap=0, age=0):
        if not valid or g is None or not np.isfinite(g) or max(gap, age) > 150:
            self.a = self.b = None
            return "UNKNOWN", "UNKNOWN"
        labels = {None: "UNKNOWN", "closed": "CLOSED", "released": "OPEN"}
        self.a = signals.state(g, self.a)
        if deviation is None or not np.isfinite(deviation):
            self.b = None
            return labels[self.a], "UNKNOWN"
        if deviation > 30:
            self.b = None
            return labels[self.a], "BLOCKED"
        self.b = signals.state(g, self.b)
        return labels[self.a], labels[self.b]


def checks():
    cases = [
        ("open", [(80, 0)], "OPEN", "OPEN"),
        ("closed", [(10, 0)], "CLOSED", "CLOSED"),
        ("29 degrees", [(10, 29)], "CLOSED", "CLOSED"),
        ("31 degrees", [(10, 31)], "CLOSED", "BLOCKED"),
        ("collinear", [(10, None)], "CLOSED", "UNKNOWN"),
        ("missing", [(None, 0)], "UNKNOWN", "UNKNOWN"),
        ("NaN", [(np.nan, 0)], "UNKNOWN", "UNKNOWN"),
        ("gap", [(10, 0, True, 200)], "UNKNOWN", "UNKNOWN"),
        ("age", [(10, 0, True, 0, 200)], "UNKNOWN", "UNKNOWN"),
        (
            "history",
            [(10, 0), (28, 0), (40, 0)],
            "CLOSED CLOSED OPEN",
            "CLOSED CLOSED OPEN",
        ),
        ("independent", [(10, 40), (28, 0)], "CLOSED CLOSED", "BLOCKED UNKNOWN"),
        ("return", [(10, 40), (10, 0)], "CLOSED CLOSED", "BLOCKED CLOSED"),
    ]
    with open("Checks.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header("Checks"))
        for label, seq, ea, eb in cases:
            pair = Pair()
            states = []
            for g, v, *args in seq:
                p = np.zeros((21, 3))
                p[5, 0] = 1
                if v is not None:
                    r = np.deg2rad(v)
                    p[17] = [0, np.cos(r), np.sin(r)]
                else:
                    p[17] = [2, 0, 0]
                theta = angle(normal(p), [0, 0, 1])
                if v is not None:
                    assert abs(theta - v) < 1e-6
                states.append(pair.step(g, theta, *args))
            a, b = [" ".join(x) for x in zip(*states)]
            ok = (a, b) == (ea, eb)
            w.writerow([label, ea, eb, a, b, int(ok), "synthetic"])
            assert ok, label
    print(len(cases), "dry checks passed", flush=True)


def schedule():
    return read("Schedule.csv")


def calibrate(holds):
    cal = signals.reference([h[0] for h in holds])
    ns = np.vstack([h[1] for h in holds[:3]])
    n = ns.mean(0)
    if not np.isfinite(n).all() or np.linalg.norm(n) < 1e-8:
        raise ValueError("Unstable normal")
    n /= np.linalg.norm(n)
    angles = [angle(v, n) for v in ns]
    cal.update(
        n0=n.tolist(),
        neutral_median_deg=float(np.median(angles)),
        neutral_p95_deg=float(np.percentile(angles, 95)),
        neutral_max_deg=max(angles),
    )
    return cal


def new():
    out = Path("local-runs") / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    out.mkdir(parents=True)
    for name in [
        "lab117.py",
        "analysis117.py",
        "Phases.csv",
        "Schedule.csv",
        "Predictions.md",
        "Checks.csv",
        "Start.md",
    ]:
        shutil.copy(name, out)
    (out / "Settings.json").write_text(
        json.dumps(
            dict(
                settings,
                version=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                started=datetime.now().isoformat(),
            ),
            indent=2,
        )
    )
    print(out, flush=True)
    return out


PH = read("Phases.csv")


def timeline(row, phases=PH):
    key = (
        "pinch_calibration"
        if row["mode"] == "calibration" and row["gesture"] == "pinch"
        else row["gesture"]
    )
    return [
        (float(x["start_s"]), float(x["end_s"]), x["prompt"])
        for x in phases
        if x["gesture"] == key
    ]


def cue(seq, t):
    return next((i for i, (a, b, _) in enumerate(seq) if a <= t < b), None)


def panel(
    m,
    row,
    phase,
    status,
    valid,
    paired,
    states,
    g,
    theta,
    review,
    depth=None,
    ext=None,
    fault=None,
):
    img = np.full((610, 1100, 3), (41, 29, 17), np.uint8)
    left = np.zeros((480, 640, 3), np.uint8)
    hand.draw(left, m)
    img[64:544, :640] = cv2.flip(left, 1)
    green = (160, 239, 106)
    yellow = (100, 220, 255)

    def txt(y, s, size=0.75, c=(248, 248, 248)):
        size = min(size, 420 / (cv2.getTextSize(s, 0, 1, 2)[0][0] + 1))
        cv2.putText(img, s, (660, y), 0, size, c, 2, cv2.LINE_AA)

    cv2.putText(
        img, "SYNAPSE  /  11.7     Finger extension", (20, 42), 0, 0.87, green, 2
    )
    cv2.putText(
        img,
        "Right hand   |   Keep wrist still   |   Q exit   |   No camera images saved",
        (20, 583),
        0,
        0.65,
        green,
        2,
    )
    if not row:
        txt(260, "All saved. Press Q.", 1, green)
        return img
    seq = timeline(row)
    title = (
        "Trial " + row["order"] + " / 10"
        if row["mode"] == "scored"
        else row["mode"].upper()
    )
    txt(85, title + "    " + row["id"], 0.79, green)
    shape = seq[1][2] if row["mode"] in ("practice", "scored") else seq[0][2]
    tips = {
        "OPEN": "Upright, all fingers straight and apart",
        "PINCH": "Touch thumb and index, last 3 straight",
        "CURL": "Fold last 3, thumb and index apart",
        "SLOW TIP": "Bend slowly toward lens over 3 s",
        "STAY FRONT": "Keep palm facing camera",
        "HOLD": "Stay still in this position",
        "RETURN": "Straighten wrist, open all fingers",
    }
    if review:
        txt(214, "Followed the cue?", 1)
        txt(305, "Y   Yes       N   Mistake", 0.92, green)
        if row["id"] == "T2":
            txt(410, "Rest after T2. Next: X2", 0.7, yellow)
    elif phase is None:
        txt(140, "  >  ".join(p for a, b, p in seq), 0.74, yellow)
        txt(
            186,
            "Hold for 2 seconds"
            if len(seq) == 1
            else "Shape: " + shape + "   /   " + seq[2][2],
            0.61,
        )
        txt(
            239,
            "Target 40 cm   /   Est. " + (f"{depth:.1f} cm" if depth else "--"),
            0.72,
        )
        txt(
            287,
            "Show right hand"
            if not depth
            else "MOVE CLOSER"
            if depth > 43
            else "MOVE FARTHER"
            if depth < 37
            else "IN RANGE",
            0.87,
            green,
        )
        txt(341, "Start: " + tips[seq[0][2]], 0.72)
        if len(seq) > 1:
            txt(385, "Then: " + tips[shape], 0.62)
        txt(448, "ENTER to begin", 0.94, green)
        txt(
            511,
            "Rest first, then resume"
            if row["id"] == "X2" and status == "Saved T2"
            else status,
            0.57,
            yellow,
        )
    else:
        i = cue(seq, phase) if phase >= 0 else -1
        p, end = ("GET READY", 0) if i < 0 else (seq[i][2], seq[i][1])
        txt(194, p, 1.6, yellow)
        txt(252, tips.get(p, "Hold the starting pose"), 0.77)
        if p in ("SLOW TIP", "STAY FRONT", "HOLD"):
            txt(
                310,
                "KEEP " + shape + "   /   " + tips[shape].replace("Upright, ", ""),
                0.7,
                green,
            )
        txt(391, f"{end - phase:.1f} s", 1.6, green)
        txt(482, "Next: " + (seq[i + 1][2] if i + 1 < len(seq) else "Finish"), 0.85)
    if row["mode"] == "practice":
        a = f"{theta:.1f} deg" if theta is not None and np.isfinite(theta) else "-"
        txt(
            551,
            f"Diagnostic  {a}   Extended {ext if ext is not None else '-'}/3   {fault or 'OK'}",
            0.58,
            yellow,
        )
    return img


def diagnostic(m, f, reason):
    if reason != "geometry":
        return reason
    if not m:
        return "no hand"
    if f.get("extended", 0) < 2:
        return "short fingers"
    if m["height"] < 30:
        return "palm height"
    if m["width"] < 12:
        return "palm width"
    if not 0.30 <= m["width"] / m["height"] <= 1.35:
        return "aspect ratio"
    return "off screen"


def live(out):
    todo = schedule()
    idx = 0
    counts = {}
    holds = []
    cal = None
    review = False
    start = None
    last = None
    stamp = -1
    bad = 0
    frameid = 0
    decision = Pair()
    status = "Right hand only. 40 cm from lens."
    guide_height = json.loads(Path("reference/Calibration.json").read_text())["height"]
    cap = cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)
    trialkeys = "id trial complete protocol_deviation notes".split()
    try:
        if not cap.isOpened():
            raise RuntimeError("Camera not available")
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        with (
            hand.model(True) as net,
            (out / "Frames.csv").open("w", newline="") as ff,
            (out / "Landmarks.csv").open("w", newline="") as lf,
        ):
            fw = csv.writer(ff)
            lw = csv.writer(lf)
            fw.writerow(header("Frames"))
            lw.writerow(header("Landmarks"))
            cv2.namedWindow(TITLE, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(TITLE, 1100, 610)
            cv2.moveWindow(TITLE, 65, 75)
            t0 = clock()
            while True:
                ok, image = cap.read()
                tr = clock()
                t = tr - t0
                gap = 0 if last is None else 1000 * (tr - last)
                m = world = None
                reason = ""
                pix = []
                wp = []
                if ok and image is not None and image.shape == (480, 640, 3):
                    last = tr
                    bad = 0
                    stamp = max(stamp + 1, int(1000 * t))
                    result = hand.detect(net, image, stamp)
                    if result.hand_landmarks:
                        pix = result.hand_landmarks[0]
                        m = hand.geometry(result, 640, 480)
                        if result.hand_world_landmarks:
                            wp = result.hand_world_landmarks[0]
                        if len(wp) == 21:
                            world = np.array([[p.x, p.y, p.z] for p in wp])
                    else:
                        reason = "no hand"
                else:
                    bad += 1
                    reason = "capture"
                f = signals.features(m, cal)
                n = normal(world)
                theta = angle(n, cal["n0"] if cal else None)
                age = 1000 * (clock() - tr)
                if gap > 150:
                    reason = "gap"
                elif age > 150:
                    reason = "age"
                elif not f.get("geometry"):
                    reason = reason or "geometry"
                valid = not reason
                g = f.get("grip") if valid else None
                if valid and n is None:
                    reason = "no normal"
                key = cv2.waitKey(1) & 255
                if key in (81, 113) or (
                    frameid and cv2.getWindowProperty(TITLE, cv2.WND_PROP_VISIBLE) < 1
                ):
                    break
                if review and key in (89, 121, 78, 110):
                    line(
                        out / "Attempts.csv",
                        trialkeys,
                        [row["id"], label, 1, int(key in (78, 110)), "self-report"],
                    )
                    idx += 1
                    review = False
                    status = "Saved " + label
                row = todo[idx] if idx < len(todo) else None
                if row and start is None and not review and key in (10, 13):
                    if not valid or n is None:
                        status = "Show palm and try Enter again"
                    elif row["mode"] == "scored" and (
                        g is None or g < 35 or theta is None or theta > 30
                    ):
                        status = "Open palm and face lens first"
                    else:
                        ident = row["id"]
                        counts[ident] = counts.get(ident, 0) + 1
                        label = (
                            ident
                            if counts[ident] == 1
                            else ident + "-retry" + str(counts[ident] - 1)
                        )
                        start = t + 1
                        buf = []
                        status = "Recording " + label
                        decision = Pair()
                phase = t - start if start is not None else None
                if start is not None and phase >= float(row["seconds"]):
                    ff.flush()
                    lf.flush()
                    start = None
                    phase = None
                    if row["mode"] == "calibration":
                        good = [x for x in buf if x[0] >= 1 and x[1]]
                        ns = [x[3] for x in good if x[3] is not None]
                        enough = len(good) >= 10 and (idx >= 3 or len(ns) >= 10)
                        line(
                            out / "Attempts.csv",
                            trialkeys,
                            [
                                row["id"],
                                label,
                                1,
                                "",
                                f"{len(good)} valid, {len(ns)} normals, accepted={enough}",
                            ],
                        )
                        if enough:
                            h = {
                                k: float(np.median([x[2][k] for x in good]))
                                for k in fields
                            }
                            line(
                                out / "Holds.csv",
                                ["trial", *fields, "normal_count"],
                                [label, *h.values(), len(ns)],
                            )
                            holds.append((h, ns))
                            idx += 1
                            status = "Saved " + label + "   Relax and reposition"
                            if idx == 6:
                                try:
                                    cal = calibrate(holds)
                                except ValueError:
                                    idx = 0
                                    holds = []
                                    status = "Calibration failed. Repeat from C1."
                                else:
                                    (out / "Calibration.json").write_text(
                                        json.dumps(cal, indent=2)
                                    )
                                    status = "Calibration saved. Practice is unscored."
                        else:
                            status = "Too few valid readings. Repeat " + row["id"]
                    elif row["mode"] == "practice":
                        line(
                            out / "Attempts.csv",
                            trialkeys,
                            [row["id"], label, 1, "", "practice"],
                        )
                        idx += 1
                        status = "Saved " + label
                    else:
                        review = True
                        status = "Did you follow the prompt? Y or N"
                    print(status, flush=True)
                    row = todo[idx] if idx < len(todo) else None
                    decision = Pair()
                active = start is not None and phase >= 0
                if active and not buf:
                    decision = Pair()
                states = decision.step(g, theta, valid, gap, age)
                if active:
                    buf.append((phase, valid, f, n))
                    prefix = [out.name, label, frameid]
                    seq = timeline(row)
                    i = cue(seq, phase)
                    if len(buf) == 1 or i != last_i:
                        line(
                            out / "Markers.csv",
                            ["trial", "frame", "time_s", "phase_s", "prompt"],
                            [label, frameid, t, phase, seq[i][2]],
                        )
                    last_i = i
                    fw.writerow(
                        [
                            *prefix,
                            t,
                            phase,
                            gap,
                            age,
                            int(bool(pix)),
                            int(valid),
                            int(n is not None),
                            f.get("ph"),
                            g,
                            f.get("extended"),
                            *(n if n is not None else [None] * 3),
                            theta,
                            *states,
                            reason,
                        ]
                    )
                    for j in range(21):
                        vals = (
                            [pix[j].x * 640, pix[j].y * 480]
                            if j < len(pix)
                            else [None] * 2
                        )
                        vals += (
                            [wp[j].x, wp[j].y, wp[j].z] if j < len(wp) else [None] * 3
                        )
                        lw.writerow(
                            [
                                *prefix,
                                j,
                                *[
                                    v if v is not None and np.isfinite(v) else None
                                    for v in vals
                                ],
                            ]
                        )
                    if len(buf) % 10 == 0:
                        ff.flush()
                        lf.flush()
                depth = f.get("depth") if valid else None
                if cal is None and guide_height and valid and f.get("height", 0) > 0:
                    depth = 40 * guide_height / f["height"]
                img = panel(
                    m,
                    row,
                    phase,
                    status,
                    valid,
                    len(pix) == len(wp) == 21,
                    states,
                    g,
                    theta,
                    review,
                    depth,
                    f.get("extended"),
                    diagnostic(m, f, reason),
                )
                cv2.imshow(TITLE, img)
                if key in (83, 115):
                    cv2.imwrite(str(out / f"Diagram-{frameid}.png"), img)
                if frameid == 0:
                    print("Preview started", flush=True)
                frameid += 1
                if bad >= 12:
                    break
            if start is not None or review:
                line(
                    out / "Attempts.csv",
                    trialkeys,
                    [row["id"], label, int(review), "", "exited"],
                )
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    checks()
    rows = schedule()
    assert len(rows) == 18 and all(
        bool(r["order"]) == (r["mode"] == "scored") for r in rows
    )
    for r in rows:
        assert timeline(r)[-1][1] == float(r["seconds"])
        print(r["id"], [p for a, b, p in timeline(r)])
    if len(sys.argv) == 1:
        live(new())
