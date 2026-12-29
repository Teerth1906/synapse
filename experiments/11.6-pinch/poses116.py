import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

fig, axs = plt.subplots(2, 2, figsize=(8, 7), facecolor="#f5f8f7")
for i, ax in enumerate(axs.flat):
    tilt, pinch = divmod(i, 2)
    a = np.array(
        [
            [0.0, 0],
            [-0.52, 0.38],
            [-0.88, 0.65],
            [-1.15, 0.89],
            [-1.47, 1.13],
            [-0.59, 1.31],
            [-0.66, 1.95],
            [-0.7, 2.31],
            [-0.72, 2.60],
            [0, 1.41],
            [0, 2.06],
            [0, 2.51],
            [0, 2.82],
            [0.48, 1.31],
            [0.57, 1.92],
            [0.6, 2.31],
            [0.63, 2.58],
            [0.88, 1.15],
            [1.03, 1.65],
            [1.13, 1.91],
            [1.2, 2.13],
        ]
    )
    if pinch:
        a[[2, 3, 4, 6, 7, 8]] = [
            [-0.85, 0.8],
            [-1.1, 1.28],
            [-1.12, 1.73],
            [-0.72, 1.85],
            [-0.95, 1.99],
            [-1.12, 1.73],
        ]
    if tilt:
        a[:, 1] *= 0.58
    for chain in [
        [0, 1, 2, 3, 4],
        [0, 5, 6, 7, 8],
        [5, 9, 10, 11, 12],
        [9, 13, 14, 15, 16],
        [13, 17, 18, 19, 20],
        [0, 17],
    ]:
        ax.plot(*a[chain].T, "o-", color="#156d67", lw=2, ms=5)
    ax.plot(*a[[4, 8]].T, "o--", ms=8, color="#c5532e")
    ax.plot(*a[[0, 9]].T, "--", color="#3868ba", lw=2)
    if i == 0:
        for j, offset in [(0, (11, 0)), (9, (12, 5)), (4, (-11, 0)), (8, (-11, 0))]:
            ax.annotate(
                str(j),
                a[j],
                xytext=offset,
                textcoords="offset points",
                ha="center",
                va="center",
                weight="bold",
            )
    ax.set(xlim=(-2, 2), ylim=(-0.2, 3.2), aspect="equal")
    ax.axis("off")
    ax.set_title(
        [
            "O   /   Open",
            "P   /   Pinch",
            "T   /   Hold tip",
            "X   /   Pinch while tipped",
        ][i],
        color="#15374a",
        weight="bold",
    )
fig.text(
    0.5,
    0.035,
    "Mirrored camera view   •   Tipped fingers point toward the viewer",
    ha="center",
)
fig.savefig("figures/01-Poses.png", dpi=165, bbox_inches="tight")
