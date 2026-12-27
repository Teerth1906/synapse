"""Tracking and drawing functions from the Synapse hand lab."""

import os
from math import dist, isfinite
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".mpl"))
import itertools

import cv2
import mediapipe as mp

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
