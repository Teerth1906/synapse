"""Plot the two readouts from the same fingertip tilt."""

import csv
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

folder = Path(__file__).resolve().parents[1] / "experiments/05-gestures"
with (folder / "trial8.csv").open() as source:
    rows = list(csv.DictReader(source))


def series(field):
    return [float(r[field]) if r[field] else float("nan") for r in rows]


t = series("sec")
depth = series("depth")
grip = series("grip")
fig, (a, b) = plt.subplots(2, 1, sharex=True, figsize=(8, 3.6), layout="constrained")
for ax, y, color, label in [
    (a, depth, "#007665", "Estimated distance (cm)"),
    (b, grip, "#a04413", "Gripper opening (%)"),
]:
    ax.set_title(label, loc="left", fontsize=11)
    ax.spines[["right", "top", "left"]].set_visible(False)
    ax.grid(axis="y", alpha=0.25)
    ax.tick_params(length=0, pad=5)
    ax.plot(t, y, color=color, lw=2)
    ax.set_xlim(0, t[-1])
a.axhline(40, ls="--", color="#555", lw=0.8)
b.axhspan(20, 35, color="#ebac71", alpha=0.25)
b.set_xlabel("Seconds into trial 8")
for ax, y, i, label, offset in [
    (a, depth, depth.index(max(v for v in depth if math.isfinite(v))), "71.84 cm", (28, -6)),
    (b, grip, grip.index(0), "0% open", (-95, 6)),
]:
    ax.annotate(
        label,
        (t[i], y[i]),
        xytext=offset,
        textcoords="offset points",
        arrowprops={"arrowstyle": "-", "lw": 0.8},
    )
fig.savefig(folder / "trial8.png", dpi=160)
