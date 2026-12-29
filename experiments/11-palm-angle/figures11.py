import csv
import json

import matplotlib
import numpy as np

matplotlib.use("Agg")
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt

d = Path("runs/20261227-210050-323454")
out = Path("runs/figures")
out.mkdir(exist_ok=True)


def read(p):
    with open(p) as f:
        return list(csv.DictReader(f))


tr = read(d / "Trials.csv")
fr = defaultdict(list)
for r in read(d / "Frames.csv"):
    fr[r["trial"]].append(r)
points = defaultdict(list)
for r in read(d / "Landmarks.csv"):
    points[r["frame"]].append([float(r[i] or "nan") for i in ("x_px", "y_px")])
cal = json.loads((d / "Calibration.json").read_text())
with open(d / "Summary.csv", "w") as f:
    w = csv.writer(f)
    w.writerow(Path("templates/Summary.csv").read_text().strip().split(","))
    for g in ("pinch", "tip", "side", "reach", "fist"):
        a = [r for r in tr if r["gesture"] == g]
        b = [r for r in a if int(r["evaluable"])]

        def total(k, l=a):
            return sum(int(r[k]) for r in l)

        delays = [float(r["delay_ms"]) for r in a if r["delay_ms"]]
        w.writerow(
            [
                g,
                len(a),
                len(b),
                total("clean_a"),
                total("clean_b"),
                total("false_a"),
                total("false_b"),
                total("false_a", b),
                total("false_b", b),
                total("confirmed_block"),
                len(delays),
                np.median(delays) if delays else "",
                max(delays, default=""),
            ]
        )
with open(d / "Coverage.csv", "w") as f:
    w = csv.writer(f)
    w.writerow(
        [
            "trial",
            "start_est_cm_median",
            "all_frames",
            "joint_valid",
            "action_frames",
            "action_under_two_extended",
            "action_normal_available",
            "action_B_blocked",
            "action_B_unknown",
        ]
    )
    for r in read(d / "Schedule.csv"):
        if r["mode"] != "scored":
            continue
        a = fr[r["id"]]
        b = [x for x in a if 2 <= float(x["phase_s"]) < 4]
        heights = [
            np.linalg.norm(np.diff(np.array(points[x["frame"]])[[0, 9]], axis=0))
            for x in a
            if float(x["phase_s"]) < 2 and x["valid_2d"] == "1"
        ]
        w.writerow(
            [
                r["id"],
                round(np.median(40 * cal["height"] / np.array(heights)), 2),
                len(a),
                sum(x["valid_2d"] == x["valid_normal"] == "1" for x in a),
                len(b),
                sum(float(x["extended"]) < 2 for x in b),
                sum(x["valid_normal"] == "1" for x in b),
                sum(x["state_b"] == "BLOCKED" for x in b),
                sum(x["state_b"] == "UNKNOWN" for x in b),
            ]
        )
ink = "#163141"
teal = "#00786D"
orange = "#C14D2A"
bg = "#F3F7F6"
gray = "#627B85"
plt.rcParams.update(
    {
        "figure.facecolor": bg,
        "axes.facecolor": bg,
        "text.color": ink,
        "axes.labelcolor": ink,
        "xtick.color": ink,
        "ytick.color": ink,
        "font.size": 11,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.bottom": False,
        "axes.spines.left": False,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
    }
)


def save(fig, name):
    fig.savefig(out / (name + ".png"), dpi=165, bbox_inches="tight", pad_inches=0.24)
    plt.close(fig)


fig, axs = plt.subplots(1, 3, figsize=(11, 4))
for ax, (k, t, title) in zip(
    axs, [("P01", 3, "P01  /  Intentional pinch"), ("T01", 2.667, "T01  /  Tilt cue")]
):
    r = min(fr[k], key=lambda x: abs(float(x["phase_s"]) - t))
    p = np.array(points[r["frame"]])
    p *= -1
    for chain in [
        [0, 1, 2, 3, 4],
        [0, 5, 6, 7, 8],
        [5, 9, 10, 11, 12],
        [9, 13, 14, 15, 16],
        [13, 17, 18, 19, 20],
        [0, 17],
    ]:
        ax.plot(*p[chain].T, "o-", color=gray, lw=1.8, ms=4)
    ax.plot(*p[[0, 5, 17, 0]].T, color=teal, lw=2)
    ax.plot(*p[[4, 8]].T, "o-", color=orange, lw=3, ms=6)
    for i in [0, 4, 5, 8, 9, 17]:
        ax.annotate(
            str(i),
            p[i],
            xytext={
                0: (0, -12),
                4: (-10, -4),
                8: (-9, 10),
                5: (-10, 0),
                9: (0, -10),
                17: (11, 0),
            }[i],
            textcoords="offset points",
            ha="center",
            va="center",
            fontsize=9,
            weight="bold",
            bbox={"fc": bg, "ec": "none", "pad": 0.4},
        )
    ax.set_aspect("equal", adjustable="box")
    ax.margins(0.15)
    ax.axis("off")
    ax.set_title(title, weight="bold", fontsize=12)
    ax.text(
        0.5,
        -0.065,
        f"{float(r['phase_s']):.3f} s    /    {float(r['opening_pct']):.1f}% open",
        transform=ax.transAxes,
        ha="center",
    )
ax = axs[2]
ax.set_title("Side view  /  Schematic", weight="bold", fontsize=12)
for a, c, n in [(0, gray, "n₀"), (40, teal, "n")]:
    a = np.deg2rad(a)
    v = np.array([np.sin(a), np.cos(a)])
    u = np.array([v[1], -v[0]])
    ax.plot(*np.array([[0, 0], v]).T, color=c, lw=6, solid_capstyle="round")
    ax.annotate(
        "",
        xy=0.86 * u,
        xytext=(0, 0),
        arrowprops={"arrowstyle": "->", "lw": 2.2, "color": c},
    )
    ax.text(*(0.97 * u), n, color=c, weight="bold", va="center")
ax.text(-0.07, -0.11, "Wrist", ha="center")
ax.text(0.37, 1.10, "Fingertips → lens", ha="center")
ax.axis("off")
ax.set(xlim=(-0.35, 1.15), ylim=(-0.84, 1.33), aspect="equal")
save(fig, "01-Geometry")
a = fr["T01"]
t = np.array([float(r["phase_s"]) for r in a])
fig, axs = plt.subplots(
    4, 1, figsize=(10, 6), sharex=True, gridspec_kw={"height_ratios": [2, 1.6, 1, 1]}
)
for ax in axs:
    ax.axvspan(2, 4, color="#DAEAE6")
    ax.axvline(t[77], color=orange, lw=1, ls=":")
    ax.set_xlim(0, 6)
for ax, key, threshold, label in zip(
    axs, ["opening_pct", "angle_deg"], [20, 30], ["Opening (%)", "Angle (°)"]
):
    ax.plot(t, [float(r[key] or "nan") for r in a], color=teal, lw=2)
    ax.axhline(threshold, color=orange, ls="--", lw=1)
    ax.set_ylabel(label)
    ax.set_ylim(-2, 106 if threshold == 20 else 38)
axs[0].axhline(35, color=gray, ls="--", lw=1)
axs[0].set_yticks([0, 20, 35, 70, 100])
axs[1].set_yticks([0, 15, 30])
for ax, key in zip(axs[2:], ["state_a", "state_b"]):
    ax.set_ylabel("Rule " + key[-1].upper(), rotation=0, labelpad=35, va="center")
    ax.set_yticks([])
    ax.set_ylim(0, 1)
    for j, r in enumerate(a):
        ax.axvspan(
            t[j],
            t[j + 1] if j + 1 < len(a) else 6,
            0.24,
            0.76,
            color={"OPEN": teal, "CLOSED": orange, "BLOCKED": ink}[r[key]],
            lw=0,
        )
    for x, label in [(1, "OPEN"), (3.6, "CLOSED"), (5.23, "OPEN")]:
        ax.text(
            x,
            0.5,
            label,
            ha="center",
            va="center",
            color="white",
            weight="bold",
            fontsize=9,
        )
axs[3].annotate(
    "1 frame blocked",
    xy=(2.65, 0.73),
    xytext=(1.5, 1.07),
    arrowprops={"arrowstyle": "->", "color": ink},
    ha="center",
    fontsize=9,
)
for x, label in [(1, "Open palm"), (3, "Tip toward lens"), (5, "Return open")]:
    axs[0].text(x, 117, label, ha="center", weight="bold")
axs[-1].set_xlabel("Seconds from start of T01")
save(fig, "02-Trace")
fig, ax = plt.subplots(figsize=(10, 3.8))
for i, (g, label) in enumerate(
    zip(
        ("pinch", "tip", "side", "reach", "fist"),
        (
            "Pinch · clean cycles",
            "Tip · false closes",
            "Side · false closes",
            "Reach · false closes",
            "Fist · false closes",
        ),
    )
):
    a = [r for r in tr if r["gesture"] == g]
    n = len(a)
    ax.text(-0.06, i, label, ha="right", va="center")
    for j, m in enumerate("ab"):
        k = sum(int(r[("clean_" if i == 0 else "false_") + m]) for r in a)
        y = i + 0.17 * (2 * j - 1)
        c = [ink, teal][j]
        ax.barh(y, n, height=0.24, color="#DCE6E7")
        ax.barh(y, k, height=0.24, color=c)
        ax.text(
            n + 0.09,
            y,
            f"{m.upper()}   {k}/{n}",
            va="center",
            color=c,
            weight="bold",
            fontsize=10,
        )
    ax.text(
        6,
        i,
        f"{sum(int(r['evaluable']) for r in a)}/{n}",
        va="center",
        ha="center",
        weight="bold",
    )
ax.set(xlim=(-0.2, 6.6), ylim=(4.6, -0.6))
ax.axis("off")
ax.text(6, -0.73, "Evaluable", ha="center", weight="bold")
ax.text(0, -0.73, "Count by rule  /  pale bars show all attempts", weight="bold")
save(fig, "03-Comparison")
