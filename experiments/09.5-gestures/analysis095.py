import csv
import gzip
import json
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def rows(folder, name):
    if name == "Frames":
        with gzip.open(folder / "Frames.csv.gz", "rt") as f:
            return list(csv.DictReader(f))
    with open(folder / (name + ".csv")) as f:
        return list(csv.DictReader(f))


A, B, D = [Path("results") / name for name in ("reach", "gestures", "recovery")]
p = np.array(json.loads((A / "Settings.json").read_text())["neutral_mm"])
F = Path("runs/plots")
F.mkdir(parents=True, exist_ok=True)


def col(r, k):
    return np.array([float(x[k] or "nan") for x in r])


def mat(r, ks):
    return np.array([col(r, k) for k in ks.split()]).T


def xyz(r):
    return mat(r, "x_mm y_mm z_mm") - p


def trial(r, k):
    return [x for x in r if x["id"] == k]


ar = rows(A, "Frames")
br = rows(B, "Frames")
dr = rows(D, "Frames")
reach = [x for x in ar if x["id"].startswith("R")]
tilt = [x for x in br if x["id"].startswith("T")]
rt = rows(A, "Trials")[:15]
tt = rows(B, "Trials")[:15]
for v in [30, 40, 50]:
    a = [r for r in rt if float(r["reference"]) == v]
    print(
        v, np.median(col(a, "median_output")), np.mean(abs(col(a, "median_signal") - v))
    )
for G in [
    reach,
    tilt,
    [x for x in br if x["id"].startswith("G")],
    [x for x in br if x["id"].startswith("I")],
]:
    print(
        G[0]["id"],
        sum(len(s) - 1 for k in {x["id"] for x in G} if (s := trial(G, k)))
        / sum(np.ptp(col(trial(G, k), "time_s")) for k in {x["id"] for x in G}),
        sum(x["close_state"] == "closed" for x in G),
    )
print(
    "drift",
    max(np.linalg.norm(xyz(reach)[:, 1:], axis=1)),
    max(abs(col(reach, "roll_deg") - 0.00038939837)),
)
print(
    "roll",
    np.mean(col(tt, "abs_error")),
    np.median(col([x for x in tt if float(x["reference"]) == 0], "median_output")),
)
print("clamp", sum(abs(col(reach, "goal_dx_mm")) == 15), len(reach))
print(
    "R2",
    [
        (x[k])
        for x in trial(reach, "R2")[-1:]
        for k in ["height_px", "apparent_cm", "goal_dx_mm", "x_mm"]
    ],
)
for i in range(1, 6):
    g = trial(br, "G" + str(i))
    print(i, min(col(g, "jaw_deg")), max(col(g[-5:], "jaw_deg")))
a = [x for r in [ar, br, dr] for x in r if x["accepted"] == "1"]
print("accepted", len(a), max(col(a, "contacts")))
for k, lim in zip(
    ["pan", "lift", "elbow", "flex", "roll", "jaw"], rows(Path("."), "Limits")
):
    q = np.deg2rad(col(a, k + "_deg"))
    assert (q >= float(lim["min_rad"])).all() and (q <= float(lim["max_rad"])).all()
i = trial(br, "I1")
print(
    "I1",
    [
        (x["phase"], x["height_px"], x["pinch_px"], x["opening_pct"], x["apparent_cm"])
        for x in i
        if x["close_state"] == "closed"
    ][:3],
)
blue = "#183854"
teal = "#007b70"
red = "#c54b20"
plt.rcParams.update(
    {
        "font.size": 11,
        "text.color": blue,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.23,
        "figure.figsize": (9, 3.6),
    }
)


def finish(name):
    plt.tight_layout()
    plt.savefig(F / (name + ".png"), dpi=150, bbox_inches="tight")
    plt.close()


fig, ax = plt.subplots(figsize=(10, 3.5))
ax.axis("off")
for line in [
    [(2, 0), (1, 1), (0.3, 2), (0.1, 3)],
    [(2, 0), (1.2, 3), (1.2, 5)],
    [(2, 0), (2.2, 3.3), (2.2, 5.7)],
    [(2, 0), (3.2, 3), (3.2, 5)],
    [(2, 0), (4, 2.5), (4, 4)],
    [(1.2, 3), (2.2, 3.3), (3.2, 3), (4, 2.5)],
]:
    ax.plot(*zip(*line), lw=4, c=teal, solid_capstyle="round")
for x, y, s in [(2, 0, 0), (0.1, 3, 4), (1.2, 5, 8), (2.2, 3.3, 9)]:
    ax.text(
        x,
        y,
        str(s),
        ha="center",
        va="center",
        color="white",
        bbox={"boxstyle": "circle", "fc": blue},
    )
for y, a, z in [
    (5, "Palm height   0 to 9", "Reach   ±15 mm"),
    (3, "Tilt of line   0 to 9", "Wrist roll   ±20°"),
    (1, "Gap   4 to 8  /  height", "Jaw   0 to 60°"),
]:
    ax.text(5, y, a, va="center")
    ax.text(10, y, "→   " + z, va="center", weight="bold", color=teal)
ax.set(xlim=(-0.5, 15), ylim=(-0.6, 6.2))
finish("01-Mapping")
x = np.arange(1, 16)
req = [
    np.median(
        [
            float(r["goal_dx_mm"])
            for r in trial(reach, "R" + str(k))
            if float(r["phase"]) >= 1
        ]
    )
    for k in x
]
plt.plot(x, 1.5 * (40 - col(rt, "reference")), "--", color=blue, label="Expected")
plt.scatter(x, req, facecolors="none", edgecolors=red, s=100, label="Requested")
plt.scatter(x, col(rt, "median_output"), color=teal, s=22, label="Verified")
plt.xticks(x)
plt.xlabel("Reach trial")
plt.ylabel("X change (mm)")
plt.legend(ncol=3, loc="upper center")
plt.ylim(-18, 24)
finish("02-Reach")
x = np.linspace(-20, 20, 201)
plt.plot(
    x, 24 * np.sin(np.deg2rad(abs(x) / 2)), color=red, label="12 mm radius prediction"
)
plt.scatter(
    col(tilt, "roll_deg") - 0.0003894,
    np.linalg.norm(xyz(tilt), axis=1),
    s=12,
    alpha=0.45,
    c=teal,
    label="Measured",
)
plt.xlabel("Wrist change (degrees)")
plt.ylabel("Site displacement (mm)")
plt.legend()
finish("03-Roll")
g = trial(br, "G3")
plt.plot(col(g, "phase"), col(g, "opening_pct"), c=blue, label="Hand request")
plt.plot(col(g, "phase"), col(g, "jaw_deg") / 0.6, c=teal, label="Displayed jaw")
for y in [20, 35]:
    plt.axhline(y, ls="--", color=red, lw=1)
plt.axvspan(2, 4, color=teal, alpha=0.08)
plt.xlabel("G3 elapsed time (s)")
plt.ylabel("Opening (%)")
plt.legend(loc="upper center")
finish("04-Grip")
x = col(i, "phase")
y = col(i, "opening_pct")
fig, axes = plt.subplots(2, 1, sharex=True, figsize=(9, 5))
for ax, k, label in zip(
    axes, ["opening_pct", "apparent_cm"], ["Opening (%)", "Depth (cm)"]
):
    ax.plot(x, col(i, k), ".-", color=teal)
    ax.fill_between(
        x,
        0,
        1,
        where=np.isnan(y),
        step="mid",
        transform=ax.get_xaxis_transform(),
        color="gray",
        alpha=0.2,
    )
    ax.set_ylabel(label)
ax.set_xlabel("I1 elapsed time (s)")
axes[0].scatter(x[y <= 20], y[y <= 20], color=red, label="False close request")
axes[0].legend()
finish("05-Interference")
