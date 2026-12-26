import csv
import tempfile
import unittest
from pathlib import Path

from cursor_04b import Lab, old


def run(d):
    c = dict(
        zip(old.POSES, [(320, 240), (480, 240), (160, 240), (320, 120), (320, 360)])
    )
    lab = Lab(d, c)
    t = 0

    def step(pt=(240, 180), key="", dt=0.04):
        nonlocal t
        t += dt
        lab.tick(pt, t, dt, 0.01, key)

    step((320, 240), " ")
    step(key="l")
    for i in range(10):
        for _ in range(18):
            step()
        assert lab.phase == "remove"
        step(None)
        frozen = lab.ctrl.xy
        assert not lab.ctrl.active
        step((320, 240))
        for _ in range(20):
            step()
        step(key=" ")
        assert not lab.ctrl.active and lab.ctrl.xy == frozen
        for _ in range(36):
            step()
        assert not lab.ctrl.active and lab.ctrl.xy == frozen
        step(key=" ")
        assert lab.ctrl.active
    with (d / "attempts.csv").open() as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 10 and all(x["result"] == "pass" for x in rows)
    assert not lab.auto and not lab.drift and lab.rejects == 10
    print(
        "Simulated recovery 10/10, 10 early keypresses blocked, zero auto resumes or frozen cursor changes"
    )
    step(key="t")
    for name, pt in old.TARGETS:
        assert lab.target is None and lab.start is None
        for _ in range(17):
            step()
        assert lab.present(t)
        lab.onset(t + 0.001)
        for _ in range(14):
            step((320 - pt[0] * 1.6, 240 - pt[1] * 1.2))
    with (d / "acquisitions.csv").open() as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 27 and all(
        r["status"] == "hit" and 0.55 < float(r["elapsed_s"]) < 0.57 for r in rows
    )
    print(
        "27 synthetic presentations timed from simulated display request, hidden during preparation"
    )
    step(dt=0.2)
    assert not lab.ctrl.active
    for _ in range(60):
        step()
    assert not lab.ctrl.active
    step((320, 240), " ")
    assert not lab.ctrl.active
    print("Timeout, no automatic restart, and misalignment rejection passed")


class RecoveryTests(unittest.TestCase):
    def test_recovery_and_presentation(self):
        with tempfile.TemporaryDirectory() as folder:
            run(Path(folder))
