import math
import tempfile
import unittest
from pathlib import Path

import numpy as np

import hand_lab as hand
from gesture_lab import FIELDS, Lab, dashboard, features, normal, pct, plan, state, zone
from gesture_report import report


def hand_at(z=40, a=0, closed=False, fist=False):
    h = 120 * 40 / z
    t = math.radians(a)
    pts = [(320.0, 300.0)] * 21
    for i, u, v in [
        (5, -0.35, 1),
        (17, 0.35, 1),
        (9, 0, 1),
        (4, 0, 1),
        (8, 0.1 if closed else 1, 1),
        (12, 0, 1.8),
        (16, 0, 1.7),
        (20, 0, 1.6),
    ]:
        if fist and i in (12, 16, 20):
            v = 0.6
        pts[i] = (
            320 + h * (u * math.cos(t) - v * math.sin(t)),
            300 - h * (v * math.cos(t) + u * math.sin(t)),
        )
    return dict(
        zip(hand.LANDMARKS, [n for p in pts for n in p]),
        height=h,
        width=0.7 * h,
        pinch=(0.1 if closed else 1) * h,
        cx=320,
        cy=240,
    )


def run_sequence(folder):
    lab = Lab(folder)
    t = 0

    def tick(m, k=""):
        nonlocal t
        t += 0.05
        row = lab.step(m, t, 0.05, k, {"processing_ms": 10, "fps": 20})
        assert not set(row) - set(FIELDS)
        return row

    for mode in "cdagiv":
        if mode != "c":
            tick(hand_at(), mode)
        for i, ref in enumerate(plan(mode)):
            assert lab.mode == mode
            for j in range(6100):
                act = ref.get("action")
                z = int(ref.get("target_cm", ref.get("distance_cm", 40)))
                a = int(ref.get("reference_deg", 0))
                m = hand_at(
                    z,
                    a,
                    ref.get("pose") == "PINCH" or mode == "g" and 25 < j < 48,
                    act == "fist" and j > 30,
                )
                if act == "hand_removed" and j > 25:
                    m = None
                row = tick(m, " " if j == 0 else "")
                if lab.start is None:
                    break
            assert len(lab.rows) == i + 1
        assert not lab.mode
        if mode == "d":
            assert sum(x["correct"] for x in lab.rows) == 30
        if mode == "a":
            assert max(x["abs_error_deg"] for x in lab.rows) < 0.001
        if mode == "g":
            assert all(x["pass"] for x in lab.rows)
        if mode == "i":
            assert sum(x["invalid_cleared"] or 0 for x in lab.rows) == 3
    report(folder)
    assert dashboard(np.zeros((480, 640, 3), np.uint8), lab, row).shape == (
        768,
        1280,
        3,
    )
    assert not features(hand_at(fist=True), lab.cal).get("grip")
    assert state(26, "closed") == "closed" and state(26, "released") == "released"
    assert normal(np.zeros((21, 3))) is None
    assert zone(35) == 40 and zone(45) == 50
    assert pct(2, 0, 1) == 100 and pct(-1, 0, 1) == 0
    try:
        pct(0.5, 0.45, 0.50)
    except ValueError:
        pass
    else:
        raise AssertionError


class GestureTests(unittest.TestCase):
    def test_simulated_session(self):
        with tempfile.TemporaryDirectory() as d:
            run_sequence(Path(d))
