import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Arc

fig, axs = plt.subplots(1, 2, figsize=(10, 4.4), facecolor="#f6faf9")
ink = "#153449"
teal = "#006f68"
red = "#b84924"
for ax, theta in zip(axs, [0, 58]):
    a = np.deg2rad(theta)
    x = np.array([0, 1, 1.43, 1.75, 2])
    p = np.array([x * np.sin(a), x * np.cos(a)])
    ax.plot(*p, "o-", lw=3, c=teal, ms=8)
    for j, n in enumerate([0, 9, 10, 11, 12]):
        ax.annotate(
            str(n),
            p[:, j],
            xytext=(10, -1 if not theta else -11),
            textcoords="offset points",
            color=ink,
            weight="bold",
        )
    ax.plot([-0.49, p[0, -1]], [p[1, -1]] * 2, ls=":", c=ink)
    ax.plot([-0.49, 0], [0, 0], ls=":", c=ink)
    ax.annotate(
        "", (-0.41, p[1, -1]), (-0.41, 0), arrowprops=dict(arrowstyle="<->", color=red)
    )
    ax.text(
        -0.53,
        p[1, -1] / 2,
        "Image height",
        rotation=90,
        va="center",
        ha="right",
        color=red,
    )
    ax.add_patch(
        Arc(p[:, 2], 0.4, 0.4, theta1=90 - theta, theta2=270 - theta, color=red, lw=2)
    )
    ax.text(
        0.49 if not theta else 0.32, 1.47 if not theta else 1.18, "PIP 180°", color=red
    )
    if not theta:
        ax.annotate(
            "", (0.54, 1), (0.54, 0), arrowprops=dict(arrowstyle="<->", color=ink)
        )
        ax.text(0.67, 0.49, "Palm length\n0 to 9", va="center", color=ink)
    else:
        ax.annotate(
            "", (1.54, 1.57), (0.24, 0.76), arrowprops=dict(arrowstyle="<->", color=ink)
        )
        ax.text(1.14, 1.72, "3D length  0 to 12", ha="center", color=ink)
    ax.set(xlim=(-0.86, 2.2), ylim=(-0.27, 2.28), aspect="equal")
    ax.axis("off")
    ax.set_title(
        "Upright" if not theta else "Tipped toward lens", weight="bold", color=ink
    )
fig.text(
    0.5,
    0.05,
    "Side view   /   Camera to the right   /   Idealized projection, same straight finger",
    ha="center",
    color=ink,
)
fig.savefig("figures/01-Finger.png", bbox_inches="tight", dpi=165)
