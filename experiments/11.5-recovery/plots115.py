import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import csv, numpy as np
from pathlib import Path
from collections import defaultdict

d = Path("results/20261229-113055-766013")


def read(p):
    return list(csv.DictReader(open(p)))


a = defaultdict(list)
for r in read(d / "Decisions.csv"):
    a[r["trial"]].append(r)
s = read(d / "Scoring.csv")
eligible = [r for r in s if r["gesture"] == "tip" and r["paired"] == "1"]
k = next(
    (r["trial"] for r in eligible if "false B=1" in r["notes"]), eligible[0]["trial"]
)
ink = "#14344a"
green = "#007565"
red = "#bb4123"
bg = "#f5f8f7"
colors = dict(
    OPEN=green, CLOSED=red, UNKNOWN="#bac3cb", WAIT_OPEN="#edb64a", BLOCKED=ink
)
plt.rcParams.update(
    {
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.spines.bottom": False,
        "figure.facecolor": bg,
        "axes.facecolor": bg,
        "text.color": ink,
        "axes.labelcolor": ink,
        "xtick.color": ink,
        "ytick.color": ink,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "font.size": 11,
    }
)


def bands(ax, rows, rule, offset=0):
    for i, r in enumerate(rows):
        t = float(r["phase_s"])
        end = float(rows[i + 1]["phase_s"]) if i + 1 < len(rows) else round(t)
        ax.axvspan(
            t - offset, end - offset, 0.24, 0.76, color=colors[r["state_" + rule]], lw=0
        )


def legend(fig, keys):
    fig.legend(
        handles=[
            Patch(color=colors[k], label=k.replace("_", " ").title()) for k in keys
        ],
        loc="lower center",
        ncol=5,
        frameon=False,
    )


def save(fig, f):
    fig.subplots_adjust(bottom=0.18)
    fig.savefig("figures/" + f + ".png", dpi=160, bbox_inches="tight", pad_inches=0.24)
    plt.close(fig)


fig, axs = plt.subplots(
    4,
    1,
    figsize=(10, 5.9),
    sharex=True,
    gridspec_kw=dict(height_ratios=[2, 1.65, 0.8, 0.8]),
)
rows = a[k]
t = np.array([float(r["phase_s"]) for r in rows])
for ax in axs:
    ax.set_xlim(0, 6)
    ax.axvspan(2, 4, color="#dfebe7")
for ax, name, levels, title in zip(
    axs, ["opening_pct", "angle_deg"], [[20, 35], [30]], ["Opening (%)", "Angle (°)"]
):
    y = [float(r[name]) if r["valid_joint"] == "1" else np.nan for r in rows]
    ax.plot(t, y, color=ink, lw=1.8)
    for v in levels:
        ax.axhline(v, color=red, ls="--", lw=1)
    for i, r in enumerate(rows[:-1]):
        if r["valid_joint"] == "0":
            ax.axvspan(t[i], t[i + 1], color=colors["UNKNOWN"], lw=0)
        elif r["state_c"] == "WAIT_OPEN":
            ax.axvspan(t[i], t[i + 1], color=colors["WAIT_OPEN"], alpha=0.5, lw=0)
    ax.set_ylabel(title)
    ax.set_ylim(0, 110 if levels[0] == 20 else 35)
    ax.set_yticks([0, 20, 35, 70, 100] if levels[0] == 20 else [0, 15, 30])
for i, m in enumerate("bc"):
    bands(axs[i + 2], rows, m)
    axs[i + 2].set_ylabel("Rule " + m.upper(), rotation=0, labelpad=30, va="center")
    axs[i + 2].set_yticks([])
for x, n in [(1, "Open"), (3, "Tip"), (5, "Return open")]:
    axs[0].text(x, 118, n, ha="center", weight="bold")
axs[-1].set_xlabel(k + "  /  seconds from start")
legend(fig, ["OPEN", "UNKNOWN", "WAIT_OPEN"])
save(fig, "02-Trace")
fig, axs = plt.subplots(4, 1, figsize=(10, 4.65), sharex=True)
for ax, k in zip(axs, ["Q1", "Q2", "R1", "R2"]):
    p = 0 if k.startswith("Q") else 2
    ax.set_xlim(-2, 6)
    ax.set_yticks([])
    ax.set_ylabel(k, rotation=0, labelpad=20, weight="bold", va="center")
    ax.axvspan(p, p + 2, color="#f6dcd6")
    ax.text(p + 1, 0.95, "Pinch cue", va="center", ha="center", fontsize=9)
    bands(ax, a[k], "c", 4)
    ax.axvline(0, color=ink, ls=":", lw=1)
axs[0].set_title(
    "Rule C   /   No angle block during any of these four tips",
    loc="left",
    pad=18,
    weight="bold",
)
axs[-1].set_xlabel("Seconds from end of TIP   ·   Q ends at +4 s, R at +6 s")
legend(fig, colors)
save(fig, "03-Return")
