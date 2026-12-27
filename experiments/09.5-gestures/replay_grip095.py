import csv
import gzip
import shutil
from itertools import groupby
from pathlib import Path

import numpy as np
from lab095 import Control, new, write

source = Path("results/gestures")
with gzip.open(source / "Frames.csv.gz", "rt") as f:
    rows = [r for r in csv.DictReader(f) if r["id"] == "I1"]
gap = max(
    (list(g) for k, g in groupby(rows, key=lambda x: x["valid"]) if k == "0"), key=len
)
out = new("offline L3 grip loss replay")
shutil.copy(__file__, out)
shutil.copy(source / "Calibration.json", out)
ctrl = Control("grip")
log = []


def step(t, g, key=False):
    ctrl.update(g, t, lambda: 0, key, "geometry" if g is None else "")
    log.append([t, g, int(key), ctrl.state, *np.rad2deg(ctrl.a), ctrl.jump])


for i in range(33):
    step(i / 15, 60, i == 32)
assert ctrl.state == "ACTIVE"
for i in range(33, 36):
    step(i / 15, 45)
before = ctrl.a.copy()
loss = 2.4
for x in gap:
    step(loss + float(x["time_s"]) - float(gap[0]["time_s"]), None)
end = max(log[-1][0] + 0.07, loss + 2)
for t in np.arange(log[-1][0] + 0.066, end, 0.066):
    step(t, None)
for i in range(35):
    step(end + i / 15, 60 if i < 32 else 47)
hold = [x for x in log if x[0] >= loss]
assert all(x[3] == "HOLD" for x in hold)
drift = max(max(abs(np.array(x[4:10]) - np.rad2deg(before))) for x in hold)
resume = end + 35 / 15
step(resume, 47, True)
assert drift == 0 and ctrl.state == "ACTIVE" and ctrl.jump <= 5
write(
    out,
    "Loss",
    [
        "L3",
        "grip",
        loss,
        end,
        resume,
        drift,
        0,
        ctrl.jump,
        f"SIMULATED offline I1 invalid segment at {gap[0]['time_s']} s, {len(gap)} samples extended to 2 s. Scripted jaw commands and Space.",
    ],
)
with (out / "Replay.csv").open("w") as f:
    w = csv.writer(f)
    w.writerow(
        [
            "t",
            "goal",
            "space",
            "state",
            "pan",
            "lift",
            "elbow",
            "flex",
            "roll",
            "jaw",
            "jump",
        ]
    )
    w.writerows(log)
print((out / "Loss.csv").read_text())
