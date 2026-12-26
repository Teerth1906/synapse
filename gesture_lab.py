"""Synapse 05 — local measurements only. No robot connection."""

import argparse
import csv
import itertools
import json
import math
from datetime import datetime
from pathlib import Path
from statistics import median
from time import perf_counter

import cv2
import numpy as np

import cursor_lab as xy
import hand_lab as hand

ROOT = Path(__file__).resolve().parent
TITLE = "Synapse 05 | Five channels"
MODES = {
    "c": "Calibration",
    "d": "Depth",
    "a": "Tilt",
    "g": "Pinch",
    "i": "Controls",
    "v": "Endurance",
}
ACTIONS = {
    "reach_only": "Move from 30 to 50 cm. Keep hand open",
    "sideways_turn": "At 40 cm turn palm sideways",
    "fingertips_toward_camera": "At 40 cm tip fingers toward lens",
    "fist": "At 40 cm make a fist, not a pinch",
    "hand_removed": "Remove hand completely and keep it out",
}


def plan(mode):
    if mode == "c":
        return [{"pose": k} for k in ["OPEN"] * 3 + ["PINCH"] * 3]
    if mode == "v":
        return [{}]
    with (ROOT / "gesture_templates" / (MODES[mode] + ".csv")).open() as f:
        return list(csv.DictReader(f))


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


def spread(rows, key):
    v = [r[key] for r in rows if r.get(key) != None]
    return max(v) - min(v) if v else None


def evaluate(mode, ref, seq, cal):
    last = [r for r in seq if r["sec"] > seq[-1]["sec"] - 1]
    good = [r for r in seq if r.get("geometry")]
    valid = len(good) == len(seq) and len(last) >= 5
    r = dict(
        ref,
        source="live",
        start_s=seq[0]["elapsed"],
        end_s=seq[-1]["elapsed"],
        valid=int(valid),
        total=len(seq),
        accepted=len(good),
        notes="" if valid else "Incomplete or rejected geometry",
    )
    if mode == "c":
        if not valid or abs(med(last, "angle")) > 25:
            return None
        r.update(
            {
                k: med(last, k)
                for k in ("width", "height", "ratio", "angle", "pinch", "ph", "pw")
            }
        )
    if mode == "d":
        r["correct"] = 0
        if valid:
            z = 40 * cal["height"] / med(last, "height")
            target = int(ref["target_cm"])
            r.update(
                median_height_px=med(last, "height"),
                estimated_cm=z,
                zone_cm=zone(z),
                abs_error_cm=abs(z - target),
                correct=int(zone(z) == target),
            )
    if mode == "a" and valid:
        a = med(last, "degrees")
        r.update(
            estimate_deg=a,
            abs_error_deg=abs(wrap(a - int(ref["reference_deg"]))),
            apparent_distance_cm=med(last, "depth"),
        )
    if mode in ("g", "i"):
        transitions = [
            (a.get("state"), b.get("state")) for a, b in itertools.pairwise(seq)
        ]
        closed = transitions.count(("released", "closed"))
        opened = transitions.count(("closed", "released"))
        grips = [x["grip"] for x in good]
        r.update(
            close_count=closed,
            reopen_count=opened,
            grip_min=min(grips) if grips else None,
            grip_max=max(grips) if grips else None,
            tracking_interrupted=int(any(not x["tracking"] for x in seq)),
        )
        if mode == "g":
            ok = (
                valid
                and closed == opened == 1
                and seq[0].get("state") == seq[-1].get("state") == "released"
            )
            r.update(missed_or_duplicate=int(not ok))
            r["pass"] = int(ok)
        else:
            removed = ref["action"] == "hand_removed"
            tail = [x for x in last if not x["tracking"]]
            invalid = bool(
                removed
                and len(tail) == len(last)
                and len(last) >= 5
                and seq[0].get("state") == "released"
                and all(
                    x.get("grip") is None
                    and x.get("depth") is None
                    and x.get("state") is None
                    for x in tail
                )
            )
            peak = max((abs(x["depth"] - 40) for x in good), default=None)
            raw = max(
                (
                    abs(x["apparent_cm"] - 40)
                    for x in seq
                    if x.get("apparent_cm") is not None
                ),
                default=None,
            )
            r.update(
                baseline_cm=30 if ref["action"] == "reach_only" else 40,
                apparent_cm=med(last, "apparent_cm")
                if all(x.get("apparent_cm") for x in last)
                else None,
                max_closure=100 - min(grips) if grips else None,
                false_close=int(any(x.get("state") == "closed" for x in seq)),
                invalid_cleared=int(invalid) if removed else None,
                grip_range=spread(seq, "grip"),
                width_grip_range=spread(seq, "grip_w"),
                ph_range=spread(seq, "ph"),
                pw_range=spread(seq, "pw"),
                max_error_from_40=peak,
                raw_error_from_40=raw,
            )
            if removed:
                r.update(
                    valid=int(invalid),
                    notes="Cleared" if invalid else "Removal not confirmed",
                )
    return r


class Lab:
    def __init__(self, folder, retry=None):
        self.folder = folder
        self.cal = None
        self.mode = ""
        self.batch = 0
        self.seq = []
        self.start = None
        self.status = "Press C for calibration"
        self.prev = None
        self.ctrl = xy.Control()
        self.pos = None
        self.since = None
        path = ROOT / "04b-reference.csv"
        self.xycal = xy.load_calibration(path) if path.exists() else None
        if retry is None:
            self.begin("c")
        else:
            self.cal = json.loads(retry.read_text())
            (folder / "reference.json").write_text(json.dumps(self.cal, indent=2))
            (folder / "retry-source.txt").write_text(
                retry.parent.name + " / interference retry"
            )
            self.begin("i")

    def begin(self, key):
        self.batch += 1
        self.mode = key
        self.plan = plan(key)
        self.rows = []
        self.directory = self.folder / f"{self.batch:02}-{MODES[key]}"
        self.directory.mkdir()
        self.status = "Position your hand, then tap SPACE"
        if key == "c":
            self.cal = None
        else:
            (self.directory / "reference.json").write_text(
                json.dumps(self.cal, indent=2)
            )

    def prompt(self, sec):
        if not self.mode:
            return "D depth   A tilt   G pinch   I interference   V 5 min"
        r = self.plan[len(self.rows)]
        if self.mode == "c":
            return "40 cm | " + r["pose"] + " | Other fingers upright"
        if self.mode == "d":
            return r["target_cm"] + " cm | Upright open palm"
        if self.mode == "a":
            return "40 cm | " + r["reference_deg"] + " deg | + right, - left"
        if self.mode == "g":
            return (
                r["distance_cm"]
                + " cm | "
                + ("OPEN" if sec < 1 else "PINCH" if sec < 2.5 else "REOPEN")
            )
        if self.mode == "i":
            return (
                "Start open at "
                + ("30" if r["action"] == "reach_only" else "40")
                + " cm"
                if sec < 1
                else ACTIONS[r["action"]]
            )
        return "Combined display | Keep hand visible"

    def step(self, m, t, dt, key, extra):
        f = features(m, self.cal)
        if dt > 0.15 or extra["processing_ms"] > 150:
            f["geometry"] = 0
            for k in ["depth", "grip", "grip_w", "degrees"]:
                f.pop(k, None)
        valid = bool(f.get("geometry"))
        self.prev = state(f.get("grip"), self.prev)
        self.pos = (
            xy.limit_position(xy.map_position((f["cx"], f["cy"]), self.xycal))
            if valid and self.xycal
            else None
        )
        if not valid:
            self.since = None
        elif self.since is None:
            self.since = t
        enable = (
            self.xycal is not None
            and key == "x"
            and (self.ctrl.active or (self.since is not None and t - self.since >= 2))
        )
        self.ctrl.update(self.pos, dt, extra["processing_ms"] / 1000, enable)
        if key == "x" and not enable:
            self.status = (
                "Hold valid palm 2s, align ring, then tap X"
                if self.xycal
                else "XY needs 04b-reference.csv"
            )
        if (
            key in MODES
            and self.start is None
            and (key == "c" or self.cal)
            and (not self.mode or key == "c")
        ):
            self.begin(key)
        if key == " " and self.start is not None and self.mode == "v":
            self.start = None
            self.seq = []
            self.status = "Stopped. SPACE starts a new 5 min run"
            self.begin("v")
            key = ""
        if key == " " and self.mode and self.start is None:
            if not valid:
                self.status = "Show hand with middle, ring and little fingers up"
            elif self.mode in ("i", "g") and self.prev != "released":
                self.status = "Open thumb and index first"
            else:
                self.start = t
                self.seq = []
                self.status = "Recording"
        sec = t - self.start if self.start is not None else 0
        row = dict(
            elapsed=t,
            sec=sec,
            mode=self.mode,
            batch=self.batch,
            trial=len(self.rows) + 1 if self.mode else "",
            recording=int(self.start is not None),
            tracking=int(m is not None),
            state=self.prev,
            active=int(self.ctrl.active),
            X=self.ctrl.xy[0],
            Y=self.ctrl.xy[1],
            interval_ms=dt * 1000,
            **extra,
            **f,
        )
        if self.mode:
            row.update(
                {
                    k: v
                    for k, v in self.plan[len(self.rows)].items()
                    if k
                    in ("target_cm", "reference_deg", "action", "distance_cm", "pose")
                }
            )
        if self.start is not None:
            self.seq.append(row)
            duration = {"c": 2, "d": 2, "a": 2, "i": 5, "g": 4, "v": 300}[self.mode]
            self.status = f"Recording   {max(0, duration - sec):.1f} s"
            if sec >= duration:
                mode = self.mode
                ref = self.plan[len(self.rows)]
                result = evaluate(mode, ref, self.seq, self.cal)
                self.start = None
                self.seq = []
                if result is None:
                    self.status = "Invalid hold. Face camera and retry with SPACE"
                    return row
                self.rows.append(result)
                hand.export(self.directory / "results.csv", self.rows)
                self.status = "Saved. Reset hand, then SPACE for next trial"
                if len(self.rows) == len(self.plan):
                    self.mode = ""
                    if mode == "c":
                        try:
                            self.cal = reference(self.rows)
                        except ValueError:
                            self.status = "Pinch separation too small. C to recalibrate"
                            return row
                        (self.folder / "reference.json").write_text(
                            json.dumps(self.cal, indent=2)
                        )
                    self.status = MODES[mode] + " complete. Choose next test."
                    print(self.status, self.directory, flush=True)
        return row


WORLD = [f"world_{i}_{k}" for i in range(21) for k in "xyz"]
FIELDS = (
    [
        "elapsed",
        "sec",
        "mode",
        "batch",
        "trial",
        "recording",
        "tracking",
        "geometry",
        "state",
        "active",
        "X",
        "Y",
        "interval_ms",
        "processing_ms",
        "fps",
        "frame_width",
        "frame_height",
        "target_cm",
        "reference_deg",
        "action",
        "distance_cm",
        "pose",
        "width",
        "height",
        "ratio",
        "angle",
        "pinch",
        "ph",
        "pw",
        "cx",
        "cy",
        "extended",
        "apparent_cm",
        "projected_deg",
        "depth",
        "degrees",
        "grip",
        "grip_w",
        "nx",
        "ny",
        "nz",
    ]
    + hand.LANDMARKS
    + WORLD
)


def world(result):
    if not result.hand_world_landmarks:
        return {}
    pts = np.array([(p.x, p.y, p.z) for p in result.hand_world_landmarks[0]])
    if pts.shape != (21, 3) or not np.isfinite(pts).all():
        return {}
    d = dict(zip(WORLD, pts.flat))
    n = normal(pts)
    if n is not None:
        d.update(zip(["nx", "ny", "nz"], n))
    return d


def dashboard(frame, lab, r):
    def val(k):
        return "--" if r.get(k) is None else f"{r[k]:.1f}"

    left = np.full((640, 640, 3), xy.BG, np.uint8)
    left[50:530] = cv2.flip(frame, 1)
    title = (
        f"{MODES[lab.mode]}    {len(lab.rows) + 1}/{len(lab.plan)}"
        if lab.mode
        else "Choose test"
    )
    xy.text(left, "SYNAPSE 05    /    " + title, 15, 33, xy.MINT, 0.7)
    xy.text(left, lab.prompt(r["sec"]), 12, 561, xy.GOLD, 0.6)
    xy.text(left, lab.status, 12, 594, xy.INK, 0.53)
    xy.text(
        left,
        f"Center {val('cx')}, {val('cy')} px   W {val('width')}   H {val('height')}   Gap {val('pinch')}",
        12,
        623,
        xy.MINT,
        0.5,
    )
    right = xy.workspace(lab.ctrl, lab.pos, None)
    out = np.vstack(
        (np.hstack((left, right)), np.full((128, 1280, 3), xy.BG, np.uint8))
    )
    xy.text(
        out,
        f"XY {'ACTIVE' if lab.ctrl.active else 'PAUSED'}  {val('X')}, {val('Y')}     Depth {val('depth')} cm    Tilt {val('degrees')} deg    Grip {val('grip')}%   {r['state'] or '--'}",
        18,
        667,
        xy.INK,
        0.65,
    )
    valid = "VALID" if r.get("geometry") else "INVALID"
    xy.text(
        out,
        f"{valid}   {val('fps')} FPS   |   SPACE record   X toggle XY   S save screen   Q quit",
        18,
        708,
        xy.MINT if valid == "VALID" else xy.GOLD,
    )
    for x, k, lo, hi in [
        (420, "depth", 30, 50),
        (650, "degrees", -45, 45),
        (890, "grip", 0, 100),
    ]:
        cv2.line(out, (x, 740), (x + 175, 740), (105, 88, 65), 4)
        if r.get(k) != None:
            cv2.circle(
                out,
                (int(x + 175 * np.clip((r[k] - lo) / (hi - lo), 0, 1)), 740),
                7,
                xy.MINT,
                -1,
            )
    return out


def main():
    folder = ROOT / "gesture-runs" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    folder.mkdir(parents=True)
    parser = argparse.ArgumentParser()
    parser.add_argument("--retry-controls", type=Path)
    lab = Lab(folder, parser.parse_args().retry_controls)
    cam = cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)
    try:
        cam.set(3, 640)
        cam.set(4, 480)
        with (
            hand.model(True) as net,
            (folder / "frames.csv").open("w", newline="") as file,
        ):
            log = csv.DictWriter(file, fieldnames=FIELDS)
            log.writeheader()
            prev = start = perf_counter()
            key = ""
            last = -1
            count = 0
            while True:
                ok, frame = cam.read()
                if not ok or frame.shape[:2] != (480, 640):
                    raise RuntimeError("Need camera 0 at 640 x 480")
                cap = perf_counter()
                last = max(last + 1, int((cap - start) * 1000))
                res = hand.detect(net, frame, last)
                m = hand.geometry(res, 640, 480)
                data = world(res)
                if m:
                    data.update({k: m[k] for k in hand.LANDMARKS})
                now = perf_counter()
                count += 1
                data.update(
                    processing_ms=1000 * (now - cap),
                    frame_width=640,
                    frame_height=480,
                    fps=count / (now - start),
                )
                r = lab.step(m, now - start, now - prev, key, data)
                prev = now
                log.writerow(r)
                if count % 25 == 0 or lab.start is None and r["recording"]:
                    file.flush()
                hand.draw(frame, m)
                view = dashboard(frame, lab, r)
                if key == "s":
                    cv2.imwrite(str(folder / f"photo-{count}.png"), view)
                cv2.imshow(TITLE, view)
                key = chr(cv2.waitKey(1) & 255).lower()
                if (
                    key in ("q", chr(27))
                    or cv2.getWindowProperty(TITLE, cv2.WND_PROP_VISIBLE) < 1
                ):
                    break
    finally:
        cam.release()
        cv2.destroyAllWindows()
        print("Saved", folder)
        from gesture_report import plots, report

        report(folder)
        plots(folder)


if __name__ == "__main__":
    main()
