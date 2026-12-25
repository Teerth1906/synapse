"""Camera-free integration checks. Use simulated time and landmarks only."""

import csv
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import MagicMock, patch

import numpy as np

import hand_lab as lab


class TrackerTest(unittest.TestCase):
    def test_modes(self):
        run_modes()


def run_modes():
    pts = [NS(x=i / 30, y=i / 40) for i in range(21)]
    result = NS(hand_landmarks=[pts])
    assert lab.geometry(NS(hand_landmarks=[]), 640, 480) is None
    assert lab.geometry(NS(hand_landmarks=[[pts[0]] * 21]), 640, 480) is None
    assert abs(lab.geometry(result, 640, 480)["ratio"] - 12 / 9) < 1e-6
    for mode in lab.MODES:
        run_one_mode(mode, result)


def run_one_mode(mode, result):
    camera = MagicMock()
    camera.read.return_value = True, np.zeros((480, 640, 3), np.uint8)
    count = 0

    def key(*args):
        nonlocal count
        count += 1
        return ord("q") if (mode == "live" and count == 6) or count > 4000 else 32

    def detect(*args):
        if mode == "recovery" and count % 4 == 2:
            return NS(hand_landmarks=[])
        return result

    clock = iter(i * 0.2 for i in range(50000))
    with (
        tempfile.TemporaryDirectory() as folder,
        patch.object(lab.cv2, "VideoCapture", return_value=camera),
        patch.object(lab, "model", return_value=MagicMock()),
        patch.object(lab, "detect", detect),
        patch.object(lab, "perf_counter", lambda: next(clock)),
        patch.object(lab.cv2, "waitKey", key),
        patch.object(lab.cv2, "imshow"),
        patch.object(lab.cv2, "getWindowProperty", return_value=1),
        patch.object(lab.cv2, "destroyAllWindows"),
    ):
        folder = Path(folder)
        lab.live(NS(mode=mode, size=480, index=0), folder)
        camera.release.assert_called_once()
        with (folder / "summary.csv").open() as f:
            r = list(csv.DictReader(f))
        assert len(r) == len(lab.plan(mode)), mode
        if mode == "poses":
            assert len((folder / "comparison.csv").read_text().splitlines()) == 10
        if mode == "steady":
            assert int(r[0]["valid_samples"]) == 10
        if mode == "endurance":
            assert float(r[0]["seconds"]) >= 300
