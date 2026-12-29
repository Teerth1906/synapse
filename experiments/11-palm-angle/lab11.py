"""Synapse 11. Classification only. No raw image storage."""

import csv
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from time import perf_counter as clock

import cv2
import numpy as np

sys.path.insert(0, "../09.5-gestures")
import signals05 as signals

import hand_lab as hand

TITLE = "Synapse 11 | Grip signal lab"
settings = {
    "angle_max": 30,
    "close": 20,
    "open": 35,
    "max_age_ms": 150,
    "ready_s": 1,
    "frame": [640, 480],
    "camera": 0,
}
fields = ["width", "height", "ratio", "angle", "pinch", "ph", "pw"]


def read(p):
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


PILOT = Path("results/20261227-210050-323454")


def schedule():
    return read(PILOT / "Schedule.csv")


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
    out = Path("runs") / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    out.mkdir(parents=True)
    for name in ["lab11.py", "Predictions.md", "Checks.csv", "Start.md"]:
        shutil.copy(name, out)
    shutil.copy(PILOT / "Schedule.csv", out)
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


def panel(m, row, phase, status, valid, paired, states, g, theta, review, depth=None):
    img = np.full((610, 1100, 3), (41, 29, 17), np.uint8)
    left = np.zeros((480, 640, 3), np.uint8)
    hand.draw(left, m)
    img[64:544, :640] = cv2.flip(left, 1)
    white = (245, 245, 245)
    yellow = (80, 210, 255)
    green = (160, 239, 106)

    def txt(x, y, s, size=0.61, color=white):
        cv2.putText(
            img,
            s,
            (x, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            size,
            color,
            2 if size > 0.69 else 1,
            cv2.LINE_AA,
        )

    txt(20, 39, "SYNAPSE   /   11      GRIP SIGNAL LAB", 0.79)
    txt(665, 39, "LANDMARKS ONLY", 0.65, green)
    if row:
        mode = row["mode"]
        gesture = row["gesture"]
        if row.get("order"):
            txt(665, 108, f"TRIAL {row['order']} / 10     {row['id']}", 0.80, green)
            active = phase is not None and 2 <= phase < 4
            distance = row["distance_cm"].split(" to ")[
                int(active and gesture == "reach")
            ]
            act = {
                "pinch": "PINCH",
                "tip": "TIP FINGERS TO LENS",
                "side": "PINKY EDGE TO LENS",
                "reach": "MOVE CLOSER",
                "fist": "RELAXED FIST",
            }[gesture]
            measured = depth is not None and np.isfinite(depth)
            offset = depth - float(distance) if measured else None
            txt(665, 149, "TARGET", 0.56, white)
            txt(855, 149, "EST. DISTANCE", 0.56, white)
            txt(665, 193, distance + " cm", 1.05, yellow)
            txt(
                855,
                193,
                f"{depth:.1f} cm" if measured else "-- cm",
                1.05,
                green if measured and abs(offset) <= 3 else white,
            )
            if active and gesture in ("tip", "side", "fist"):
                hint = "Hold wrist in place. Ignore distance."
            elif not measured:
                hint = "Show your open palm"
            elif theta is None or theta > 20:
                hint = "Tilt affects distance. Face the lens."
            elif abs(offset) <= 3:
                hint = "In range - hold steady"
            else:
                hint = (
                    "Move closer to camera"
                    if offset > 0
                    else "Move farther from camera"
                )
            txt(665, 238, hint, 0.59, green if hint.startswith("In range") else yellow)
            if review:
                txt(665, 310, "Followed the cue?", 0.85)
                txt(665, 369, "Y  Yes      N  Mistake", 0.8, green)
            elif phase is None:
                txt(665, 297, act, 0.85)
                txt(665, 350, "Start with an open palm", 0.65)
                txt(
                    665,
                    410,
                    "ENTER to start"
                    if valid and paired
                    else "Show your open right hand",
                    0.75,
                    green,
                )
            else:
                msg = (
                    "GET READY"
                    if phase < 0
                    else "OPEN PALM"
                    if phase < 2
                    else act
                    if active
                    else "RETURN OPEN"
                )
                txt(665, 305, msg, 0.88)
                lefttime = -phase if phase < 0 else 2 - phase % 2
                txt(665, 383, f"{lefttime:.1f} s", 1.24, green)
            txt(665, 485, status[:47], 0.51)
            txt(
                16,
                585,
                "ENTER  start    |    Y  correct    N  mistake    |    Q  exit     |    Landmarks only",
                0.62,
            )
            return img
        txt(
            665,
            104,
            row["id"]
            + "   "
            + (mode.upper() if mode != "scored" else "BLOCK " + row["block"]),
            0.8,
            green,
        )
        act = {
            "open": "OPEN PALM",
            "pinch": "PINCH",
            "tip": "FINGERTIPS TO LENS",
            "side": "PINKY EDGE TO LENS",
            "reach": "MOVE PALM",
            "fist": "RELAXED FIST",
        }[gesture]
        txt(665, 149, act + "   /   " + row["distance_cm"] + " cm", 0.62)
        msg = "ENTER to begin"
        if phase is not None:
            if phase < 0:
                msg = "GET READY"
            elif mode == "calibration":
                msg = "HOLD " + act
            elif phase < 2:
                msg = "OPEN PALM"
            elif phase < 4:
                msg = act
            else:
                msg = "RETURN OPEN"
            lefttime = -phase if phase < 0 else 2 - phase % 2
            txt(665, 265, f"{lefttime:.1f} s", 1.15, green)
        elif review:
            msg = "Y correct   /   N mistake"
        txt(665, 208, msg, 0.86, yellow)
        if mode == "calibration":
            est = f"{depth:.1f} cm" if depth is not None else "-- cm"
            txt(665, 320, "Est. distance   " + est, 0.78, green)
            txt(665, 362, "Previous guide only. Aim for 40 cm.", 0.56, white)
        elif mode != "scored" and theta is not None and g is not None:
            txt(665, 320, f"Opening {g:.0f}%     Angle {theta:.1f} deg")
            if mode == "practice" and depth is not None:
                txt(665, 362, f"Est. distance   {depth:.1f} cm", 0.7, green)
            else:
                txt(665, 362, f"A  {states[0]}      B  {states[1]}", 0.65, green)
        if mode != "scored" or phase is None:
            txt(
                665,
                417,
                "21 + 21 points ready"
                if paired and valid
                else "Show right hand, wrist in view",
                0.59,
                green if paired and valid else yellow,
            )
    else:
        txt(662, 180, "All trials saved. Q to finish.", 0.77, green)
    txt(665, 485, status[:47], 0.51)
    txt(
        16,
        585,
        "ENTER  start     S  save diagram     Q  exit       |       No camera images saved",
        0.62,
    )
    return img


def live(out):
    todo = schedule()
    row = todo[0]
    label = ""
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
    guide_height = json.loads((PILOT / "Resume.json").read_text())[
        "display_only_height_px"
    ]
    cap = cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)
    trialkeys = ["id", "trial", "complete", "protocol_deviation", "notes"]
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
    if "--check" not in sys.argv:
        live(new())
