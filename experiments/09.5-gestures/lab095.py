"""Measure reach, roll and pinch separately in a static SO-101 preview."""

import csv
import itertools
import json
import shutil
import sys
from pathlib import Path
from time import perf_counter as clock

import bench as b
import cv2
import ik08 as ik
import mujoco as mj
import numpy as np
import signals05 as gestures

import hand_lab as hand

norm = np.linalg.norm
P = b.position(b.neutral)
LIMIT = np.array([15.0, 0.0, 0.0])
TRIAL = mj.MjData(b.model)
VIEW = mj.MjData(b.model)
CAM = mj.MjvCamera()
mj.mjv_defaultCamera(CAM)
CAM.azimuth = 155
CAM.elevation = -18
CAM.distance = 0.78
CAM.lookat[:] = (0.21, 0, 0.16)
TITLE = "Synapse 09.5 | Gesture lab"


def write(out, name, row, extra=""):
    path = out / (name + ".csv")
    new = not path.exists()
    header = (Path("templates", name + ".csv").read_text().strip() + extra).split(",")
    assert len(header) == len(row), (name, len(header), len(row))
    with path.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(header)
        w.writerow(row)


def forward(data, q, jaw=0.0):
    angles = np.r_[q, jaw]
    limits = b.model.jnt_range
    if not (
        np.isfinite(angles).all()
        and (angles >= limits[:, 0]).all()
        and (angles <= limits[:, 1]).all()
    ):
        raise ValueError("invalid pose")
    data.qpos[:] = angles
    mj.mj_forward(b.model, data)
    return data.site("gripperframe").xpos.copy() * 1000


def propose(goal, last_q):
    r = {
        "q": last_q.copy(),
        "request": [None] * 3,
        "error": None,
        "steps": None,
        "jump": 0.0,
        "contacts": None,
        "reason": "invalid goal",
    }
    if np.shape(goal) != (3,) or not np.isfinite(goal).all():
        return r
    if norm(goal) > b.reach_bound() or np.any(abs(goal - P) > LIMIT + 1e-8):
        r["reason"] = "outside box"
        return r
    current = b.position(last_q)
    delta = goal - current
    request = current + delta * min(1, 4 / max(norm(delta), 1e-12))
    a = ik.solve_one(request, last_q.copy())
    r.update(request=request, steps=a.steps, reason="IK " + a.reason)
    if a.q is None or not b.valid(a.q):
        return r
    point, pairs = b.inspect_pose(a.q)
    check = forward(TRIAL, a.q)
    error = norm(point - request)
    jump = max(abs(np.rad2deg(a.q - last_q)))
    r.update(error=error, contacts=max(len(pairs), TRIAL.ncon))
    if pairs or TRIAL.ncon:
        r["reason"] = "contact"
    elif (
        not np.isfinite(check).all() or not error <= 1 or not norm(check - request) <= 1
    ):
        r["reason"] = "IK error"
    elif jump > 5:
        r["reason"] = "jump"
    else:
        r.update(q=a.q.copy(), jump=jump, reason="ok")
    return r


def render(renderer, q, jaw):
    forward(VIEW, q, jaw)
    assert VIEW.ncon == 0
    renderer.update_scene(VIEW, camera=CAM)
    rgb = renderer.render()
    return cv2.resize(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), (640, 480))


MODES = ["calibration", "reach", "roll", "grip", "shadow"]
SCHEDULE = b.read("Schedule.csv")
FIELDS = ["width", "height", "ratio", "angle", "pinch", "ph", "pw"]


def new(kind):
    out = b.new_run()
    print(out, flush=True)
    shutil.copy(__file__, out / "controller.py")
    shutil.copy("Schedule.csv", out)
    (out / "Settings.json").write_text(
        json.dumps(
            {
                "kind": kind,
                "neutral_mm": P.tolist(),
                "neutral_rad": b.neutral.tolist(),
                "camera": 0,
                "frame": [640, 480],
                "timeout_ms": 150,
                "dwell_s": 2,
                "align": 5,
                "reach_gain": 1.5,
                "span_mm": 15,
                "step_mm": 4,
                "ik_tol_mm": 1,
                "roll_max": 20,
                "jaw_max": 60,
                "caps_deg": [5, 3, 5],
                "closed": 20,
                "released": 35,
            },
            indent=2,
        )
    )
    return out


def commands(f):
    if not f.get("geometry"):
        return {}
    return {
        "reach": float(np.clip(1.5 * (40 - f["depth"]), -15, 15)),
        "roll": float(np.clip(f["degrees"], -20, 20)),
        "grip": 0.6 * f["grip"],
        "shadow": 0.0,
    }


class Control:
    def __init__(self, mode):
        self.mode = mode
        self.a = np.r_[b.neutral, np.deg2rad(60 if mode == "grip" else 0)]
        self.p = forward(TRIAL, self.a[:5], self.a[5])
        assert not TRIAL.ncon
        self.state = "PAUSED"
        self.reason = "reset"
        self.ready = False
        self.since = None
        self.clear()

    def clear(self):
        self.accepted = 0
        self.jump = 0.0
        self.req = self.err = None

    def output(self):
        return {
            "reach": self.p[0] - P[0],
            "roll": np.rad2deg(self.a[4] - b.neutral[4]),
            "grip": np.rad2deg(self.a[5]),
        }.get(self.mode, 0.0)

    def hold(self, reason):
        self.reason = reason
        self.since = None
        self.ready = False
        if self.state == "ACTIVE":
            self.state = "HOLD"

    def commit(self, a, age):
        try:
            p = forward(TRIAL, a[:5], a[5])
        except ValueError:
            return self.hold("limits")
        jump = max(abs(np.rad2deg(a - self.a)))
        if TRIAL.ncon:
            return self.hold("contact")
        if not np.isfinite(p).all():
            return self.hold("nonfinite")
        if jump > (3 if self.mode == "roll" else 5) + 1e-9:
            return self.hold("jump")
        if age() > 0.15:
            return self.hold("stale")
        self.a = a.copy()
        self.p = p
        self.jump = jump
        self.accepted = 1
        self.reason = "ok"

    def update(self, goal, t, age, space=False, issue=""):
        self.clear()
        if (
            space
            and self.state in ["ACTIVE", "HOLD"]
            and (self.state == "ACTIVE" or not self.ready)
        ) and self.state == "ACTIVE":
            self.state = "PAUSED"
            self.since = None
            self.reason = "pause"
            self.ready = False
            return
        if issue or goal is None or not np.isfinite(goal) or age() > 0.15:
            return self.hold(issue or ("stale" if age() > 0.15 else "invalid"))
        if self.since is None:
            self.since = t
        self.ready = t - self.since >= 2 and abs(goal - self.output()) <= 5
        if space and self.ready:
            self.state = "ACTIVE"
        if self.state != "ACTIVE":
            return
        a = self.a.copy()
        if self.mode == "reach":
            r = propose(P + [goal, 0, 0], a[:5])
            self.req, self.err = r["request"][0], r["error"]
            if r["reason"] != "ok":
                return self.hold(r["reason"])
            a[:5] = r["q"]
        elif self.mode in ("roll", "grip"):
            idx, cap = (4, 3) if self.mode == "roll" else (5, 5)
            a[idx] += np.deg2rad(np.clip(goal - self.output(), -cap, cap))
        self.commit(a, age)


def dry(out):
    for mode, seq in [
        ("reach", [0, 15, 0, -15, 0]),
        ("roll", [0, -20, 0, 20, 0]),
        ("grip", [60, 30, 0, 30, 60]),
    ]:
        c = Control(mode)
        c.state = "ACTIVE"
        for i, v in enumerate(seq):
            start = c.output()
            peak = 0.0
            ok = False
            for k in range(1, 41):
                c.update(v, k, lambda: 0)
                peak = max(c.jump, peak)
                shift = norm(c.p - P)
                gap = 1000 * norm(
                    TRIAL.geom("fixed_jaw_box3").xpos
                    - TRIAL.geom("moving_jaw_box3").xpos
                )
                with (out / "Steps.csv").open("a") as f:
                    w = csv.writer(f)
                    if not f.tell():
                        w.writerow(
                            [
                                "mode",
                                "cue",
                                "step",
                                "command",
                                "output",
                                "shift_mm",
                                "proxy_mm",
                                "jump",
                                "contacts",
                                "x",
                                "y",
                                "z",
                                "pan",
                                "lift",
                                "elbow",
                                "flex",
                                "roll",
                                "jaw",
                            ]
                        )
                    w.writerow(
                        [
                            mode,
                            i + 1,
                            k,
                            v,
                            c.output(),
                            shift,
                            gap,
                            c.jump,
                            TRIAL.ncon,
                            *c.p,
                            *np.rad2deg(c.a),
                        ]
                    )
                if not c.accepted:
                    break
                if mode == "reach":
                    ok = norm(c.p - P - [v, 0, 0]) <= 1
                elif mode == "roll":
                    ok = (
                        abs(c.output() - v) <= 0.1
                        and np.array_equal(c.a[:4], b.neutral[:4])
                        and c.a[5] == 0
                    )
                else:
                    ok = (
                        abs(c.output() - v) <= 0.1
                        and shift <= 0.01
                        and np.array_equal(c.a[:5], b.neutral)
                    )
                if ok:
                    break
            write(
                out,
                "Dry",
                [
                    mode + str(i + 1),
                    mode,
                    v,
                    "mm" if mode == "reach" else "deg",
                    start,
                    c.output(),
                    k,
                    TRIAL.ncon,
                    peak,
                    int(ok),
                    f"{c.reason} shift {shift:.5f} proxy {gap:.3f}",
                ],
            )
            assert ok
    for fault in ["nan", "stale", "limits"]:
        c = Control("reach")
        c.state = "ACTIVE"
        before = c.a.copy()
        if fault == "limits":
            test = c.a.copy()
            test[5] = 2.0
            c.commit(test, lambda: 0)
        else:
            c.update(
                np.nan if fault == "nan" else 10,
                0,
                lambda fault=fault: 0.2 if fault == "stale" else 0,
            )
        for t in [1, 4]:
            c.update(0, t, lambda: 0)
        ok = c.state == "HOLD" and np.array_equal(c.a, before)
        write(
            out,
            "Dry",
            [
                fault,
                "guard",
                None,
                None,
                0,
                c.output(),
                0,
                0,
                c.jump,
                int(ok),
                c.reason,
            ],
        )
        assert ok


def cue_text(row, elapsed=None):
    if not row:
        return "Block complete. Pause and choose next mode."
    mode = row["mode"]
    prefix = row["id"] + "   "
    if row["id"].startswith("L"):
        return prefix + "Move a little, remove hand for 2s, return and wait 2s"
    if mode == "calibration":
        s = (
            "Open palm at 40 cm"
            if row["prompt"] == "open"
            else "Touch thumb + index, other fingers up at 40 cm"
        )
    elif mode == "reach":
        s = "Open palm at " + row["reference"] + " cm"
    elif mode == "roll":
        s = {"0": "Upright", "-20": "Tilt left 20 deg", "20": "Tilt right 20 deg"}[
            row["reference"]
        ]
    elif mode == "grip":
        s = (
            "OPEN"
            if elapsed is None or elapsed < 2
            else "PINCH"
            if elapsed < 4
            else "REOPEN"
        )
    else:
        s = (
            "Open at 40 cm"
            if elapsed is None or elapsed < 1
            else row["prompt"].replace("_", " ").upper()
        )
    return (
        prefix
        + s
        + (
            "    |    ENTER to record"
            if elapsed is None
            else f"    {max(0, float(row['seconds']) - elapsed):.1f}s"
        )
    )


class Session:
    def __init__(self, out):
        self.out = out
        self.cal = None
        self.holds = []
        self.counts = {}
        self.done = set()
        self.msg = ""
        self.start = None
        self.setmode("calibration")

    def setmode(self, m):
        self.c = Control(m)
        self.instate = None
        self.display = (
            gestures.state(self.c.output() / 0.6, None) if m == "grip" else None
        )
        self.rows = []
        self.start = None
        self.msg = "Mode reset"
        self.reset = True

    def next(self):
        return next(
            (
                r
                for r in SCHEDULE
                if r["mode"] == self.c.mode
                and r["id"] not in self.done
                and (not r["id"].startswith("L") or "I12" in self.done)
            ),
            None,
        )

    def begin(self, t):
        row = self.next()
        if not row:
            return
        mode = self.c.mode
        if mode not in ("calibration", "shadow") and self.c.state != "ACTIVE":
            self.msg = "Activate with Space first"
            return
        if mode in ("grip", "shadow") and (
            self.instate != "released" or mode == "grip" and self.display != "released"
        ):
            self.msg = "Start with open fingers"
            return
        self.start = t
        self.row = row
        self.rows = []
        self.frozen = None
        self.prev = self.display
        label = row["id"]
        n = self.counts.get(label, 0) + 1
        self.counts[label] = n
        self.label = label if n == 1 else f"{label}-retry{n - 1}"
        self.msg = "Recording"

    def collect(self, t, f, valid, space):
        c = self.c
        elapsed = t - self.start
        mode = c.mode
        ident = self.row["id"]
        d = {
            "f": f,
            "valid": valid,
            "accepted": c.accepted,
            "t": elapsed,
            "output": c.output(),
            "drift": norm(c.p - P),
            "closed": self.instate,
            "display": self.display,
        }
        self.rows.append(d)
        if ident.startswith("L"):
            if self.frozen is None and c.state == "HOLD":
                self.frozen = (t, c.a.copy(), c.reason)
                self.returned = None
                self.drift = 0.0
            if self.frozen:
                if valid and self.returned is None:
                    self.returned = t
                if c.state == "ACTIVE":
                    write(
                        self.out,
                        "Loss",
                        [
                            self.label,
                            mode,
                            self.frozen[0],
                            self.returned,
                            t,
                            self.drift,
                            int(not space),
                            c.jump,
                            self.frozen[2],
                        ],
                    )
                    self.finish()
                else:
                    self.drift = max(
                        self.drift, max(abs(np.rad2deg(c.a - self.frozen[1])))
                    )
            return
        failed = c.state != "ACTIVE" and mode in ("reach", "roll", "grip")
        if elapsed < float(self.row["seconds"]) and not failed:
            return
        action = [v for v in self.rows if v["t"] >= 1]
        validrows = [v for v in action if v["valid"]]
        frac = len(validrows) / max(1, len(action))
        if mode == "calibration":
            if len(validrows) < 10:
                self.start = None
                self.msg = "Too few valid frames. Repeat this pose."
                return
            h = {k: float(np.median([v["f"][k] for v in validrows])) for k in FIELDS}
            write(
                self.out,
                "Calibration",
                [self.label, self.row["prompt"], *h.values(), len(validrows)],
            )
            self.holds.append(h)
            if len(self.holds) == 6:
                try:
                    self.cal = gestures.reference(self.holds)
                except ValueError:
                    self.done.clear()
                    self.holds = []
                    self.start = None
                    self.msg = "Calibration endpoints too close. Repeat from C1."
                    return
                (self.out / "Calibration.json").write_text(
                    json.dumps(self.cal, indent=2)
                )
        elif mode == "shadow":
            v = [r["f"] for r in validrows]
            count = sum(
                a["closed"] != "closed" and z["closed"] == "closed"
                for a, z in itertools.pairwise(action)
            )
            write(
                self.out,
                "Interference",
                [
                    self.label,
                    self.row["prompt"],
                    frac,
                    int(any(r["closed"] == "closed" for r in validrows)),
                    count,
                    max([abs(commands(x)["reach"]) for x in v], default=None),
                    max([abs(commands(x)["roll"]) for x in v], default=None),
                    len(action) - len(v),
                    "inconclusive" if frac < 0.5 else "evaluable",
                ],
            )
        else:
            ref = float(self.row["reference"])
            ok = [v for v in validrows if v["accepted"]]
            raw = output = error = None
            events = []
            reason = c.reason
            if mode == "grip":
                prev = self.prev
                for v in self.rows:
                    if v["display"] != prev:
                        events.append((v["display"], round(v["t"], 5)))
                        prev = v["display"]
                passed = (
                    not failed
                    and len(events) == 2
                    and events[0][0] == "closed"
                    and 2 <= events[0][1] < 4
                    and events[1][0] == "released"
                    and 4 <= events[1][1] <= 6
                )
                reason += str(events)
                frac = sum(v["valid"] for v in self.rows) / len(self.rows)
            else:
                if ok:
                    raw = np.median(
                        [v["f"]["depth" if mode == "reach" else "degrees"] for v in ok]
                    )
                    output = np.median([v["output"] for v in ok])
                    error = abs(output - (1.5 * (40 - ref) if mode == "reach" else ref))
                passed = not failed and len(ok) >= 10 and error <= 5
            write(
                self.out,
                "Trials",
                [
                    self.label,
                    mode,
                    ref,
                    self.row["unit"],
                    frac,
                    raw,
                    output,
                    error,
                    max(v["drift"] for v in self.rows),
                    sum(e[0] == "closed" for e in events),
                    sum(e[0] == "released" for e in events),
                    int(failed),
                    int(passed),
                    reason,
                ],
            )
        self.finish()

    def finish(self):
        self.start = None
        self.done.add(self.row["id"])
        self.msg = self.label + " saved"
        print(self.msg, flush=True)
        if not self.next() and self.c.state == "ACTIVE":
            self.c.state = "PAUSED"
            self.c.ready = False
            self.c.since = None
            self.c.reason = "block complete"


def panel(s, frame, m, f, arm, t, cmd):
    left = np.zeros_like(frame)
    hand.draw(left, m)
    img = np.full((690, 1280, 3), (42, 30, 19), np.uint8)
    img[55:535, :640] = cv2.flip(left, 1)
    img[55:535, 640:] = arm
    c = s.c

    def text(x, y, string, color=(245, 245, 245), scale=0.61):
        cv2.putText(
            img,
            string,
            (x, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            scale,
            color,
            2 if scale > 0.68 else 1,
            cv2.LINE_AA,
        )

    gold = (50, 212, 255)
    mint = (170, 242, 104)
    text(20, 36, "SYNAPSE    /    09.5      " + c.mode.upper(), mint, 0.8)
    text(660, 36, c.state + "    " + c.reason, gold, 0.7)
    if c.mode == "roll" and m:
        a = (639 - round(m["x0"]), 55 + round(m["y0"]))
        for v in [-20, 0, 20]:
            u = np.deg2rad(s.cal["angle"] + v)
            cv2.line(
                img,
                a,
                (a[0] + int(160 * np.sin(u)), a[1] - int(160 * np.cos(u))),
                gold,
                1,
            )
    if cmd:
        text(
            18,
            562,
            f"Depth {f['depth']:.1f} cm     Tilt {f['degrees']:+.1f} deg     Grip {f['grip']:.0f}%",
        )
    else:
        text(
            18,
            562,
            "Palm detected"
            if f.get("geometry")
            else "Show palm  |  Keep wrist and fingers in view",
            mint if f.get("geometry") else gold,
        )
    text(
        650,
        562,
        "XYZ  "
        + "  ".join(f"{x:.1f}" for x in c.p)
        + f"    Roll {np.rad2deg(c.a[4]):+.1f}   Jaw {np.rad2deg(c.a[5]):.1f}",
    )
    msg = cue_text(s.next(), None if s.start is None else t - s.start)
    if (
        s.start is None
        and s.next()
        and c.mode not in ["calibration", "shadow"]
        and c.state != "ACTIVE"
    ):
        msg = (
            "Press SPACE to activate"
            if c.ready
            else f"Hold valid palm for 2 s   |   Align {cmd.get(c.mode, 0):+.1f} with {c.output():+.1f} within 5"
        )
    if c.state == "HOLD":
        msg = (
            "Align and press SPACE to resume"
            if c.ready
            else f"Frozen   |   Align {cmd.get(c.mode, 0):+.1f} with {c.output():+.1f}, wait 2 s"
        )
    if s.cal and c.mode == "calibration":
        msg = "Calibration complete    |    Press 1 for reach"
    if c.mode == "shadow" and s.next() and s.start is not None:
        msg = cue_text(s.next(), t - s.start)
    text(20, 602, msg, gold, 0.76)
    text(
        20,
        638,
        s.msg
        + "     |    1 Reach    2 Roll    3 Grip    4 Shadow    C Calibration    P Pause",
        mint,
    )
    text(
        20,
        673,
        "ENTER record       SPACE start / pause       S save skeleton       Q exit     |     Camera pixels hidden",
    )
    return img


def live(out):
    s = Session(out)
    if "--resume" in sys.argv:
        prev = Path(sys.argv[sys.argv.index("--resume") + 1])
        s.cal = json.loads((prev / "Calibration.json").read_text())
        shutil.copy(prev / "Calibration.json", out)
        s.done.update("C" + str(i) for i in range(1, 7))
        for name in ["Trials", "Interference", "Loss"]:
            if (prev / (name + ".csv")).exists():
                s.done.update(r["id"] for r in b.read(prev / (name + ".csv")))
        if "--final-recovery" in sys.argv:
            saved = json.loads((prev / "Resume.json").read_text())
            s.done.update(saved["retained"])
            s.setmode("roll")
            assert s.next()["id"] == "L2"
            s.setmode("reach")
            assert s.next()["id"] == "L1"
            (out / "Resume.json").write_text(
                json.dumps(
                    {"previous": str(prev), "retained": sorted(s.done), "restart": "L1"}
                )
            )
        if "--retry-roll" in sys.argv:
            assert all("R" + str(i) in s.done for i in range(1, 16))
            s.done = {k for k in s.done if not k.startswith("T")}
            s.setmode("roll")
            assert s.next()["id"] == "T1"
            (out / "Resume.json").write_text(
                json.dumps(
                    {"previous": str(prev), "retained": sorted(s.done), "restart": "T1"}
                )
            )
    cap = cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)
    try:
        if not cap.isOpened():
            raise RuntimeError("Camera unavailable")
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        with (
            hand.model(True) as net,
            mj.Renderer(b.model, height=240, width=320) as renderer,
        ):
            cv2.namedWindow(TITLE, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(TITLE, 1152, 621)
            cv2.moveWindow(TITLE, 35, 60)
            stamp = -1
            last = None
            failures = 0
            t0 = clock()
            n = 0
            while True:
                ok, frame = cap.read()
                read = clock()
                t = read - t0
                issue = ""
                m = None
                if ok and frame is not None and frame.shape == (480, 640, 3):
                    failures = 0
                    if last is not None and read - last > 0.15:
                        issue = "read gap"
                    last = read
                    stamp = max(stamp + 1, int(1000 * t))
                    m = hand.geometry(hand.detect(net, frame, stamp), 640, 480)
                else:
                    issue = "capture"
                    failures += 1
                    frame = np.zeros((480, 640, 3), np.uint8)
                f = gestures.features(m, s.cal)
                geom = f.get("geometry") == 1
                if not geom and not issue:
                    issue = "geometry" if m else "no hand"
                if clock() - read > 0.15:
                    issue = "stale"
                valid = not issue
                if not valid:
                    f = {}
                cmd = commands(f) if s.cal else {}
                code = cv2.waitKey(1) & 255
                key = chr(code).lower() if code < 128 else ""
                if key == "q" or (
                    n and cv2.getWindowProperty(TITLE, cv2.WND_PROP_VISIBLE) < 1
                ):
                    break
                if s.start is None:
                    if key == "p":
                        s.c.state = "PAUSED"
                        s.c.ready = False
                        s.c.since = None
                        s.c.reason = "manual pause"
                    if s.c.state == "PAUSED":
                        if key in ["1", "2", "3", "4"] and s.cal:
                            s.setmode(MODES[int(key)])
                        if key == "c" and not s.cal:
                            s.setmode("calibration")
                c = s.c
                s.instate = gestures.state(f.get("grip"), s.instate)
                if key in ["\r", "\n"] and s.start is None and valid:
                    s.begin(t)
                codeid = s.label if s.start is not None else ""
                phase = round(t - s.start, 5) if codeid else ""
                space = key == " " and c.mode not in ["shadow", "calibration"]
                if (
                    space
                    and codeid
                    and c.state == "ACTIVE"
                    and not codeid.startswith("L")
                ):
                    issue = "manual stop"
                    space = False
                if c.mode not in ["calibration", "shadow"]:
                    c.update(
                        cmd.get(c.mode),
                        t,
                        lambda read=read: clock() - read,
                        space,
                        issue,
                    )
                else:
                    c.clear()
                if c.mode == "grip":
                    s.display = gestures.state(c.output() / 0.6, s.display)
                age = 1000 * (clock() - read)
                p = forward(VIEW, c.a[:5], c.a[5])
                assert not VIEW.ncon
                fields = [
                    t,
                    codeid,
                    c.mode,
                    phase,
                    c.state,
                    int(valid),
                    int(geom),
                    age,
                    *[
                        f.get(k)
                        for k in [
                            "height",
                            "width",
                            "pinch",
                            "ph",
                            "depth",
                            "degrees",
                            "grip",
                        ]
                    ],
                    s.instate,
                    cmd.get("reach"),
                    c.req,
                    c.err,
                    cmd.get("roll"),
                    cmd.get("grip"),
                    *np.rad2deg(c.a),
                    *p,
                    VIEW.ncon,
                    c.jump,
                    c.accepted,
                    issue or c.reason,
                    s.display,
                    int(s.reset),
                    f.get("ratio"),
                    f.get("angle"),
                    f.get("pw"),
                ]
                write(out, "Frames", fields, ",display_state,reset,ratio,angle,pw")
                s.reset = False
                if codeid:
                    s.collect(t, f, valid, space)
                arm = render(renderer, c.a[:5], c.a[5])
                img = panel(s, frame, m, f, arm, t, cmd)
                cv2.imshow(TITLE, img)
                if key == "s":
                    cv2.imwrite(str(out / f"Diagram-{n}.png"), img)
                n += 1
                if failures >= 12:
                    break
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    offline = "--dry" in sys.argv
    out = new("dry" if offline else "live")
    if offline:
        dry(out)
        with mj.Renderer(b.model, height=240, width=320) as renderer:
            s = Session(out)
            im = panel(
                s,
                np.full((480, 640, 3), 255, np.uint8),
                None,
                {},
                render(renderer, s.c.a[:5], 0),
                0,
                {},
            )
            assert not im[55:535, :640].any()
            cv2.imwrite(str(out / "Privacy-check.png"), im)
    else:
        live(out)
