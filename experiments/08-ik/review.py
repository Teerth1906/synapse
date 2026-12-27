import sys
from pathlib import Path

import bench as b
import numpy as np
from fk07 import read, save
from lab08 import EPS, norm, solve_one, verified

out = Path(sys.argv[1])


def data(name):
    return read(out / (name + ".csv"))


def col(rows, name):
    return np.array([float(r[name]) for r in rows])


def matrix(rows, keys):
    return np.array([col(rows, k) for k in keys.split()]).T


joints = "pan_deg lift_deg elbow_deg flex_deg roll_deg"
rows = data("Results")
attempts = data("Attempts")
trace = data("Trace")
paths = data("Continuity")


def stats():
    assert (
        len(rows) == 30
        and len(paths) == 82
        and len(attempts) == sum(col(rows, "attempts"))
    )
    for r, (s, t) in zip(rows, b.targets("Targets.csv"), strict=True):
        assert s == r["sample"]
        q = np.deg2rad(matrix([r], joints)[0])
        p, pairs, _ = verified(q)
        assert not pairs and abs(norm(t - p) - float(r["error_mm"])) < 1e-8
    for a in attempts:
        group = [
            r for r in trace if (r["sample"], r["start"]) == (a["sample"], a["start"])
        ]
        assert len(group) == int(a["updates"]) + 1 and np.all(
            np.diff(col(group, "error_mm")) < -EPS
        )
        angles = np.deg2rad(matrix(group, joints))
        assert (angles >= b.lo - 1e-12).all() and (angles <= b.hi + 1e-12).all()
    summary = []
    for k in ["neutral_", ""]:
        e = col(rows, k + "error_mm")
        summary.append(
            [
                k or "selected",
                col(rows, k + "hit").sum(),
                e.mean(),
                np.median(e),
                e.max(),
                rows[e.argmax()]["sample"],
            ]
        )
    save(out / "Scores.csv", "method hits mean_mm median_mm maximum_mm worst", summary)
    print(summary)
    print(
        "timing",
        np.percentile(col(rows, "elapsed_ms"), [50, 95]),
        "contacts",
        sum(col(attempts, "contacts_rejected")),
        "clips",
        sum(col(rows, "clipped_proposals")),
        "invalid",
        sum(col(rows, "invalid_states")),
        "FK max",
        max(col(rows, "fk_check_mm")),
    )
    results = []
    for method in ["neutral", "previous"]:
        subset = [r for r in paths if r["method"] == method]
        q = matrix(subset, joints)
        xyz = matrix(subset, "x_mm y_mm z_mm")
        jump = col(subset, "max_jump_deg")
        for r, angles, (s, t) in zip(subset, q, b.targets("Path.csv"), strict=True):
            p, pairs, _ = verified(np.deg2rad(angles))
            assert (
                not pairs
                and r["sample"] == s
                and abs(norm(p - t) - float(r["error_mm"])) < 1e-8
            )
        results.append(
            [
                method,
                sum(col(subset, "hit")),
                max(jump),
                sum(jump > 5),
                np.median(col(subset, "updates")),
                norm(xyz[-1] - xyz[0]),
                max(abs(q[-1] - q[0])),
                max(col(subset, "error_mm")),
                sum(col(subset, "held")),
            ]
        )
    save(
        out / "PathSummary.csv",
        "method hits peak_deg over_5 median_updates return_mm return_max_deg max_error_mm holds",
        results,
    )
    print(results)
    print(
        [
            round(norm([float(r["t" + a + "_m"]) for a in "xyz"]) * 1000, 5)
            for r in read("Geometry.csv")
        ]
    )


if __name__ == "__main__":
    stats()


def figures():
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrowPatch
    from matplotlib.ticker import ScalarFormatter

    blue, teal, gold = "#16334c", "#00796e", "#c04a19"
    plt.rcParams.update(
        {
            "font.size": 11,
            "text.color": blue,
            "axes.labelcolor": blue,
            "axes.titlecolor": blue,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.spines.bottom": False,
            "xtick.color": blue,
            "ytick.color": blue,
            "axes.grid": True,
            "grid.alpha": 0.24,
            "axes.axisbelow": True,
        }
    )

    def finish(fig, name):
        fig.tight_layout(pad=1.3)
        fig.savefig(out / (name + ".png"), dpi=155, bbox_inches="tight")
        plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    p = b.position(b.neutral)
    t = dict(b.targets("Practice.csv"))["P2"]
    for ax in axes:
        ax.set_aspect("equal")
    ax = axes[0]
    ax.set_title("A    First pan correction  /  top view", loc="left", weight="bold")
    pivot = np.array([38.8353, 0])
    ax.plot([0, *[pivot[0]], p[0]], [0, 0, p[1]], "-o", color=blue, lw=3)
    ax.plot([pivot[0], t[0]], [0, t[1]], "--", color=teal, lw=2)
    ax.add_patch(
        FancyArrowPatch(
            (190, 0), (189, -14), arrowstyle="-|>", mutation_scale=15, color=gold, lw=2
        )
    )
    ax.text(100, 22, "+4.98° pan", color=gold)
    ax.text(8, -47, "Shoulder axis")
    ax.text(275, 23, "Current")
    ax.scatter(*t[:2], color=teal, s=70)
    ax.text(300, -68, "P2 target")
    ax.set(
        xlim=(-25, 430), ylim=(-99, 96), xlabel="World X (mm)", ylabel="World Y (mm)"
    )
    ax = axes[1]
    ax.set_title("B    Error vector  /  enlarged", loc="left", weight="bold")
    ax.annotate(
        "",
        xy=t[:2],
        xytext=p[:2],
        arrowprops={"arrowstyle": "->", "color": gold, "lw": 2.8},
    )
    ax.scatter(*p[:2], color=blue, s=70)
    ax.scatter(*t[:2], color=teal, s=70)
    ax.text(357, -5, "Current point")
    ax.text(357, -31, "Target P2")
    ax.text(394, -17, "30.76 mm", color=gold, weight="bold")
    ax.set(xlim=(354, 422), ylim=(-39, 6), xlabel="World X (mm)", ylabel="World Y (mm)")
    finish(fig, "01-Error")
    fig, ax = plt.subplots(figsize=(8.8, 3.6))
    practice = [
        r
        for r in data("PracticeTrace")
        if r["sample"] == "P4" and float(r["damping"]) == 10
    ]
    e = col(practice, "error_mm")
    ax.plot(range(len(e)), e, "o-", color=teal, lw=2.6)
    ax.axhline(1, ls="--", color=gold)
    ax.text(0.05, 4, "1 mm stop", color=gold)
    for i, v in enumerate(e):
        ax.annotate(
            f"{v:.2f}", (i, v), xytext=(0, 10), textcoords="offset points", ha="center"
        )
    ax.set(
        xlabel="Accepted updates",
        ylabel="Remaining error (mm)",
        xticks=range(len(e)),
        ylim=(-4, 90),
    )
    finish(fig, "02-Practice")
    fig, axes = plt.subplots(1, 2, figsize=(11, 5))
    T = matrix(rows, "target_x_mm target_y_mm target_z_mm")
    P = matrix(rows, "actual_x_mm actual_y_mm actual_z_mm")
    worst = col(rows, "error_mm").argmax()
    for j, ax in enumerate(axes, 1):
        ax.set_aspect("equal", adjustable="datalim")
        for a, v in zip(T, P):
            ax.plot([a[0], v[0]], [a[j], v[j]], color=gold, lw=2)
        ax.scatter(
            T[:, 0],
            T[:, j],
            facecolors="none",
            edgecolors=teal,
            s=85,
            lw=1.6,
            label="Requested",
        )
        ax.scatter(P[:, 0], P[:, j], c=blue, s=24, marker="x", label="Verified")
        ax.annotate(
            "#" + rows[worst]["sample"],
            T[worst, [0, j]],
            xytext=(22, 23),
            textcoords="offset points",
            color=gold,
            arrowprops={"arrowstyle": "->", "color": gold},
        )
        ax.set(xlabel="X (mm)", ylabel="YZ"[j - 1] + " (mm)")
        ax.set_title(["Top view", "Side view"][j - 1], loc="left", weight="bold")
        ax.margins(0.17)
    fig.legend(
        *axes[0].get_legend_handles_labels(),
        loc="upper center",
        bbox_to_anchor=(0.5, 1.055),
        ncol=2,
        frameon=False,
    )
    finish(fig, "03-Targets")
    fig, ax = plt.subplots(figsize=(12, 4.8))
    ax.set_yscale("log")
    ax.axhline(10, ls="--", color=gold, label="10 mm acceptance limit")
    x = np.arange(30)
    ax.vlines(x, col(rows, "error_mm"), col(rows, "neutral_error_mm"), color=blue, lw=1)
    ax.scatter(
        x,
        col(rows, "neutral_error_mm"),
        s=82,
        facecolors="none",
        edgecolors=blue,
        label="Neutral only",
    )
    ax.scatter(x, col(rows, "error_mm"), s=22, color=teal, label="Selected")
    ax.set_xticks(x, [r["sample"] for r in rows], rotation=60, ha="right", fontsize=9)
    ax.set(
        ylim=(0.008, 500),
        ylabel="3D error (mm, log scale)",
        xlabel="Entry 07 sample ID",
        yticks=[0.01, 0.1, 1, 10, 100],
    )
    ax.yaxis.set_major_formatter(ScalarFormatter())
    ax.legend(loc="upper right", frameon=False)
    finish(fig, "04-Errors")
    fig, axes = plt.subplots(2, 1, figsize=(10, 5), height_ratios=[1, 2], sharex=True)
    for method, color, marker in [("neutral", blue, "o"), ("previous", teal, "x")]:
        run = [r for r in paths if r["method"] == method]
        for ax in axes:
            ax.plot(
                col(run, "sample"),
                col(run, "max_jump_deg"),
                marker=marker,
                color=color,
                ms=4,
                lw=1.4,
                label=method.capitalize(),
            )
            for r in run:
                if r["held"] == "1":
                    ax.scatter(float(r["sample"]), 0, marker="s", color=gold)
    axes[0].axhline(5, color=gold, ls="--", label="5° review")
    axes[0].set(ylim=(-0.3, 6), ylabel="Jump (°)")
    axes[0].legend(frameon=False, ncol=3, loc="center")
    axes[1].set(
        ylim=(0.96, 1.02),
        xlabel="Path point",
        ylabel="Detail near 1°",
        xticks=range(1, 42, 4),
    )
    finish(fig, "05-Path")


if __name__ == "__main__":
    figures()
if __name__ == "__main__":
    both = []
    for sign in [-1, 1]:
        q = b.neutral.copy()
        q[4] += np.deg2rad(30 * sign)
        both.append(solve_one(b.position(b.neutral), q).record("P1", sign))
    save(
        out / "PracticeBranches.csv",
        "sample roll_offset_sign updates reason best_error_mm contacts_rejected clipped_proposals invalid_states pan_deg lift_deg elbow_deg flex_deg roll_deg",
        both,
    )
