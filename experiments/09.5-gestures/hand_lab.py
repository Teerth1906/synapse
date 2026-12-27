"""Synapse hand lab. Run without flags for a camera-free check."""

import argparse
import csv
import os
from datetime import datetime
from math import dist, isfinite
from pathlib import Path
from statistics import mean, stdev
from time import perf_counter

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".mpl"))
import itertools

import cv2
import mediapipe as mp
import numpy as np

MODEL = Path(__file__).with_name("hand_landmarker.task")
CHAINS = [
    (0, 1, 2, 3, 4),
    (5, 6, 7, 8),
    (9, 10, 11, 12),
    (13, 14, 15, 16),
    (17, 18, 19, 20),
    (0, 5, 9, 13, 17, 0),
]


def detect(model, frame, timestamp_ms):
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    return model.detect_for_video(image, timestamp_ms)


TITLE = "Synapse 03 | Hand geometry"
KEYS = ["width", "height", "ratio", "pinch", "normalized_pinch", "cx", "cy"]
LANDMARKS = [f"{axis}{i}" for i in range(21) for axis in "xy"]
SIZES = {480: (640, 480), 720: (1280, 720)}
POSES = [
    (g + str(i), prompt, 3)
    for g, prompt in [
        ("A", "40 cm | palm facing camera"),
        ("B", "60 cm | palm facing camera"),
        ("C", "40 cm | turn 45 degrees, pinky closer"),
    ]
    for i in range(1, 4)
]
CHECKS = [
    "Open palm",
    "Spread fingers",
    "Make a fist",
    "Pinch thumb to index",
    "Move closer",
    "Move farther",
    "Turn palm",
    "Move rapidly",
    "Remove hand",
    "Bring hand back",
]
ENV = [
    "Normal lighting",
    "Dim lighting",
    "Bright background",
    "Cluttered background",
    "Palm forward",
    "Back of hand",
    "Partial fist",
    "Closed fist",
    "Rapid movement",
    "Partly cover fingers",
    "Palm sideways",
    "Hand near frame edge",
]
MODES = [
    "live",
    "poses",
    "checks",
    "motion",
    "steady",
    "environment",
    "recovery",
    "endurance",
]


def model(video):
    if not MODEL.is_file():
        raise SystemExit("Download hand_landmarker.task first (see README.md).")
    v = mp.tasks.vision
    opt = v.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL)),
        running_mode=v.RunningMode.VIDEO if video else v.RunningMode.IMAGE,
        num_hands=1,
    )
    return v.HandLandmarker.create_from_options(opt)


def geometry(result, w, h):
    if not result.hand_landmarks:
        return None
    pts = [(p.x * w, p.y * h) for p in result.hand_landmarks[0]]
    if len(pts) != 21 or not all(isfinite(x) and isfinite(y) for x, y in pts):
        return None
    width, height, pinch = [dist(pts[i], pts[j]) for i, j in [(5, 17), (0, 9), (4, 8)]]
    if min(width, height) < 1:
        return None
    center = [mean(pts[i][axis] for i in (0, 5, 9, 13, 17)) for axis in (0, 1)]
    return dict(
        zip(
            KEYS + LANDMARKS,
            [
                width,
                height,
                width / height,
                pinch,
                pinch / width,
                *center,
                *(n for p in pts for n in p),
            ],
        )
    )


def draw(frame, m):
    if not m:
        return ["No usable hand | measurements cleared", ""]
    pts = [(round(m[f"x{i}"]), round(m[f"y{i}"])) for i in range(21)]
    for chain in CHAINS:
        for i, j in itertools.pairwise(chain):
            cv2.line(frame, pts[i], pts[j], (92, 217, 96), 2, cv2.LINE_AA)
    for i, j, color in [
        (5, 17, (0, 225, 255)),
        (0, 9, (255, 135, 36)),
        (4, 8, (201, 64, 255)),
    ]:
        cv2.line(frame, pts[i], pts[j], color, 3, cv2.LINE_AA)
    for pt in pts:
        cv2.circle(frame, pt, 5, (245, 248, 105), -1, cv2.LINE_AA)
    cv2.drawMarker(
        frame,
        (round(m["cx"]), round(m["cy"])),
        (255, 255, 255),
        cv2.MARKER_CROSS,
        15,
        2,
    )
    return [
        f"W {m['width']:.1f}px   H {m['height']:.1f}px   W/H {m['ratio']:.3f}",
        f"Pinch {m['pinch']:.1f}px   Pinch/W {m['normalized_pinch']:.3f}",
    ]


def panel(frame, lines):
    out = cv2.copyMakeBorder(
        frame, 0, 25 * len(lines) + 8, 0, 0, cv2.BORDER_CONSTANT, value=(38, 28, 18)
    )
    for i, line in enumerate(lines):
        scale = min(
            0.56, (frame.shape[1] - 20) / max(1, cv2.getTextSize(line, 0, 1, 1)[0][0])
        )
        cv2.putText(
            out,
            line,
            (10, frame.shape[0] + 22 + 25 * i),
            0,
            scale,
            (85, 228, 255) if i == 3 else (236, 245, 251),
            1,
            cv2.LINE_AA,
        )
    return out


def evidence(path, shape, m, label):
    # Draw only the inferred geometry. Never write webcam pixels or backgrounds.
    canvas = np.full(shape, 24, np.uint8)
    lines = draw(canvas, m)
    if not cv2.imwrite(str(path), panel(canvas, [*lines, label])):
        raise OSError(path)


def export(path, rows):
    if not rows:
        return
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(dict.fromkeys(k for r in rows for k in r))
        )
        writer.writeheader()
        writer.writerows(rows)


def stats(values):
    avg = mean(values)
    sd = stdev(values) if len(values) > 1 else None
    return avg, sd, 100 * sd / avg if sd is not None and avg else None


def compare(folder, rows):
    with (ROOT / "experiments" / "01-depth" / "manual.csv").open() as f:
        manual = list(csv.DictReader(f))
    report = []
    for g in "ABC":
        for key, col in zip(KEYS, ["Width px", "Height px", "W/H"]):
            ref = [float(r[col]) for r in manual if r["Trial"].startswith(g)]
            vals = [
                r[key]
                for r in rows
                if r.get("trial", "").startswith(g) and r.get(key) is not None
            ]
            if len(vals) == 3:
                avg, sd, cv = stats(vals)
                report.append(
                    {
                        "pose": g,
                        "metric": key,
                        "manual": mean(ref),
                        "automatic": avg,
                        "difference_pct": 100 * abs(avg - mean(ref)) / mean(ref),
                        "auto_sd": sd,
                        "auto_cv": cv,
                        "manual_cv": stats(ref)[2],
                    }
                )
    export(folder / "comparison.csv", report)


def offline(paths, folder):
    with model(False) as net:

        def infer(frame):
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            return geometry(
                net.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)),
                frame.shape[1],
                frame.shape[0],
            )

        if infer(np.zeros((480, 640, 3), np.uint8)) is not None:
            raise RuntimeError("False positive on blank frame")
        print("Offline model check: No hand (expected No hand)")
        rows = []
        for i, path in enumerate(paths):
            frame = cv2.imread(str(path))
            if frame is None:
                raise ValueError(path)
            m = infer(frame)
            name = Path(path).stem
            row = dict(
                trial=name,
                w=frame.shape[1],
                h=frame.shape[0],
                usable=bool(m),
                **(m or {}),
            )
            rows.append(row)
            print(name, {k: round(m[k], 4) for k in KEYS} if m else "No usable hand")
            evidence(
                folder / f"{i + 1}-geometry.png",
                frame.shape,
                m,
                f"Stored image {i + 1} | {row['w']} x {row['h']}",
            )
        export(folder / "images.csv", rows)
        if sorted(r["trial"] for r in rows) == sorted(p[0] for p in POSES) and all(
            (r["w"], r["h"]) == (640, 480) for r in rows
        ):
            compare(folder, rows)


def plan(mode):
    if mode == "poses":
        return POSES
    if mode in ("checks", "environment"):
        return [
            (f"T{i:02}", s, 4)
            for i, s in enumerate(CHECKS if mode == "checks" else ENV, 1)
        ]
    if mode == "recovery":
        return [(f"R{i}", "Start with hand visible", None) for i in range(1, 11)]
    return [
        (
            mode,
            {
                "live": "Explore with your right hand",
                "motion": "Slow movement | keep palm visible",
                "steady": "Support elbow | upright palm at 40 cm",
                "endurance": "Keep tracker running",
            }[mode],
            {"motion": 60, "steady": 10, "endurance": 300}.get(mode),
        )
    ]


def summarize(mode, name, records, elapsed, size):
    good = [r for r in records if r["usable"]]
    fps = len(records) / elapsed
    result = {
        "trial": name,
        "actual": f"{size[0]}x{size[1]}",
        "frames": len(records),
        "usable": len(good),
        "seconds": elapsed,
        "fps": fps,
        "usable_pct": 100 * len(good) / len(records),
    }
    if mode == "motion":
        baseline = {(640, 480): 30.19, (1280, 720): 30.27}.get(size)
        if baseline:
            result["fps_reduction_pct"] = 100 * (baseline - fps) / baseline
    if mode == "steady":
        samples = [
            next((r for r in records if r["sec"] >= t), {}) for t in range(1, 11)
        ]
        result["valid_samples"] = sum(bool(r.get("usable")) for r in samples)
        for k in KEYS[:3]:
            vals = [r[k] for r in samples if r.get("usable")]
            if vals:
                for stat, value in zip(("mean", "sd", "cv"), stats(vals)):
                    result[k + "_" + stat] = value
        if good:
            jitter = []
            for i in range(21):
                x, y = f"x{i}", f"y{i}"
                center = (mean(r[x] for r in good), mean(r[y] for r in good))
                jitter.extend(dist((r[x], r[y]), center) ** 2 for r in good)
            result["rms_jitter_pct_width"] = (
                100 * mean(jitter) ** 0.5 / mean(r["width"] for r in good)
            )
    return result


def live(args, folder):
    mode = args.mode
    requested = SIZES[args.size]
    cam = cv2.VideoCapture(args.index, cv2.CAP_AVFOUNDATION)
    summaries = []
    trials = []
    try:
        if not cam.isOpened():
            raise RuntimeError("Camera unavailable. Check camera permission and index.")
        cam.set(cv2.CAP_PROP_FRAME_WIDTH, requested[0])
        cam.set(cv2.CAP_PROP_FRAME_HEIGHT, requested[1])
        with model(True) as net, (folder / "frames.csv").open("w", newline="") as f:
            log = csv.DictWriter(
                f,
                fieldnames=[
                    "trial",
                    "sec",
                    "timestamp_ms",
                    "w",
                    "h",
                    "usable",
                    "phase",
                    "attempt",
                    *KEYS,
                    *LANDMARKS,
                ],
            )
            log.writeheader()
            last = -1
            size = None
            for name, prompt, duration in plan(mode):
                start = None
                ready = perf_counter()
                records = []
                phase = "visible"
                return_time = None
                loss = False
                attempt = 1
                while True:
                    ok, frame = cam.read()
                    if not ok or frame is None:
                        raise RuntimeError("Camera read failed")
                    h, w = frame.shape[:2]
                    if size is None:
                        size = (w, h)
                        print("Requested", requested, "delivered", size, flush=True)
                        if mode != "live" and size != requested:
                            raise RuntimeError(
                                "Delivered size differs from test requirement"
                            )
                    if size != (w, h):
                        raise RuntimeError("Frame size changed during trial")
                    last = max(last + 1, int(perf_counter() * 1000))
                    m = geometry(detect(net, frame, last), w, h)
                    now = perf_counter()
                    if mode == "live" and start is None:
                        start = ready
                    active = start is not None
                    elapsed = now - start if active else 0
                    lines = draw(frame, m)
                    done = False
                    action = "SPACE start  |  Q quit"
                    if active:
                        row = dict(
                            trial=name,
                            sec=elapsed,
                            timestamp_ms=last,
                            w=w,
                            h=h,
                            usable=int(bool(m)),
                            phase=phase,
                            attempt=attempt,
                            **(m or {}),
                        )
                        records.append(row)
                        log.writerow(row)
                        if len(records) % 30 == 0:
                            f.flush()
                        action = f"{elapsed:.1f}s  |  S save skeleton  |  Q quit"
                        if duration:
                            action = f"{max(0, duration - elapsed):.1f}s left  |  S save skeleton  |  Q quit"
                            done = elapsed >= duration
                        if mode == "poses" and not m:
                            attempt += 1
                            records.clear()
                            start = None
                            ready = now
                            done = False
                            action = "Hand lost. Reposition and press SPACE to retry."
                        if mode == "recovery":
                            if phase == "visible" and m:
                                phase = "remove"
                            if phase == "remove" and not m:
                                loss = True
                            if phase == "remove" and m:
                                loss = False
                            action = (
                                "Remove hand. SPACE once fully out."
                                if phase == "remove"
                                else "Show hand to begin"
                                if phase == "visible"
                                else "Bring hand back now"
                            )
                            if phase == "return" and return_time is not None:
                                done = bool(m) or now - return_time >= 4
                        if mode == "steady" and done:
                            export(
                                folder / "seconds.csv",
                                [
                                    next(r for r in records if r["sec"] >= t)
                                    for t in range(1, 11)
                                ],
                            )
                    elif now - ready > 180:
                        print("Idle timeout. Camera released.")
                        return
                    fps = len(records) / max(elapsed, 0.001) if active else 0
                    if not active and mode == "poses":
                        action = "Reset hand, then SPACE to hold 3s | Q quit"
                    view = panel(
                        frame,
                        [
                            *lines,
                            f"{w} x {h}   {fps:.1f} FPS   {len(summaries)} complete",
                            name + "   " + prompt,
                            action,
                        ],
                    )
                    cv2.imshow(TITLE, view)
                    key = cv2.waitKey(1) & 255
                    quit_now = (
                        key in (27, ord("q"), ord("Q"))
                        or cv2.getWindowProperty(TITLE, cv2.WND_PROP_VISIBLE) < 1
                    )
                    if key == ord("s"):
                        evidence(
                            folder / f"{name}-{last}.png",
                            frame.shape,
                            m,
                            name + " | " + prompt,
                        )
                    if quit_now:
                        if mode == "live" and records:
                            done = True
                        else:
                            return
                    if key == 32 and not active and (mode != "poses" or m):
                        start = perf_counter()
                    elif (
                        key == 32
                        and active
                        and mode == "recovery"
                        and row["phase"] == "remove"
                    ):
                        loss = not bool(m)
                        phase = "return"
                        return_time = perf_counter()
                    if done:
                        result = summarize(mode, name, records, elapsed, size)
                        if mode == "recovery":
                            result.update(
                                loss_detected=loss,
                                reacquired=bool(m) and loss,
                                cue_to_detection_s=now - return_time
                                if m and loss
                                else None,
                            )
                        if mode == "poses":
                            trials.append(
                                dict(
                                    trial=name,
                                    target_cm=60 if name[0] == "B" else 40,
                                    target_deg=45 if name[0] == "C" else 0,
                                    **m,
                                )
                            )
                            export(folder / "poses.csv", trials)
                            compare(folder, trials)
                        if mode in ("poses", "checks", "environment"):
                            evidence(
                                folder / f"{name}.png",
                                frame.shape,
                                m,
                                name + " | " + prompt,
                            )
                        summaries.append(result)
                        export(folder / "summary.csv", summaries)
                        f.flush()
                        print(
                            name,
                            len(records),
                            "frames,",
                            result["usable"],
                            "usable,",
                            round(result["fps"], 2),
                            "FPS,",
                            round(result["usable_pct"], 2),
                            "% usable",
                            flush=True,
                        )
                        break
    finally:
        cam.release()
        cv2.destroyAllWindows()
        print("Results:", folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--live", action="store_true")
    group.add_argument("--images", nargs="+")
    parser.add_argument("--mode", choices=MODES, default="live")
    parser.add_argument("--size", choices=[480, 720], type=int, default=480)
    parser.add_argument("--index", type=int, default=0)
    args = parser.parse_args()
    if args.mode == "poses" and args.size != 480:
        parser.error("Use 480 for the nine poses")
    folder = (
        ROOT
        / "hand-runs"
        / (
            datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            + "-"
            + (args.mode if args.live else "images")
        )
    )
    if args.live or args.images:
        folder.mkdir(parents=True)
        print(folder, flush=True)
    if args.live:
        live(args, folder)
    else:
        offline(args.images or [], folder)
