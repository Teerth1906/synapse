"""Entry 10 stationary holds. Run from the 09-live directory with PYTHONPATH=."""

import csv
import json
import shutil
import sys
from collections import deque
from pathlib import Path
from time import perf_counter as clock

import bench as b
import cv2
import ik08 as ik
import mapping04 as xy
import mujoco as mj
import numpy as np
import signals05 as gestures

import hand_lab as hand

norm = np.linalg.norm
P = b.position(b.neutral)
LIMIT = np.array([0.0, 40.0, 35.0])
TRIAL = mj.MjData(b.model)
VIEW = mj.MjData(b.model)
CAM = mj.MjvCamera()
mj.mjv_defaultCamera(CAM)
CAM.azimuth = 155
CAM.elevation = -18
CAM.distance = 0.78
CAM.lookat[:] = (0.21, 0, 0.16)
TITLE = "Synapse 10 | Stationary holds"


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


def runfolder(mode):
    out = b.new_run()
    print(out, flush=True)
    (out / "Settings.json").write_text(
        json.dumps(
            {
                "mode": mode,
                "neutral": P.tolist(),
                "half_spans": LIMIT.tolist(),
                "step_mm": 4,
                "angle_deg": 5,
                "ik_mm": 1,
                "timeout_ms": 150,
                "activation_s": 2,
                "alignment_mm": 8,
                "render": [320, 240],
                "camera": 0,
                "frame": [640, 480],
                "extra_filter": False,
            },
            indent=2,
        )
    )
    shutil.copy(__file__, out / "controller.py")
    if Path("04b-reference.csv").exists():
        shutil.copy("04b-reference.csv", out)
    return out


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


def render(renderer, q):
    forward(VIEW, q)
    assert VIEW.ncon == 0
    renderer.update_scene(VIEW, camera=CAM)
    rgb = renderer.render()
    return cv2.resize(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), (640, 480))


def dry(out):
    q = b.neutral.copy()
    hits = 0
    with mj.Renderer(b.model, height=240, width=320) as renderer:
        for row in b.read("DryRun.csv"):
            i = int(row["sample"])
            y, z = float(row["dy_mm"]), float(row["dz_mm"])
            goal = P + [0, y, z]
            for k in range(1, 41):
                before = b.position(q)
                r = propose(goal, q)
                ok = r["reason"] == "ok"
                q = r["q"]
                p = forward(VIEW, q)
                err = norm(p - goal)
                write(
                    out,
                    "DryRun",
                    [
                        i,
                        y,
                        z,
                        err,
                        r["contacts"],
                        int(ok),
                        r["jump"],
                        r["reason"],
                        k,
                        *r["request"],
                        *p,
                        *np.rad2deg(q),
                        r["error"],
                    ],
                    ",update,request_x,request_y,request_z,x,y,z,pan,lift,elbow,flex,roll,ik_error_mm",
                )
                assert norm(r["request"] - before) <= 4.000001
                if not ok or err <= 2:
                    break
            hits += int(ok and err <= 2)
            if i in [1, 2, 4, 6, 8]:
                im = render(renderer, q)
                cv2.imwrite(str(out / f"pose{i}.png"), im)
                cam = renderer.scene.camera[0]
                assert np.cross(cam.forward, cam.up)[1] > 0 and cam.up[2] > 0
    for label, offset in [("NaN", np.nan), ("far", 1000.0)]:
        q = b.neutral.copy()
        r = propose(P + [offset, 0, 0], q)
        assert np.array_equal(q, r["q"]) and r["reason"] != "ok"
        write(
            out,
            "DryRun",
            [
                label,
                None,
                None,
                None,
                None,
                0,
                0,
                r["reason"],
                0,
                *r["request"],
                *b.position(q),
                *np.rad2deg(q),
                None,
            ],
            ",update,request_x,request_y,request_z,x,y,z,pan,lift,elbow,flex,roll,ik_error_mm",
        )
    print(hits, "/17; two faults rejected")
    assert hits == 17


class Controller:
    def __init__(self):
        self.q = b.neutral.copy()
        self.state = "PAUSED"
        self.since = None
        self.reason = "waiting"
        self.p = forward(VIEW, self.q)
        self.ready = False

    def frame(self, goal, issue, space, t, age):
        log = {
            "request": [None] * 3,
            "error": None,
            "steps": None,
            "jump": 0.0,
            "contacts": None,
            "accepted": 0,
            "evaluated": 0,
        }
        if age() > 0.15:
            issue = "stale input"
        if space and self.state == "ACTIVE":
            self.state = "PAUSED"
            self.reason = "manual pause"
            self.since = None
            space = False
        if issue or goal is None:
            if self.state == "ACTIVE":
                self.state = "HOLD"
                self.reason = issue or "no hand"
            self.since = None
            self.ready = False
            return log
        if self.since is None:
            self.since = t
        self.ready = t - self.since >= 2 and norm(goal - self.p) <= 8
        if self.state != "ACTIVE" and space and self.ready:
            self.state = "ACTIVE"
        if self.state != "ACTIVE":
            return log
        r = propose(goal, self.q)
        log.update(r, evaluated=1)
        reason = r["reason"]
        if age() > 0.15:
            reason = "late update"
        if reason != "ok":
            self.state = "HOLD"
            self.reason = reason
            self.since = None
            self.ready = False
            log["jump"] = 0.0
        else:
            self.q = r["q"]
            self.p = forward(VIEW, self.q)
            log["accepted"] = 1
            self.reason = "ok"
        return log


class Tests:
    def __init__(self, out):
        self.out = out
        self.mode = "free"
        self.message = ""
        self.mark = None
        self.i = 0
        self.done = set()
        self.data = []
        self.cue = None
        self.prep = None
        self.loss = None
        self.trigger = None

    def start(self, key, t, ctrl):
        if self.mode != "free" or ctrl.state != "ACTIVE":
            return
        name = {
            "j": "jitter",
            "t": "targets",
            "l": "loss",
            "b": "baseline",
            "f": "alternate",
        }.get(key)
        if not name or name in self.done:
            return
        if name in ["jitter", "targets"] and norm(ctrl.p - P) > 8:
            self.message = "Return to center first"
            return
        self.mode = name
        self.i = 1
        self.start_t = t
        self.data = []
        self.message = ""
        if name == "targets":
            self.targets = iter(b.read("Targets.csv"))
            self.prep = None
            self.cue = None
            self.mark = P.copy()
        if name == "loss":
            self.loss = None
            self.armed = t
            self.lastvalid = t
            self.move = []
            self.trigger = None

    def finish(self, message):
        self.done.add(self.mode)
        self.mode = "free"
        self.message = message
        self.mark = None
        self.cue = None
        self.i = 0
        print(message, flush=True)

    def update(self, t, key, c, log, valid):
        active = c.state == "ACTIVE"
        if self.mode == "targets":
            if self.cue is None:
                if active and norm(c.p - P) <= 8:
                    if self.prep is None:
                        self.prep = t
                    if t - self.prep >= 0.5:
                        self.row = next(self.targets)
                        self.mark = P + [
                            0,
                            float(self.row["dy_mm"]),
                            float(self.row["dz_mm"]),
                        ]
                        self.first = self.inside = None
                        self.cue = "show"
                else:
                    self.prep = None
                self.message = f"{self.i}/12   Return to center and hold"
            else:
                err = norm(c.p - self.mark)
                if err <= 10 and active:
                    if self.first is None:
                        self.first = t
                    if self.inside is None:
                        self.inside = t
                else:
                    self.inside = None
                hit = (
                    active
                    and self.inside is not None
                    and t - self.inside >= 0.5
                    and t - self.cue <= 5
                )
                if hit or not active or t - self.cue >= 5:
                    why = "hit" if hit else "timeout" if active else c.reason
                    write(
                        self.out,
                        "Targets",
                        [self.row[x] for x in ["trial", "direction", "dy_mm", "dz_mm"]]
                        + [
                            self.cue,
                            self.first,
                            t,
                            int(hit),
                            err,
                            int(not active),
                            why,
                        ],
                    )
                    self.i += 1
                    self.cue = self.prep = None
                    self.mark = P.copy()
                    self.message = why + "  |  Return to center"
                    if self.i > 12:
                        self.finish("12 targets complete")
            if self.cue is not None:
                elapsed = 0 if self.cue == "show" else t - self.cue
                self.message = f"{self.i}/12   {self.row['direction'].upper()}   Hold on yellow   {max(0, 5 - elapsed):.1f}s left"
        elif self.mode == "loss":
            kind = "Still" if self.i <= 5 else "Moving"
            prompt = f"{kind} {self.i}/10   "
            if self.loss is None:
                if active:
                    self.lastvalid = t
                    self.move.append((t, c.p.copy()))
                    self.move = [x for x in self.move if t - x[0] < 0.5]
                    self.message = (
                        prompt
                        + ("Hold still" if self.i <= 5 else "Move sideways")
                        + " then remove hand"
                    )
                elif c.state == "HOLD":
                    self.loss = t
                    self.origin = c.q.copy()
                    self.point = c.p.copy()
                    self.drift = self.shift = 0.0
                    self.visible = self.back = None
                    self.cause = c.reason
                    self.travel = (
                        norm(self.move[0][1] - self.point) if self.move else 0.0
                    )
            if self.loss is not None:
                if key == "v" and self.visible is None:
                    self.visible = t
                if valid and self.back is None:
                    self.back = t
                if active:
                    write(
                        self.out,
                        "Recovery",
                        [
                            self.i,
                            self.lastvalid,
                            self.loss,
                            self.loss,
                            self.visible,
                            self.back,
                            t,
                            self.shift,
                            self.drift,
                            int(key != " "),
                            log["jump"],
                            f"{kind} {self.cause} prior travel {self.travel:.2f} mm",
                        ],
                    )
                    self.i += 1
                    self.lastvalid = t
                    self.loss = None
                    self.move = []
                    self.message = "Ready for next removal"
                    if self.i > 10:
                        self.finish("10 recovery trials complete")
                else:
                    self.drift = max(
                        self.drift, max(abs(np.rad2deg(c.q - self.origin)))
                    )
                    self.shift = max(self.shift, norm(c.p - self.point))
                    self.message = prompt + (
                        "Keep hand out"
                        if t - self.loss < 2
                        else "Return off-center, V on return"
                        if self.back is None
                        else "Wait off-center"
                        if t - self.back < 2
                        else "Align rings, then Space"
                    )
        elif self.mode in ("baseline", "alternate", "jitter"):
            limit = 10 if self.mode == "jitter" else 60
            self.message = (
                "Stay still" if limit == 10 else "Move slowly"
            ) + f"   {max(0, limit - t + self.start_t):.1f} s"
        elif key == "x":
            self.message = ""

    def timing(self, t, c, log, valid, rendered, loop_ms):
        if self.mode not in ("baseline", "alternate", "jitter"):
            return
        self.data.append(
            (
                t,
                log["evaluated"],
                log["accepted"],
                rendered,
                loop_ms,
                *c.p,
                valid,
                c.state == "HOLD",
            )
        )
        dt = t - self.start_t
        if dt < (10 if self.mode == "jitter" else 60):
            return
        a = np.array(self.data)
        n, ok, draw = a[:, 1:4].sum(axis=0)
        points = a[a[:, 2] == 1, 5:8]
        rms = (
            np.sqrt(np.mean(np.sum((points - points.mean(axis=0)) ** 2, axis=1)))
            if len(points) > 1
            else None
        )
        gap = max(np.diff(a[:, 0]), default=0) * 1000
        hold = int(a[:, 9].sum())
        note = f"{len(a)} frames, valid {a[:, 8].mean():.4f}, hold frames {hold}, rejected {n - ok:.0f}"
        write(
            self.out,
            "Steady",
            [
                self.mode,
                dt,
                n,
                ok,
                len(a),
                n / dt,
                ok / dt,
                len(a) / dt,
                np.percentile(a[:, 4], 95),
                gap,
                rms,
                note,
                draw,
            ],
            ",renders",
        )
        self.finish(f"{self.mode} finished   {ok / dt:.1f} accepted/s")


WHITE = (237, 246, 255)
GREEN = (145, 242, 78)
GOLD = (50, 210, 255)


def text(img, s, x, y, size=0.58, color=WHITE):
    cv2.putText(
        img,
        s,
        (x, y),
        cv2.FONT_HERSHEY_SIMPLEX,
        size,
        color,
        1 if size < 0.67 else 2,
        cv2.LINE_AA,
    )


def screen(frame, m, arm, c, test, goal, uv, t, hz, issue, cal, helptext):
    left = np.zeros_like(
        frame
    )  # Keep camera pixels out of the preview and screenshots.
    hand.draw(left, m)
    left = cv2.flip(left, 1)
    img = np.full((690, 1280, 3), (42, 30, 19), np.uint8)
    img[58:538, :640] = left
    img[58:538, 640:] = arm
    text(img, "SYNAPSE    /    10      +      " + test.mode.upper(), 20, 37, 0.76)
    text(
        img,
        c.state + "    " + c.reason,
        650,
        37,
        0.68,
        GREEN if c.state == "ACTIVE" else GOLD,
    )
    text(img, f"{hz:.1f} Hz", 1140, 37, 0.65)
    cx, cy = 1140, 417

    def pt(p):
        return (round(cx + (p[1] - P[1]) * 2.55), round(cy - (p[2] - P[2]) * 2.55))

    cv2.rectangle(img, (1012, 296), (1267, 529), (44, 29, 20), -1)
    cv2.rectangle(img, (cx - 102, cy - 89), (cx + 102, cy + 89), (128, 102, 90), 1)
    cv2.drawMarker(img, (cx, cy), WHITE, cv2.MARKER_CROSS, 14, 1)
    if test.mark is not None:
        cv2.circle(img, pt(test.mark), 25, GOLD, 2, cv2.LINE_AA)
    if goal is not None:
        cv2.circle(img, pt(goal), 12, WHITE, 2, cv2.LINE_AA)
    cv2.circle(img, pt(c.p), 6, GREEN, -1, cv2.LINE_AA)
    text(img, "HAND o     TOOL +     Y / Z", 1027, 317, 0.48)

    def xyz(p):
        return "   ".join(f"{v:6.1f}" for v in p)

    if goal is not None:
        text(
            img,
            "Goal   " + xyz(goal) + f" mm     u {uv[0]:+.0f}   v {uv[1]:+.0f}",
            18,
            566,
        )
    else:
        text(img, "Waiting for a valid palm", 18, 566)
    text(img, "Tool   " + xyz(c.p) + " mm", 660, 566)
    if goal is not None:
        text(img, f"Gap {norm(c.p - goal):.1f} mm", 1080, 566, 0.57)
    msg = (
        test.message or "Move slowly left, right, up and down. Stop halfway up for 2 s."
    )
    if c.state != "ACTIVE":
        elapsed = 0 if c.since is None else t - c.since
        msg = (
            "Show open right palm facing camera"
            if goal is None
            else "Move white ring to green dot"
            if norm(goal - c.p) > 8
            else "Press SPACE to start"
            if c.ready
            else f"Hold palm steady   {max(0, 2 - elapsed):.1f} s"
        )
        if test.mode == "loss" and test.loss is not None:
            msg = test.message + "  |  " + msg
    if helptext:
        msg = helptext
    text(img, msg, 20, 605, 0.69 if len(msg) < 82 else 0.57, GOLD)
    text(
        img,
        "S  start hold      C  calibrate before first hold      Q  exit      |      Arm locked",
        20,
        644,
        0.55,
    )
    text(
        img,
        "White ring = hand     Yellow circle = target     Green dot = fixed arm     |     No camera pixels saved",
        20,
        673,
        0.54,
    )
    return img


def live(out):
    from guide10 import Guide

    guide = Guide(out, P)
    ref = Path("04b-reference.csv")
    if Path("latest-calibration.txt").exists():
        ref = Path(Path("latest-calibration.txt").read_text().strip())
    cal = xy.load_calibration(ref) if ref.exists() else None
    if cal:
        shutil.copy(ref, out / "UsedCalibration.csv")
    ctrl = Controller()
    test = Tests(out)
    stamp = -1
    failures = 0
    last = None
    history = deque()
    n = 0
    calibrating = False
    prompts = ""
    cap = cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)
    try:
        if not cap.isOpened():
            raise RuntimeError("Cannot open FaceTime camera 0")
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        with (
            hand.model(True) as net,
            mj.Renderer(b.model, height=240, width=320) as renderer,
        ):
            arm = render(renderer, ctrl.q)
            cv2.namedWindow(TITLE, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(TITLE, 1152, 621)
            cv2.moveWindow(TITLE, 40, 65)
            t0 = clock()
            last_done = None
            while True:
                begin = clock()
                ok, frame = cap.read()
                tr = clock()
                t = tr - t0
                ok = ok and frame is not None and frame.shape == (480, 640, 3)
                issue = ""
                m = None
                if ok:
                    failures = 0
                    if last is not None and tr - last > 0.15:
                        issue = "read gap"
                    last = tr
                    stamp = max(stamp + 1, int(t * 1000))
                    m = hand.geometry(hand.detect(net, frame, stamp), 640, 480)
                else:
                    failures += 1
                    frame = np.zeros((480, 640, 3), np.uint8)
                    issue = "camera error"
                f = gestures.features(m, None)
                valid = f.get("geometry") == 1
                if not valid and not issue:
                    issue = "geometry" if m else "no hand"
                track = clock()
                keycode = cv2.waitKey(1) & 255
                key = chr(keycode).lower() if keycode < 128 else ""
                if key == "q" or (
                    n and cv2.getWindowProperty(TITLE, cv2.WND_PROP_VISIBLE) < 1
                ):
                    break
                if key == "r" and ctrl.state == "PAUSED" and test.mode == "free":
                    ctrl = Controller()
                    test.message = ""
                if (
                    not guide.locked
                    and key == "c"
                    and ctrl.state == "PAUSED"
                    and test.mode == "free"
                ):
                    calibrating = True
                    samples = []
                    medians = {}
                    phase = t
                if calibrating:
                    pose = xy.POSES[len(medians)]
                    prompts = f"Calibration   {pose.upper()}   hold palm   {max(0, 3 - t + phase):.1f}s"
                    if valid and t - phase >= 2:
                        samples.append([m["cx"], m["cy"]])
                    if t - phase >= 3:
                        if len(samples) >= 10:
                            medians[pose] = np.median(samples, axis=0)
                        samples = []
                        phase = t
                        if len(medians) == 5:
                            calibrating = False
                            try:
                                fresh = xy.validate_calibration(medians)
                                path = out / f"Calibration-{n}.csv"
                                with path.open("w") as fh:
                                    fh.write(
                                        Path("templates/Calibration.csv")
                                        .read_text()
                                        .strip()
                                        + "\n"
                                    )
                                    csv.writer(fh).writerows(
                                        [
                                            [p, *v, 0, "640x480"]
                                            for p, v in fresh.items()
                                        ]
                                    )
                                cal = xy.load_calibration(path)
                                Path("latest-calibration.txt").write_text(str(path))
                                prompts = ""
                            except ValueError:
                                prompts = "Invalid calibration. C to retry."
                uv = [None, None]
                goal = None
                if valid and cal and not calibrating:
                    uv = xy.limit_position(xy.map_position((m["cx"], m["cy"]), cal))
                    goal = P + [0, 0.4 * uv[0], 0.35 * uv[1]]
                if not cal and not calibrating:
                    prompts = "C to calibrate"
                start = clock()
                log = ctrl.frame(goal, issue, False, t, lambda tr=tr: clock() - tr)
                committed = clock()
                now = committed - t0
                assert ctrl.state == "PAUSED" and not log["accepted"]
                test.update(now, key, ctrl, log, valid)
                mode, trial = test.mode, test.i
                targeterr = norm(test.mark - ctrl.p) if test.mark is not None else None
                draw = mode != "alternate" or n % 2 == 0
                if draw:
                    arm = render(renderer, ctrl.q)
                rendered = clock()
                history.append((now, log["accepted"]))
                while len(history) > 1 and history[0][0] < now - 1:
                    history.popleft()
                mark = False
                if not calibrating and cal:
                    prompts, mark = guide.step(key, n, t, goal, issue, test)
                panel = screen(
                    frame,
                    m,
                    arm,
                    ctrl,
                    test,
                    goal,
                    uv,
                    t,
                    len(history),
                    issue,
                    cal,
                    prompts,
                )
                cv2.imshow(TITLE, panel)
                if test.cue == "show":
                    test.cue = clock() - t0
                if mark:
                    cv2.imwrite(str(out / f"Hand-{n}.png"), panel)
                    print("Saved image", n, flush=True)
                done = clock()
                gap = None if last_done is None else 1000 * (done - last_done)
                last_done = done
                loop = 1000 * (done - begin)
                row = [
                    n,
                    t,
                    mode,
                    ctrl.state,
                    trial,
                    int(m is not None),
                    int(valid),
                    f.get("cx"),
                    f.get("cy"),
                    *uv,
                    *(goal if goal is not None else [None] * 3),
                    *log["request"],
                    *ctrl.p,
                    log["error"],
                    targeterr,
                    log["steps"],
                    log["jump"],
                    log["contacts"],
                    log["accepted"],
                    ctrl.reason,
                    *np.rad2deg(ctrl.q),
                    0.0,
                    (tr - begin) * 1000,
                    (track - tr) * 1000,
                    (committed - start) * 1000,
                    (rendered - committed) * 1000,
                    loop,
                    now,
                    done - t0,
                    gap,
                    log["evaluated"],
                    issue,
                    int(draw),
                    test.cue,
                ]
                write(
                    out,
                    "Frames",
                    row,
                    ",commit_s,display_s,interval_ms,evaluated,issue,rendered,cue_s",
                )
                test.timing(done - t0, ctrl, log, valid, draw, loop)
                if n == 0:
                    print("Live preview started", frame.shape, flush=True)
                n += 1
                if failures >= 12:
                    raise RuntimeError("Persistent camera failure")
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    mode = "dry" if "--dry" in sys.argv else "live"
    out = runfolder(mode)
    (dry if mode == "dry" else live)(out)
