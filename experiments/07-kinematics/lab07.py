"""Synapse 07. Run from experiments/07-kinematics. All internal angles in radians, lengths in metres."""

import csv
from datetime import datetime
from pathlib import Path

import matplotlib
import mujoco as mj
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt

names = [
    "shoulder_pan",
    "shoulder_lift",
    "elbow_flex",
    "wrist_flex",
    "wrist_roll",
    "gripper",
]


def read(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def save(path, header, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header.split() if isinstance(header, str) else header)
        w.writerows(rows)


def planar(a, b):
    a, b = np.deg2rad([a, b])
    return np.array(
        [100 * np.cos(a) + 80 * np.cos(a + b), 100 * np.sin(a) + 80 * np.sin(a + b)]
    )


def transform(R, t):
    T = np.eye(4)
    T[:3, :3] = R
    T[:3, 3] = t
    return T


def rot_z(q):
    c, s = np.cos(q), np.sin(q)
    return transform([[c, -s, 0], [s, c, 0], [0, 0, 1]], np.zeros(3))


geometry = read("Geometry.csv")
chain = []
for row in geometry:
    R = np.array([float(row[f"r{i}{j}"]) for i in range(3) for j in range(3)]).reshape(
        3, 3
    )
    t = [float(row["t" + a + "_m"]) for a in "xyz"]
    chain.append((transform(R, t), names.index(row["joint"]) if row["joint"] else None))


def fk(q_rad, origins=None):
    T = np.eye(4)
    for fixed, index in chain:
        T = T @ fixed
        if index is not None:
            T = T @ rot_z(q_rad[index])
        if origins is not None:
            origins.append(T[:3, 3].copy() * 1000)
    R = T[:3, :3]
    if not (
        np.isfinite(T).all()
        and np.max(abs(R.T @ R - np.eye(3))) < 1e-8
        and abs(np.linalg.det(R) - 1) < 1e-8
    ):
        raise ValueError("Invalid transform")
    return T


def xyz(q):
    return fk(q)[:3, 3] * 1000


def predict(out):
    planar_rows = [
        [a, b, *planar(a, b)] for a, b in [(0, 0), (90, 0), (0, 90), (30, -60)]
    ]
    np.testing.assert_allclose(
        np.array(planar_rows)[:, 2:],
        [[180, 0], [0, 180], [100, 80], [90 * np.sqrt(3), 10]],
        atol=1e-10,
    )
    save(out / "Planar.csv", "a_deg b_deg x_mm y_mm", planar_rows)
    np.testing.assert_allclose(
        rot_z(np.pi / 2) @ [1, 0, 0, 1], [0, 1, 0, 1], atol=1e-12
    )
    zero = xyz(np.zeros(6))
    np.testing.assert_allclose(zero, [391.362, -0.979, 246.345], atol=0.00051, rtol=0)
    cases = {}
    for file, n in [("Checks.csv", 12), ("Replay.csv", 6)]:
        rows = read(file)
        assert len(rows) == n
        for r in rows:
            q = np.deg2rad([float(r[k + "_deg"]) for k in names])
            cases[r["case"]] = (q, xyz(q))
    assert len(cases) == 18
    save(
        out / "Predicted.csv",
        "case fk_x_mm fk_y_mm fk_z_mm",
        [[k, *p] for k, (q, p) in cases.items()],
    )
    compare = []
    for i in range(5):
        for a in [-15, 15]:
            p = xyz(np.eye(6)[i] * np.deg2rad(a))
            compare.append(
                [names[i], a, np.linalg.norm(p[:2]) - np.linalg.norm(zero[:2])]
            )
    save(out / "Radius-test.csv", "joint angle_deg radius_change_mm", compare)
    return cases


def reference(q_rad, m, d):
    mj.mj_resetData(m, d)
    for name, angle in zip(names, q_rad, strict=True):
        d.joint(name).qpos[0] = angle
    mj.mj_forward(m, d)
    site = d.site("gripperframe")
    pairs = "|".join(f"{c.geom1}:{c.geom2}" for c in d.contact)
    return 1000 * site.xpos.copy(), int(d.ncon), pairs, site.xmat.copy().reshape(3, 3)


def experiment():
    out = Path("runs") / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    out.mkdir(parents=True)
    print(out)
    cases = predict(out)
    saved = {
        r["case"]: np.array([float(r[a + "_mm"]) for a in "xyz"])
        for r in read("Reference.csv")
    }
    m = mj.MjModel.from_xml_path(
        "../06-simulation/menagerie/robotstudio_so101/scene.xml"
    )
    d = mj.MjData(m)
    assert m.nq == m.njnt == 6 and [m.joint(i).name for i in range(6)] == names
    np.testing.assert_allclose(m.jnt_axis, [[0, 0, 1]] * 6)
    np.testing.assert_allclose(m.jnt_pos, 0)
    np.testing.assert_allclose(m.qpos0, 0)
    for row, (T, _) in zip(geometry, chain, strict=True):
        obj = (
            m.site(row["frame"])
            if row["frame"] == "gripperframe"
            else m.body(row["frame"])
        )
        mat = np.empty(9)
        mj.mju_quat2Mat(mat, obj.quat)
        np.testing.assert_allclose(T, transform(mat.reshape(3, 3), obj.pos), atol=1e-12)
    validation = []
    for k, (q, p) in cases.items():
        if k in saved:
            ref, n, note = saved[k], "", "Entry 06"
        else:
            ref, n, note, R = reference(q, m, d)
            np.testing.assert_allclose(fk(q)[:3, :3], R, atol=1e-8, rtol=0)
        validation.append([k, *p, *ref, np.linalg.norm(p - ref), n, note])
    save(
        out / "Validation.csv",
        Path("Validation-template.csv").read_text().strip().split(","),
        validation,
    )
    scores = []
    for label, rows in [("static", validation[:12]), ("replay", validation[12:])]:
        e = np.array([r[7] for r in rows])
        scores.append(
            [label, len(e), sum(e <= 0.1), e.mean(), e.max(), rows[e.argmax()][0]]
        )
    save(out / "Scores.csv", "set total passed mean_mm max_mm worst", scores)
    if any(r[1] != r[2] for r in scores):
        raise ValueError("Validation failed. Workspace withheld.")
    pc = xyz(np.deg2rad([0, 15, 0, 0, 0, 0]))
    commands = []
    for k in ["lift_peak", "lift_end"]:
        delta = pc - saved[k]
        commands.append(
            [k, *saved[k], *cases[k][1], *pc, *delta, np.linalg.norm(delta)]
        )
    save(
        out / "Command.csv",
        "case ref_x_mm ref_y_mm ref_z_mm measured_x_mm measured_y_mm measured_z_mm command_x_mm command_y_mm command_z_mm dx_mm dy_mm dz_mm error_mm",
        commands,
    )
    limits = read("Limits.csv")
    assert [r["joint"] for r in limits] == names
    lo, hi = np.array([[float(r["min_rad"]), float(r["max_rad"])] for r in limits]).T
    np.testing.assert_allclose(m.jnt_range, np.c_[lo, hi], atol=1e-12, rtol=0)
    Q = np.c_[
        np.random.default_rng(7).uniform(0.9 * lo[:5], 0.9 * hi[:5], size=(3000, 5)),
        np.zeros(3000),
    ]
    if not (np.isfinite(Q).all() and (Q >= lo).all() and (Q <= hi).all()):
        raise ValueError("Invalid sample")
    rows = []
    errors = []
    for i, q in enumerate(Q, 1):
        T = fk(q)
        p = T[:3, 3] * 1000
        ref, n, pairs, R = reference(q, m, d)
        errors.append([i, np.linalg.norm(p - ref), np.max(abs(R - T[:3, :3]))])
        rows.append([i, *np.rad2deg(q), *p, n, pairs, int(n == 0)])
    header = Path("Workspace-template.csv").read_text().strip().split(",")
    save(out / "Workspace.csv", header, rows)
    save(
        out / "Crosscheck.csv",
        "sample position_error_mm max_rotation_element_error",
        errors,
    )
    assert np.max(np.array(errors)[:, 1:]) < 1e-8
    save(
        out / "Geoms.csv",
        "id body geom",
        [[i, m.body(m.geom_bodyid[i]).name, m.geom(i).name] for i in range(m.ngeom)],
    )
    stats = []
    for N in [500, 3000]:
        included = [r for r in rows[:N] if r[-1]]
        P = np.array([r[7:10] for r in included])
        radius = np.linalg.norm(P[:, :2], axis=1)
        extreme = included[radius.argmax()]
        stats.append(
            [N, len(P), N - len(P), *P.min(0), *P.max(0), radius.max(), *extreme[:10]]
        )
    save(
        out / "Bounds.csv",
        "drawn included excluded xmin ymin zmin xmax ymax zmax radius_mm sample "
        + " ".join(header[1:10]),
        stats,
    )
    chosen = [included[i] for i in np.linspace(0, len(included) - 1, 30, dtype=int)]
    save(out / "Candidates.csv", header, chosen)
    save(
        out / "Targets.csv",
        ["sample", *header[7:10]],
        [[r[0], *r[7:10]] for r in chosen],
    )
    verify(out)
    return out


def verify(out):
    val = read(out / "Validation.csv")
    ws = read(out / "Workspace.csv")
    assert len(val) == 18 and sum(r["contacts"] != "" for r in val) == 12
    assert len(read(out / "Command.csv")) == 2 and len(ws) == 3000
    assert all(
        int(r["included"]) == int(int(r["contacts"]) == 0)
        and int(r["contacts"]) == len(list(filter(None, r["pairs"].split("|"))))
        for r in ws
    )
    assert all(np.isfinite(float(r[k])) for r in ws for k in list(r)[1:10])
    chosen = read(out / "Candidates.csv")
    assert len(chosen) == len({r["sample"] for r in chosen}) == 30
    assert all(r["included"] == "1" and ws[int(r["sample"]) - 1] == r for r in chosen)
    for b in read(out / "Bounds.csv"):
        assert int(b["included"]) + int(b["excluded"]) == int(b["drawn"])
        assert sum(int(r["included"]) for r in ws[: int(b["drawn"])]) == int(
            b["included"]
        )
    print("CSV verification passed")


def figures(out):
    teal, navy, rust, purple = "#007d73", "#18354d", "#c45420", "#6338ae"
    plt.rcParams.update(
        {
            "font.size": 11,
            "text.color": navy,
            "axes.labelcolor": navy,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.spines.bottom": False,
            "axes.axisbelow": True,
            "grid.alpha": 0.24,
            "xtick.color": navy,
            "ytick.color": navy,
        }
    )

    def finish(fig, name):
        fig.savefig(out / (name + ".png"), dpi=170, bbox_inches="tight", pad_inches=0.2)
        plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), layout="constrained")

    def diagram(ax, pts, title, labels):
        ax.axis("off")
        ax.set_aspect("equal")
        ax.set_title(title, loc="left", weight="bold", pad=15)
        ax.plot(*pts.T, color=navy, lw=6, zorder=1)
        ax.scatter(*pts.T, color=teal, s=95, ec="white", zorder=3)
        ax.scatter(*pts[-1], color=rust, s=115, ec="white", zorder=4)
        for p, (s, x, y) in zip(pts, labels):
            ax.annotate(
                s,
                p,
                xytext=(x, y),
                textcoords="offset points",
                ha="center",
                fontsize=10,
            )

    a, b = axes
    diagram(
        a,
        np.array([[0, 0], [50 * np.sqrt(3), 50], planar(30, -60)]),
        "A    Two links  /  XY plane",
        [("Base", 0, -20), ("Elbow  −60°", 0, 15), ("(155.88, 10)", 0, -43)],
    )
    a.set(xlim=(-15, 185), ylim=(-26, 80))
    a.plot([0, 156, 156], [0, 0, 10], ls=":", color=teal)
    a.text(24, 30, "100 mm", rotation=30)
    a.text(113, 42, "80 mm", rotation=-30)
    a.text(42, 6, "+30°")
    a.text(115, 14, "−30°")
    a.plot([87, 132], [50, 50], ls=":", color=teal)
    origins = []
    fk(np.zeros(6), origins)
    pts = np.array(origins)[:, [0, 2]]
    diagram(
        b,
        pts,
        "B    SO-101 at zero  /  XZ projection",
        [
            ("World origin", 16, -22),
            ("Pan", 30, -4),
            ("Lift", 27, -5),
            ("Elbow", 0, 14),
            ("Wrist flex", -6, -24),
            ("Roll", 0, 15),
            ("gripperframe", 0, -23),
        ],
    )
    b.set(xlim=(-40, 455), ylim=(-55, 320))
    b.text(195, 35, "+Y points into the page", fontsize=10)
    for ax, l, v in [(a, 67, "Y"), (b, 270, "Z")]:
        for p, name in [((l * 0.76, 0), "X"), ((0, l), v)]:
            ax.annotate(
                "", xy=p, xytext=(0, 0), arrowprops={"arrowstyle": "->", "color": teal}
            )
            ax.annotate(
                "+" + name, p, xytext=(3, 3), textcoords="offset points", color=teal
            )
    finish(fig, "01-Geometry")
    command = read(out / "Command.csv")
    fig, ax = plt.subplots(figsize=(9, 4.4))
    for key, marker, size, col, fill, lab in [
        ("ref", "o", 170, navy, "white", "Recorded"),
        ("measured", "o", 35, teal, teal, "FK from measured angles"),
        ("command", "D", 65, rust, rust, "FK from command"),
    ]:
        z = [float(r[key + "_z_mm"]) for r in command]
        ax.scatter(
            [0, 1],
            z,
            marker=marker,
            s=size,
            edgecolor=col,
            facecolor=fill,
            lw=2,
            label=lab,
            zorder=4 if key == "measured" else 3,
        )
    ax.set(
        xlim=(-0.45, 1.5),
        ylim=(117, 166),
        ylabel="Tool height Z (mm)",
        xticks=[0, 1],
        xticklabels=["Peak  ·  0.155 s", "End  ·  2.000 s"],
    )
    ax.grid(axis="y")
    ax.legend(loc="lower right", frameon=False)
    for i, r in enumerate(command):
        for key, offset, col in [("ref", -23, teal), ("command", 14, rust)]:
            h = float(r[key + "_z_mm"])
            ax.annotate(
                f"{h:.3f}" + ("  recorded = measured FK" if key == "ref" else ""),
                (i, h),
                xytext=(0, offset),
                textcoords="offset points",
                ha="center",
                color=col,
                fontsize=10,
            )
        ax.plot(
            [i, i], [float(r["ref_z_mm"]), float(r["command_z_mm"])], ls=":", color=navy
        )
    ax.text(0.035, 140, "+34.56 mm", weight="bold")
    finish(fig, "02-Overshoot")
    ws = read(out / "Workspace.csv")
    P = np.array([[float(r[k + "_mm"]) for k in "xyz"] for r in ws])
    good = np.array([r["included"] == "1" for r in ws])
    near = read(out / "Validation.csv")[12]
    neutral = np.array([float(near["fk_" + k + "_mm"]) for k in "xyz"])
    extreme = int(read(out / "Bounds.csv")[-1]["sample"]) - 1
    fig, axes = plt.subplots(1, 2, figsize=(12, 7))
    for idx, ax in enumerate(axes, 1):
        ax.set_aspect("equal")
        ax.grid()
        ax.set(
            xlim=(-430, 570),
            ylim=((-520, 520) if idx == 1 else (-410, 630)),
            xlabel="X (mm)",
            ylabel="YZ"[idx - 1] + " (mm)",
        )
        ax.set_title(["Top view", "Side view"][idx - 1], weight="bold", loc="left")
        for mask, col, name in [
            (~good, rust, "Reported contact"),
            (good, teal, "No reported contact"),
        ]:
            ax.scatter(
                P[mask, 0],
                P[mask, idx],
                s=7,
                c=col,
                alpha=0.4,
                linewidths=0,
                label=name,
            )
        if idx == 2:
            ax.axhline(0, color=navy, lw=1)
            ax.text(-410, 12, "Floor")
        for p, mark, c, label in [
            (np.zeros(3), "P", navy, "Origin"),
            (neutral, "D", navy, "Settled neutral"),
            (P[extreme], "*", purple, "Farthest radius"),
        ]:
            ax.scatter(
                p[0], p[idx], marker=mark, c=c, ec="white", s=145, zorder=5, label=label
            )
        ax.annotate(
            "#" + str(extreme + 1),
            P[extreme, [0, idx]],
            xytext=((-15, 60) if idx == 1 else (-2, -62)),
            textcoords="offset points",
            ha="center",
            color=purple,
            weight="bold",
            arrowprops={"arrowstyle": "->", "color": purple},
        )
    fig.legend(
        *axes[0].get_legend_handles_labels(), loc="lower center", ncol=5, frameon=False
    )
    fig.tight_layout(rect=(0, 0.065, 1, 1))
    finish(fig, "03-Workspace")


if __name__ == "__main__":
    run = experiment()
    figures(run)
