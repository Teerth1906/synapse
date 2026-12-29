import csv, numpy as np, matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path

d = Path("results/20261229-143658-061301")


def read(n):
    return list(csv.DictReader(open(d / (n + ".csv"))))


ink = "#153449"
teal = "#006f68"
red = "#b84924"
gray = "#748995"
bg = "#f6faf9"
plt.rcParams.update(
    {
        "axes.facecolor": bg,
        "figure.facecolor": bg,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.bottom": False,
        "axes.spines.left": False,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "text.color": ink,
        "axes.labelcolor": ink,
        "xtick.color": ink,
        "ytick.color": ink,
        "font.size": 11,
    }
)


def save(fig, n):
    fig.savefig("figures/" + n + ".png", bbox_inches="tight", pad_inches=0.25, dpi=165)
    plt.close(fig)


scores = read("TrialScores")
k = next(
    r["trial"] for r in scores if r["eligible"] == "1" and r["trial"].startswith("T")
)
a = [r for r in read("Comparison") if r["trial"] == k and 4 <= float(r["phase_s"]) < 9]
f = {(r["frame"], r["finger"]): r for r in read("Fingers") if r["trial"] == k}
t = [float(r["phase_s"]) for r in a]
fig, axs = plt.subplots(
    5,
    1,
    figsize=(10, 7.5),
    sharex=True,
    gridspec_kw={"height_ratios": [1, 1, 1, 1, 0.45]},
)
for ax in axs:
    ax.axvspan(8, 9, color="#fce8bf")
    ax.axvline(7, ls=":", color=gray)
    ax.set_xlim(4, 9)
axs[0].plot(t, [float(r["angle_deg"]) for r in a], color=ink, lw=2)
for ax, v, name in zip(
    axs, [30, 1.12, 1.12, 150], ["Palm (°)", "2D ratio", "3D ratio", "PIP (°)"]
):
    ax.axhline(v, ls="--", color=gray)
    ax.set_ylabel(name)
for key, c in zip(["middle", "ring", "little"], [teal, red, "#5b59ae"]):
    for ax, field in zip(axs[1:4], ["ratio2", "ratio3", "pip_deg"]):
        ax.plot(
            t,
            [float(f[r["frame"], key][field]) for r in a],
            lw=1.6,
            color=c,
            label=key.title(),
        )
axs[-1].axhspan(0.3, 0.7, color=teal)
axs[-1].set(ylim=(0, 1), yticks=[], xlabel="Seconds from trial start", ylabel="Usable")
assert all(x["base_valid"] == "1" for x in a)
axs[-1].text(
    6.5,
    0.5,
    f"All {len(a)} frames available",
    color="white",
    ha="center",
    va="center",
    fontsize=9,
)
fig.legend(
    *axs[1].get_legend_handles_labels(),
    loc="upper right",
    bbox_to_anchor=(0.92, 0.969),
    ncol=3,
    frameon=False,
)
fig.text(0.125, 0.93, k + "   /   Slow tilt and hold", weight="bold", fontsize=13)
for x, l in [(0.30, "Slow tip"), (0.7, "Hold"), (0.9, "Scoring second")]:
    axs[0].text(x, 1.12, l, ha="center", transform=axs[0].transAxes)
save(fig, "02-Sweep")
fig, ax = plt.subplots(figsize=(10, 6.3))
ax.set_xlim(-2, 3)
ax.set_ylim(10, -1.55)
ax.axis("off")
for i, name in enumerate(["Image ratio", "3D ratio", "Joint angle"]):
    ax.text(i + 0.5, -0.7, name, ha="center", weight="bold")
ax.text(-1.95, -0.7, "Trial    /    Intended pose", weight="bold")
names = [
    "Open · front",
    "Open · tipped",
    "Curl · front",
    "Pinch · tipped",
    "Open · tipped",
    "Pinch · tipped",
    "Curl · tipped",
    "Pinch · front",
    "Open · tipped",
    "Curl · tipped",
]
for i, (r, n) in enumerate(zip(scores, names)):
    ax.text(-1.95, i + 0.5, r["trial"], va="center", weight="bold")
    ax.text(-1.55, i + 0.5, n, va="center")
    for j, m in enumerate(["2", "3", "_pip"]):
        label = r["label" + m]
        ok = label == r["expected"]
        ax.add_patch(
            plt.Rectangle(
                (j + 0.025, i + 0.04),
                0.95,
                0.92,
                color=("#d2ece6" if ok else "#f9ddce")
                if r["eligible"] == "1"
                else "#ddd",
            )
        )
        ax.text(
            j + 0.5,
            i + 0.5,
            (f"{float(r['pass' + m + '_pct']):.1f}".removesuffix(".0") + "%")
            if r["eligible"] == "1"
            else "Excluded",
            ha="center",
            va="center",
            weight="bold",
            color=teal if ok else red,
        )
ax.text(
    -1.95,
    -1.32,
    "Frames passing the extension check   /   Lower is better for curls",
    weight="bold",
    fontsize=13,
)
save(fig, "03-Trials")
