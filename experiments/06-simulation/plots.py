import sys
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import csv

import matplotlib.pyplot as plt

run = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
out = run / "figures" if len(sys.argv) > 1 else run / "runs" / "plots"
out.mkdir(parents=True, exist_ok=True)


def rows(path):
    return list(csv.DictReader(open(run / (path + ".csv"))))


sw = rows("Sweep")
g = rows("Gravity")
teal = "#03796e"
blue = "#234269"
gold = "#c65a1e"
plt.rcParams.update(
    {
        "font.size": 12,
        "text.color": blue,
        "axes.labelcolor": blue,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.spines.bottom": False,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.alpha": 0.23,
        "xtick.color": blue,
        "ytick.color": blue,
    }
)


def finish(name):
    plt.tight_layout(pad=1.3)
    plt.savefig(out / (name + ".png"), dpi=155)
    plt.close()


f, ax = plt.subplots(1, 2, figsize=(12, 4.3))
for a, i, title in zip(ax, [4, 14], ["Shoulder lift   /   +15°", "Jaw   /   +60°"]):
    t, u, q = np.loadtxt(
        run / f"data/{i}.csv", delimiter=",", skiprows=1, usecols=(2, 4, 5)
    ).T
    a.plot(t, u, "--", color=gold, label="Command")
    a.plot(t, q, color=teal, lw=2.5, label="Measured")
    a.set(
        xlim=(0, 0.55),
        xlabel="Time after command (s)",
        ylabel="Angle (°)",
        ylim=(-2, max(q) * 1.24),
    )
    a.set_title(title, loc="left", weight="bold")
    a.text(t[q.argmax()], max(q) * 1.07, f"{max(q):.2f}°")
    a.legend(loc="lower right", frameon=False)
finish("response")
labels = ["Pan", "Lift", "Elbow", "Flex", "Roll"]
f, ax = plt.subplots(2, 1, figsize=(10, 7))
for a, metric, title in zip(
    ax,
    ["displacement_mm", "abs_error_deg"],
    ["Tool displacement (mm)", "Final angular error (°)"],
):
    for j, col in enumerate([blue, teal]):
        v = [float(s[metric]) for s in sw[j:10:2]]
        b = a.bar(
            np.arange(5) + 0.2 * (2 * j - 1),
            v,
            0.38,
            color=col,
            label=["−15°", "+15°"][j],
        )
        a.bar_label(b, fmt="%.2f" if a == ax[0] else "%.4f", fontsize=10, padding=3)
    a.set_xticks(range(5), labels)
    a.set_ylim(0, a.get_ylim()[1] * 1.17)
    a.set_title(title, loc="left", weight="bold")
    a.legend(ncol=2, frameon=False)
    a.xaxis.grid(False)
finish("comparison")
plt.figure(figsize=(9, 3.4))
z = np.array([float(s["tool_z_mm"]) for s in g])
b = plt.barh(["−15°", "0°", "+15°"], z[::2] - z[1::2], color=teal, height=0.5)
plt.bar_label(b, fmt="%.3f mm", padding=6)
plt.xlim(-0.51, 0)
plt.gca().invert_yaxis()
plt.gca().yaxis.grid(False)
plt.title(
    "Change in tool height under gravity   /   loaded Z − zero-gravity Z",
    loc="left",
    weight="bold",
)
plt.xlabel("Vertical difference (mm)")
finish("gravity")
