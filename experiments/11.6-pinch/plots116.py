import matplotlib

matplotlib.use("Agg")
import csv, numpy as np, matplotlib.pyplot as plt
from pathlib import Path

d = Path("results/20261229-142005-525090")


def rows(n):
    return list(csv.DictReader(open(d / (n + ".csv"))))


a = [r for r in rows("Features") if r["trial"] == "T1"]
t = np.array([float(r["phase_s"]) for r in a])
ok = np.array([r["paired_valid"] == "1" for r in a])
ink = "#173347"
teal = "#007467"
orange = "#c4512b"
gray = "#939fa8"
bg = "#f7faf9"
plt.rcParams.update(
    {
        "figure.facecolor": bg,
        "axes.facecolor": bg,
        "text.color": ink,
        "axes.labelcolor": ink,
        "xtick.color": ink,
        "ytick.color": ink,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.spines.bottom": False,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "font.size": 11,
    }
)


def save(fig, n):
    fig.savefig("figures/" + n + ".png", bbox_inches="tight", pad_inches=0.25, dpi=165)
    plt.close(fig)


fig, axs = plt.subplots(3, 1, figsize=(10, 6), sharex=True)
for ax in axs:
    ax.axvspan(5, 6, color="#ffedbe")
    for x in (2, 4, 6):
        ax.axvline(x, color=gray, ls=":")
    ax.set_xlim(0, 8)
for ax, key, label, threshold in zip(
    axs, ["angle_deg", "extended"], ["Angle (°)", "Extended fingers"], [30, 2]
):
    y = np.array([float(r[key] or "nan") for r in a])
    ax.axhline(threshold, color=orange, ls="--", lw=1)
    ax.scatter(t, y, c=np.where(ok, teal, gray), s=8)
    ax.set_ylabel(label)
axs[1].set_yticks([0, 1, 2, 3])
axs[1].set_ylim(-0.3, 3.3)
for x, l in zip([1, 3, 5, 7], ["Open", "Tip", "Hold tip", "Return open"]):
    axs[0].text(x / 8, 1.1, l, transform=axs[0].transAxes, ha="center", weight="bold")
for key, c, ls in [("2", teal, "-"), ("3", orange, "--")]:
    axs[2].plot(
        t,
        [float(r["opening" + key + "_pct"] or "nan") for r in a],
        ls,
        color=c,
        label=key + "D",
        lw=2,
    )
axs[2].set(
    ylim=(-5, 107), ylabel="Opening (%)", xlabel="T1   /   seconds from cue start"
)
axs[2].legend(loc="lower left", frameon=False, ncol=2)
fig.text(
    0.5,
    -0.04,
    "Gray dots = rejected frames     •     Gold = scoring second     •     Gaps = unavailable openings",
    ha="center",
)
save(fig, "02-Visibility")
fig, ax = plt.subplots(figsize=(10, 5.6))
for v in (20, 35):
    ax.axvline(v, color=gray, ls="--")
    ax.text(v, -0.8, str(v) + "%", ha="center")
for i, r in enumerate(rows("Trials")):
    ax.axhline(i, color="#e1e9e8", lw=0.8)
    if r["eligible"] == "1":
        for j, m, c, dy in [("2", "o", teal, -0.13), ("3", "D", orange, 0.13)]:
            ax.scatter(
                float(r["median_opening" + j + "_pct"]),
                i + dy,
                color=c,
                marker=m,
                s=55,
                zorder=3,
                label=j + "D" if i == 0 else None,
            )
    else:
        ax.text(
            49,
            i,
            f"Excluded   /   {r['valid_pairs']} of {r['rows']} frames usable",
            va="center",
            color="#536572",
        )
ax.set_yticks(range(10), [x["trial"] for x in rows("Trials")])
ax.set_xlim(-3, 103)
ax.set_ylim(9.6, -1.4)
ax.set_xlabel("Median calibrated opening (%)")
ax.legend(ncol=2, frameon=False, loc="upper right")
ax.set_title(
    "Held poses   /   Both methods used the same frames", loc="left", weight="bold"
)
save(fig, "03-Gaps")
