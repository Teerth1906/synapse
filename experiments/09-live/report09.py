import csv
import gzip
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt

out = Path("results")
plots = Path("runs/plots")
plots.mkdir(parents=True, exist_ok=True)


def read(f):
    if f == "Frames":
        with gzip.open(out / "Frames.csv.gz", "rt") as stream:
            return list(csv.DictReader(stream))
    with (out / (f + ".csv")).open() as stream:
        return list(csv.DictReader(stream))


r = read("Frames")
targets = read("Targets")


def col(a, k):
    return np.array([float(x[k]) for x in a])


def pos(a, k):
    return np.array([col(a, k + "_" + v + "_mm") for v in "xyz"]).T


p = pos(r[:1], "actual")[0]
green = "#00796b"
navy = "#173752"
red = "#bb4b14"
purple = "#7756ad"
plt.rcParams.update(
    {
        "font.size": 11,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.2,
        "text.color": navy,
    }
)


def finish(name):
    plt.tight_layout()
    plt.savefig(plots / (name + ".png"), dpi=155, bbox_inches="tight")
    plt.close()


fig, ax = plt.subplots(figsize=(12, 2.6))
ax.axis("off")
for i, s in enumerate(
    [
        "Camera\n640 × 480",
        "Palm center\n+ geometry",
        "YZ goal\n4 mm step",
        "Previous pose\nIK + checks",
        "Display\nverified pose",
    ]
):
    x = 0.095 + i * 0.202
    ax.text(
        x,
        0.74,
        s,
        ha="center",
        va="center",
        bbox={"boxstyle": "round,pad=.7", "fc": "#e6f4f2", "ec": green},
    )
    if i < 4:
        ax.annotate(
            "",
            (x + 0.135, 0.74),
            (x + 0.067, 0.74),
            arrowprops={"arrowstyle": "->", "color": navy},
        )
ax.text(
    0.5,
    0.13,
    "HOLD   /   Freeze all six angles until 2 s valid, aligned and Space pressed",
    ha="center",
    color=red,
    weight="bold",
)
for x in [0.297, 0.701]:
    ax.annotate("", (x, 0.26), (x, 0.5), arrowprops={"arrowstyle": "->", "color": red})
finish("01-Loop")
fig, axes = plt.subplots(2, 2, figsize=(9, 8))
for d, ax in zip(["right", "left", "up", "down"], axes.flat):
    for t, c in zip([t for t in targets if t["direction"] == d], [green, navy, purple]):
        a = [
            x
            for x in r
            if float(t["cue_s"]) <= float(x["commit_s"]) <= float(t["completed_s"])
        ]
        y, z = float(t["dy_mm"]), float(t["dz_mm"])
        P = pos(a, "actual") - p
        ax.plot(P[:, 1], P[:, 2], color=c, lw=1.6, label="#" + t["trial"])
        ax.scatter(*P[-1, 1:], s=20, color=c)
        reverse = (P[:, 1] * y + P[:, 2] * z) / np.hypot(y, z)
        print(d, t["trial"], reverse.min(), sum(np.diff(reverse) < -1))
        if t["trial"] == "8":
            sample = a
            cue = t
    ax.add_patch(plt.Circle((y, z), 10, fill=False, color=red, ls="--"))
    ax.scatter(y, z, marker="+", color=red)
    ax.set(
        xlim=(-44, 44),
        ylim=(-38, 38),
        xlabel="Y offset (mm)",
        ylabel="Z offset (mm)",
        aspect="equal",
        title=d.title(),
    )
    ax.legend(ncol=3, fontsize=8, loc="upper left" if d != "up" else "lower left")
finish("03-Aiming")
fig, ax = plt.subplots(figsize=(9, 4))
x = col(sample, "commit_s") - float(cue["cue_s"])
ax.axhline(-25, color=red, ls="--", label="Fixed cue")
for k, c, m in [("goal", purple, "-"), ("request", navy, "o"), ("actual", green, "-")]:
    ax.plot(
        x, pos(sample, k)[:, 2] - p[2], m, color=c, label=k.title(), ms=5, mfc="none"
    )
ax.set(xlabel="Seconds from cue", ylabel="Z offset (mm)", title="Trial 8   /   Down")
ax.legend()
finish("04-Trace")
print(
    "8",
    [
        (x["t_s"], x["goal_z_mm"], x["request_z_mm"], x["actual_z_mm"])
        for x in sample[::8]
    ],
)
a = read("Recovery")[6]
start = float(a["invalid_s"])
s = [
    v for v in r if start - 1 < float(v["commit_s"]) < float(a["manual_resume_s"]) + 0.6
]
x = col(s, "commit_s") - start
fig, axes = plt.subplots(3, 1, sharex=True, figsize=(10, 5))
axes[0].step(x, col(s, "geometry"), where="post", color=green)
axes[0].set_yticks([0, 1], ["Invalid", "Valid"])
axes[1].step(x, [int(v["state"] == "ACTIVE") for v in s], where="post", color=navy)
axes[1].set_yticks([0, 1], ["HOLD", "ACTIVE"])
axes[2].plot(x, pos(s, "actual") - p, label=["X", "Y", "Z"])
axes[2].set(xlabel="Time from loss (s)", ylabel="Offset (mm)")
axes[2].legend(ncol=3)
for ax in axes:
    ax.axvspan(0, float(a["manual_resume_s"]) - start, color=red, alpha=0.09)
finish("05-Recovery")
a = [x for x in r if x["accepted"] == "1"]
print(
    len(a),
    max(col(a, "max_jump_deg")),
    sum(col(a, "contacts")),
    max(col(a, "ik_error_mm")),
)
