"""Camera-free controller verification."""

import csv
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np

from cursor_lab import (
    BOUND,
    POSES,
    ZERO,
    Lab,
    limit_position,
    load_calibration,
    map_position,
    render,
    validate_calibration,
)


def test(folder):
    c = dict(zip(POSES, [(320, 240), (480, 240), (160, 240), (320, 120), (320, 360)]))
    validate_calibration(c)
    for pt, expected in zip(
        [*c.values(), (240, 180), (560, 400)],
        [ZERO, (-100, 0), (100, 0), (0, 100), (0, -100), (50, 50), (-100, -100)],
    ):
        out = limit_position(map_position(pt, c))
        assert out == expected
        print(pt, "=>", out, "PASS")
    for k, (x, y) in BOUND:
        assert limit_position(map_position((320 - 2 * x, 240 - 2 * y), c)) == (x, y)
    print("8/8 synthetic boundaries PASS")
    for x in (320, 280):
        try:
            validate_calibration(dict(c, left=(x, 240)))
        except ValueError:
            pass
        else:
            raise AssertionError
    assert map_position(None, c) is None
    assert map_position((math.nan, 0), c) is None
    assert map_position((400, 240), dict(c, left=(100, 240), right=(480, 240))) == (
        50,
        0,
    )
    print("Invalid, missing, asymmetric and reversed inputs PASS")
    lab = Lab(folder)
    t = 0

    def step(p, key="", dt=0.033):
        nonlocal t
        t += dt
        lab.tick(p, t, dt, 0.01, key)

    for pt in c.values():
        for i in range(65):
            step(pt, " " if i == 0 else "")
    assert load_calibration(folder / "calibration-1.csv") == c
    step(c["neutral"], " ")
    step((240, 180))
    step(None)
    step(c["neutral"])
    step(c["neutral"], " ")
    assert not lab.ctrl.active and lab.ctrl.xy == (50, 50)
    step((240, 180), " ")
    assert lab.ctrl.active
    step(c["neutral"], dt=0.2)
    assert not lab.ctrl.active and lab.ctrl.xy == (50, 50)
    print("Five calibration holds, loss, alignment lock and 200 ms gap PASS")
    step((240, 180), " ")
    step((240, 180), "t")

    def inverse(x, y):
        return 320 - 1.6 * x, 240 - 1.2 * y

    for i in range(1500):
        if not lab.mode:
            break
        step(inverse(*lab.target))
    with (folder / "attempts.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 27 and all(r["result"] == "hit" for r in rows)
    step(c["neutral"], "p")
    for i in range(25):
        step(c["neutral"])
    step(None)
    assert lab.index == 1 and not lab.ctrl.active
    print("27 simulated target holds and interruption scoring PASS")
    for mode, n in [
        ("steady", 3),
        ("move", 5),
        ("bounds", 8),
        ("loss", 10),
        ("performance", 1),
    ]:
        lab = Lab(folder, c)
        step(c["neutral"], " ")
        lab.begin(mode, t)
        for i in range(4000):
            if not lab.mode:
                break
            if mode == "loss":
                if lab.phase == "remove":
                    step(None)
                elif lab.phase in ("return", "wait"):
                    step(c["neutral"])
                else:
                    step((240, 180), " " if lab.phase == "align" else "")
            else:
                step(inverse(*(lab.target or ZERO)))
        assert not lab.mode and lab.index == n, mode
        print(mode, "simulation PASS")
    assert render(np.zeros((480, 640, 3), np.uint8), lab, 30, t).shape == (684, 1280, 3)


class CursorTests(unittest.TestCase):
    def test_mapping_and_modes(self):
        with tempfile.TemporaryDirectory() as folder:
            test(Path(folder))
