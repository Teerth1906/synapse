"""Offline dependency check. Never opens the webcam or drives a controller."""

import sys
from pathlib import Path

import bench as b
import cv2
import ik08
import mapping04 as xy
import mediapipe as mp
import mujoco as mj
import numpy as np

import hand_lab as hand

print(
    sys.version.split()[0],
    "OpenCV",
    cv2.__version__,
    "MediaPipe",
    mp.__version__,
    "MuJoCo",
    mj.__version__,
)
with hand.model(True) as net:
    assert (
        hand.geometry(
            hand.detect(net, np.zeros((480, 640, 3), dtype=np.uint8), 1), 640, 480
        )
        is None
    )
print("Blank image passed")
cal = Path("04b-reference.csv")
if cal.exists():
    c = xy.load_calibration(cal)
    print("Saved neutral maps to", xy.map_position(c["neutral"], c))
else:
    print("No saved calibration. Capture five poses before use.")
p, pairs = b.inspect_pose(b.neutral)
assert not pairs and np.linalg.norm(p - b.position(b.neutral)) < 1e-6
print("Neutral reference (mm)", p.round(3))
assert ik08.jacobian(b.neutral).shape == (3, 5)
with mj.Renderer(b.model, height=240, width=320) as renderer:
    renderer.update_scene(b.data)
    frame = renderer.render()
    assert frame.shape == (240, 320, 3) and frame.std() > 1
print("Offscreen rendering passed. Camera and live control untested.")
