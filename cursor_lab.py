"""Synapse 04: virtual XY only. No robot or OS pointer commands."""

import argparse
import csv
import math
from datetime import datetime
from pathlib import Path
from statistics import mean, median
from time import perf_counter, sleep

import cv2
import numpy as np

import hand_lab as hand

ROOT = Path(__file__).resolve().parent
POSES = ["neutral", "left", "right", "up", "down"]
TITLE = "Synapse 04  |  Virtual XY"
INK = (240, 237, 221)
MINT = (174, 230, 76)
GOLD = (74, 196, 255)
BG = (36, 25, 15)
ZERO = (0.0, 0.0)
BOUND = [
    ("L", (-100, 0)),
    ("R", (100, 0)),
    ("U", (0, 100)),
    ("D", (0, -100)),
    ("UL", (-100, 100)),
    ("UR", (100, 100)),
    ("LL", (-100, -100)),
    ("LR", (100, -100)),
]
with (ROOT / "cursor_targets.csv").open() as f:
    TARGETS = [(r["target"], (int(r["X"]), int(r["Y"]))) for r in csv.DictReader(f)]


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


def filter_position(old, new, alpha):
    return tuple(a + alpha * (b - a) for a, b in zip(old, new))


def screen(p):
    return round(320 + 2.8 * p[0]), round(320 - 2.8 * p[1])


class Control:
    def __init__(self):
        self.xy = ZERO
        self.active = False
        self.reason = "Align ring with dot, press SPACE"
        self.alpha = 1.0

    def update(self, p, dt, age, space):
        if p is None or max(dt, age) > 0.150:
            self.active = False
            self.reason = "Hand lost" if p is None else "Stale sample"
        elif space and self.active:
            self.active = False
            self.reason = "Manual pause"
        elif space:
            self.active = math.dist(p, self.xy) <= 10
            self.reason = "" if self.active else "Move ring closer to dot"
        if self.active:
            self.xy = limit_position(filter_position(self.xy, p, self.alpha))


def text(img, s, x, y, color=INK, scale=0.58):
    cv2.putText(img, s, (x, y), 0, scale, color, 1, cv2.LINE_AA)


def workspace(ctrl, p, target, progress=0):
    img = np.full((640, 640, 3), BG, np.uint8)
    for a in range(40, 601, 70):
        color = (98, 82, 62) if a == 320 else (57, 43, 28)
        cv2.line(img, (40, a), (600, a), color)
        cv2.line(img, (a, 40), (a, 600), color)
    cv2.rectangle(img, (40, 40), (600, 600), (130, 108, 80), 1)
    for x, y, label in [
        (304, 28, "+Y"),
        (306, 626, "-Y"),
        (5, 326, "-X"),
        (607, 326, "+X"),
    ]:
        text(img, label, x, y)
    if target is not None:
        q = screen(target)
        cv2.circle(img, q, 28, GOLD, 2, cv2.LINE_AA)
        cv2.ellipse(img, q, (32, 32), -90, 0, 360 * progress, MINT, 4, cv2.LINE_AA)
    if p is not None and not ctrl.active:
        cv2.circle(img, screen(p), 14, GOLD, 2, cv2.LINE_AA)
    cv2.circle(img, screen(ctrl.xy), 8, MINT, -1, cv2.LINE_AA)
    return img


def append(path, row):
    new = not path.exists()
    with path.open("a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(row))
        if new:
            writer.writeheader()
        writer.writerow(row)


def replay(folder, tag, trace, target, move):
    # Apply each smoother to exactly the same bounded samples.
    baseline = None
    for alpha in (1.0, 0.5, 0.2):
        points = []
        p = trace[0][1]
        for t, raw in trace:
            p = filter_position(p, raw, alpha)
            points.append(p)
        center = tuple(map(mean, zip(*points)))
        jitter = math.sqrt(mean(math.dist(x, center) ** 2 for x in points))
        crossing = (
            next(
                (t for (t, _), pt in zip(trace, points) if pt[0] * target[0] >= 0), None
            )
            if move
            else None
        )
        if alpha == 1:
            baseline = crossing if move else jitter
        append(
            folder / "filters.csv",
            {
                "trial": tag,
                "alpha": alpha,
                "rms": None if move else jitter,
                "offset": None if move else math.dist(center, target),
                "reduction_pct": 100 * (1 - jitter / baseline)
                if not move and baseline
                else None,
                "crossing_s": crossing,
                "delay_ms": 1000 * (crossing - baseline)
                if move and crossing is not None and baseline is not None
                else None,
            },
        )


class Lab:
    def __init__(self, folder, c=None):
        self.folder = folder
        self.c = c or {}
        self.cal = not bool(c)
        self.hold = []
        self.ctrl = Control()
        self.round = 1
        self.mode = ""
        self.index = 0
        self.start = None
        self.target = None
        self.message = (
            "SPACE to capture" if self.cal else "Align ring with dot, press SPACE"
        )
        self.dwell = None
        self.serial = 0
        self.p = None
        if c:
            self.save_cal()

    def save_cal(self):
        hand.export(
            self.folder / f"calibration-{self.round}.csv",
            [
                {
                    "pose": k,
                    "median_cx_px": v[0],
                    "median_cy_px": v[1],
                    "camera_index": 0,
                    "frame_size": "640x480",
                }
                for k, v in self.c.items()
            ],
        )

    def calibrate(self, pt, t, key, stale):
        pose = POSES[len(self.c)]
        if not pt or stale:
            self.hold = []
            self.message = "Show palm, then SPACE to start this pose"
        elif key == " " or self.hold:
            self.hold.append((t, pt))
            left = 2 - (t - self.hold[0][0])
            self.message = f"Hold still   {max(left, 0):.1f} s"
            if left <= 0:
                self.c[pose] = tuple(
                    map(median, zip(*(v for s, v in self.hold if s >= t - 1)))
                )
                self.hold = []
                self.message = "Saved " + pose + " | Move to next pose, press SPACE"
                self.save_cal()
                if len(self.c) == 5:
                    try:
                        validate_calibration(self.c)
                    except ValueError as e:
                        self.round += 1
                        self.c = {}
                        self.message = str(e) + " | Retry with SPACE"
                    else:
                        self.cal = False
                        self.message = (
                            "Return to neutral. Align ring and dot, press SPACE"
                        )
                return pose

    def begin(self, mode, t):
        self.mode = mode
        self.ctrl.alpha = 1
        self.index = 0
        self.serial += 1
        self.next(t)

    def next(self, t):
        self.start = None
        self.dwell = None
        self.target = None
        self.trace = []
        self.phase = ""
        self.count = self.hits = self.gaps = self.pauses = 0
        self.maxgap = 0
        self.wait = t + 0.6
        self.message = "Get ready"
        if self.mode in ("practice", "scored"):
            self.target = TARGETS[self.index][1]
        if self.mode == "steady":
            self.target = [ZERO, (-75, 0), (75, 0)][self.index]
        if self.mode == "move":
            self.target = (-75 if self.index % 2 == 0 else 75, 0)
        if self.mode == "bounds":
            self.target = BOUND[self.index][1]

    def tag(self):
        if self.cal:
            return "cal" + str(self.round) + "-" + POSES[len(self.c)]
        return f"{self.serial}-{self.mode}-{self.index + 1}" if self.mode else "free"

    def finish(self, t, status, notes=""):
        elapsed = t - self.start if self.start is not None else None
        append(
            self.folder / "attempts.csv",
            {
                "trial": self.tag(),
                "calibration": self.round,
                "target_x": self.target[0] if self.target else None,
                "target_y": self.target[1] if self.target else None,
                "result": status,
                "seconds": elapsed,
                "endpoint_error": math.dist(self.ctrl.xy, self.target)
                if self.target
                else None,
                "notes": notes,
            },
        )
        self.index += 1
        if (
            self.index
            == {
                "practice": 9,
                "scored": 27,
                "steady": 3,
                "move": 5,
                "bounds": 8,
                "loss": 10,
                "performance": 1,
            }[self.mode]
        ):
            self.message = (
                self.mode
                + " complete. "
                + (
                    "Press T for scored trials"
                    if self.mode == "practice"
                    else "See results folder"
                )
            )
            self.mode = ""
            self.target = None
            self.start = None
            self.dwell = None
        else:
            self.next(t)

    def run(self, t, dt, key):
        m = self.mode
        active = self.ctrl.active
        xy = self.ctrl.xy
        error = math.dist(xy, self.target) if self.target else 0
        if self.start is None:
            if not active or t < self.wait:
                return
            if m in ("steady", "move") and error > 10:
                self.message = "Move into the yellow circle"
                return
            if m == "loss" and math.dist(xy, ZERO) < 30:
                self.message = "Move away from center"
                return
            self.start = t
            if m == "move":
                self.target = (-self.target[0], 0)
            if m == "loss":
                self.phase = "remove"
        elapsed = t - self.start
        if m == "performance":
            self.count += 1
            self.hits += int(self.p is not None)
            self.gaps += int(dt > 0.15)
            self.maxgap = max(self.maxgap, dt)
            self.pauses += int(not active and self.was_active)
            self.message = f"Move continuously | {60 - elapsed:.1f} s left"
            if elapsed >= 60:
                fps = self.count / elapsed
                append(
                    self.folder / "performance.csv",
                    {
                        "trial": self.tag(),
                        "seconds": elapsed,
                        "frames": self.count,
                        "fps": fps,
                        "usable_pct": 100 * self.hits / self.count,
                        "intervals_over_150ms": self.gaps,
                        "max_ms": self.maxgap * 1000,
                        "pauses": self.pauses,
                        "reduction_pct": 100 * (1 - fps / 29.89),
                    },
                )
                self.finish(t, "complete")
        elif m == "loss":
            if self.phase == "remove":
                self.message = "Remove hand completely"
                if not active:
                    if self.p is not None:
                        return self.finish(t, "fail", "pause without loss")
                    self.fixed = xy
                    self.phase = "return"
            elif self.phase == "return":
                self.message = "Return away from frozen dot"
                if active:
                    return self.finish(t, "fail", "early resume")
                if self.p and math.dist(self.p, xy) > 10:
                    self.phase = "wait"
                    self.since = t
            elif self.phase == "wait":
                self.message = f"Wait {max(0, 2 - t + self.since):.1f}s before aligning"
                if active or xy != self.fixed:
                    return self.finish(t, "fail", "moved too soon")
                if not self.p:
                    self.phase = "return"
                elif t - self.since >= 2:
                    self.phase = "align"
            else:
                self.message = "Align ring with dot and press SPACE"
                if active:
                    self.finish(
                        t,
                        "pass"
                        if key == " " and math.dist(xy, self.fixed) <= 10
                        else "fail",
                    )
        elif not active:
            self.finish(t, "miss", self.ctrl.reason)
        elif m in ("practice", "scored"):
            self.message = f"Hold inside ring 0.5s | {max(0, 5 - elapsed):.1f}s left"
            if elapsed > 5:
                return self.finish(t, "miss", "timeout")
            if error > 10:
                self.dwell = None
            elif self.dwell is None:
                self.dwell = t
            elif t - self.dwell >= 0.5:
                self.finish(t, "hit")
        elif m == "bounds":
            self.message = "Move beyond " + BOUND[self.index][0] + " | N skips"
            if key == "n":
                self.finish(t, "unverified")
            elif all(not a or a == b for a, b in zip(self.target, xy)):
                self.finish(t, "pass")
        else:
            move = m == "move"
            self.trace.append((elapsed, self.p))
            self.message = (
                "Move to opposite ring and hold"
                if move
                else f"Hold still | {10 - elapsed:.1f}s left"
            )
            if move:
                if math.dist(self.target, xy) > 10:
                    self.dwell = None
                elif self.dwell is None:
                    self.dwell = t
                if elapsed > 8:
                    return self.finish(t, "miss", "timeout")
                if self.dwell is None or t - self.dwell < 1:
                    return
            elif elapsed < 10:
                return
            replay(self.folder, self.tag(), self.trace, self.target, move)
            self.finish(t, "complete")

    def tick(self, pt, t, dt, age, key):
        if key == "r" and not self.mode:
            self.round += 1
            self.c = {}
            self.cal = True
            self.ctrl = Control()
            self.hold = []
            self.p = None
            self.message = "SPACE to capture"
        if self.cal:
            return self.calibrate(pt, t, key, max(dt, age) > 0.15)
        self.raw = map_position(pt, self.c)
        self.p = limit_position(self.raw) if self.raw is not None else None
        self.was_active = self.ctrl.active
        self.ctrl.update(self.p, dt, age, key == " ")
        shortcuts = {
            "p": "practice",
            "t": "scored",
            "j": "steady",
            "m": "move",
            "b": "bounds",
            "l": "loss",
            "v": "performance",
        }
        if not self.mode:
            if key == "f":
                self.ctrl.alpha = {1.0: 0.5, 0.5: 0.2, 0.2: 1.0}[self.ctrl.alpha]
            if key in shortcuts and self.ctrl.active:
                self.begin(shortcuts[key], t)
            elif key == " " and self.ctrl.active:
                self.message = "Move freely | P practice | T scored"
        if self.mode:
            self.run(t, dt, key)


def render(frame, lab, fps, t):
    c = lab.ctrl
    left = np.full((640, 640, 3), BG, np.uint8)
    left[58:538] = cv2.flip(frame, 1)
    text(
        left,
        f"SYNAPSE    /    04                              640 x 480     {fps:.1f} FPS",
        18,
        36,
        MINT,
        0.67,
    )
    title = (
        ("CALIBRATE   " + str(len(lab.c) + 1) + "/5    " + POSES[len(lab.c)].upper())
        if lab.cal
        else ("ACTIVE" if c.active else "PAUSED") + "    " + lab.tag()
    )
    text(left, title, 18, 567, GOLD, 0.67)
    text(left, lab.message, 18, 596)
    hint = (
        "Right palm facing camera, about 40 cm away"
        if lab.cal
        else (
            f"X {c.xy[0]:+6.1f}    Y {c.xy[1]:+6.1f}    alpha {c.alpha:.1f}"
            if c.active
            else c.reason + " | Align + SPACE"
        )
    )
    text(left, hint, 18, 625, MINT if c.active else GOLD, 0.52)
    progress = min(1, (t - lab.dwell) * 2) if lab.dwell is not None else 0
    view = np.hstack([left, workspace(c, lab.p, lab.target, progress)])
    view = cv2.copyMakeBorder(
        view, 0, 44, 0, 0, cv2.BORDER_CONSTANT, value=(55, 40, 23)
    )
    text(
        view,
        "SPACE capture / pause / resume    R recalibrate    F filter    P practice    T targets    J jitter    M moves    B bounds    L loss    V 60s    G gap    S save    Q quit",
        14,
        668,
        INK,
        0.43,
    )
    return view


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--calibration", type=Path)
    args = parser.parse_args()
    folder = ROOT / "cursor-runs" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    folder.mkdir(parents=True)
    print("Session", folder, flush=True)
    lab = Lab(folder, load_calibration(args.calibration) if args.calibration else None)
    cam = cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)
    try:
        if not cam.isOpened():
            raise RuntimeError(
                "Camera unavailable. Close other camera apps and check permissions."
            )
        cam.set(3, 640)
        cam.set(4, 480)
        with (
            hand.model(True) as model,
            (folder / "frames.csv").open("w", newline="") as f,
        ):
            writer = csv.writer(f)
            writer.writerow(
                [
                    "elapsed_s",
                    "trial",
                    "usable",
                    "controller_state",
                    "pause_reason",
                    "palm_center_x",
                    "palm_center_y",
                    "raw_virtual_x",
                    "raw_virtual_y",
                    "filtered_x",
                    "filtered_y",
                    "target_x",
                    "target_y",
                    "position_error",
                    "boundary_clipped",
                    "frame_interval_ms",
                    "processing_time_ms",
                    "alpha",
                    "key",
                ]
            )
            prev = start = perf_counter()
            key = ""
            last = -1
            count = 0
            while True:
                if key == "g" and not lab.mode:
                    sleep(0.2)
                ok, frame = cam.read()
                if not ok or frame.shape[:2] != (480, 640):
                    raise RuntimeError("Expected 640 x 480 camera")
                captured = perf_counter()
                last = max(last + 1, int(captured * 1000))
                m = hand.geometry(hand.detect(model, frame, last), 640, 480)
                now = perf_counter()
                t = now - start
                dt = now - prev
                prev = now
                age = now - captured
                pt = (
                    (m["cx"], m["cy"])
                    if m and 0 <= m["cx"] < 640 and 0 <= m["cy"] < 480
                    else None
                )
                tag = lab.tag()
                target = lab.target
                saved = lab.tick(pt, t, dt, age, key)
                c = lab.ctrl
                raw = getattr(lab, "raw", None) if not lab.cal else None
                count += 1
                blank = (None, None)
                writer.writerow(
                    [
                        t,
                        tag,
                        int(pt is not None),
                        "CAL" if lab.cal else "ACTIVE" if c.active else "PAUSED",
                        c.reason if not lab.cal else "",
                        *(pt or blank),
                        *(raw or blank),
                        *c.xy,
                        *(target or blank),
                        math.dist(c.xy, target) if target else None,
                        int(raw is not None and raw != lab.p),
                        dt * 1000,
                        age * 1000,
                        c.alpha,
                        key,
                    ]
                )
                if count % 30 == 0 or saved:
                    f.flush()
                hand.draw(frame, m)
                view = render(frame, lab, count / t, t)
                if saved or key == "s":
                    # Render geometry only for automatic evidence. S explicitly saves the camera view.
                    if saved:
                        blankframe = np.full_like(frame, BG)
                        hand.draw(blankframe, m)
                        shot = render(blankframe, lab, count / t, t)
                        cv2.rectangle(shot, (0, 538), (640, 639), BG, -1)
                        text(shot, "Calibration | " + saved, 20, 582, MINT, 0.8)
                    else:
                        shot = view
                    cv2.imwrite(str(folder / f"{count}-{saved or tag}.png"), shot)
                cv2.imshow(TITLE, view)
                code = cv2.waitKey(1) & 255
                key = chr(code).lower() if code < 128 else ""
                if (
                    key in ("q", chr(27))
                    or cv2.getWindowProperty(TITLE, cv2.WND_PROP_VISIBLE) < 1
                ):
                    if lab.mode and lab.start is not None:
                        lab.finish(t, "miss", "quit")
                    break
    finally:
        cam.release()
        cv2.destroyAllWindows()
        from cursor_report import report

        report(folder)
        print(folder)


if __name__ == "__main__":
    main()
