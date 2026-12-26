"""Synapse 06. Run from this directory with the isolated Python interpreter."""

import csv
from datetime import datetime
from pathlib import Path

import mujoco as mj
import numpy as np

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "menagerie" / "robotstudio_so101"


def load(scene="scene"):
    m = mj.MjModel.from_xml_path(str(MODEL / f"{scene}.xml"))
    d = mj.MjData(m)
    mj.mj_forward(m, d)
    return m, d


def save(path, keys, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(keys.split())
        w.writerows(rows)


def contacts(m, d):
    def name(i):
        return f"{i}.{m.geom(i).name or m.body(m.geom_bodyid[i]).name}"

    return "|".join(name(c.geom1) + "/" + name(c.geom2) for c in d.contact)


def tool(d):
    s = d.site("gripperframe")
    return s.xpos.copy() * 1000, s.xmat.copy().reshape(3, 3)


def gap(d):
    return 1000 * np.linalg.norm(
        d.geom("fixed_jaw_box3").xpos - d.geom("moving_jaw_box3").xpos
    )


def run():
    output = ROOT / "runs" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    (output / "data").mkdir(parents=True)
    print("Saving to", output)
    m, d = load()
    names = [m.actuator(i).name for i in range(m.nu)]
    assert m.njnt == m.nu == 6 and m.opt.timestep == 0.005
    print(
        "SO-101 |",
        m.njnt,
        "hinges |",
        m.nu,
        "actuators |",
        m.opt.timestep,
        "s | gravity",
        m.opt.gravity,
    )
    print("Initial gripperframe (mm)", tool(d)[0].round(4))
    inventory = []
    for i, n in enumerate(names):
        assert m.actuator_trnid[i, 0] == i and m.joint(i).name == n
        print(f"{n:15}", m.jnt_range[i], m.actuator_ctrlrange[i])
    sweep = []
    gravity = []
    extra = []
    reps = []
    trials = [
        (str(i + 1), j, a, -9.81)
        for i, (j, a) in enumerate(
            [(j, a) for j in range(5) for a in (-15, 15)]
            + [(5, a) for a in (0, 20, 40, 60)]
        )
    ]
    trials.extend([("R1", 2, 15, -9.81), ("R2", 2, 15, -9.81)])
    trials.extend(
        (f"G{i + 1}", 1, a, g)
        for i, (a, g) in enumerate((a, g) for a in (-15, 0, 15) for g in (-9.81, 0))
    )
    for tid, j, a, g in trials:
        m.opt.gravity[:] = [0, 0, g]
        mj.mj_resetData(m, d)
        d.ctrl[:] = 0
        mj.mj_step(m, d, nstep=200)
        mj.mj_forward(m, d)
        p0, r0 = tool(d)
        q0 = np.rad2deg(d.qpos)
        if tid == "1":
            print("Settled reference (mm)", p0.round(4))
        u = np.zeros(6)
        u[j] = np.deg2rad(a)
        for limits in (m.jnt_range, m.actuator_ctrlrange):
            assert np.all((limits[:, 0] <= u) & (u <= limits[:, 1]))
        d.ctrl[:] = u
        rows = []
        speeds = []
        angles = []
        count = 0
        for k in range(401):
            if k:
                mj.mj_step(m, d)
            mj.mj_forward(m, d)
            p, r = tool(d)
            q = np.rad2deg(d.qpos)
            v = np.rad2deg(d.qvel)
            assert (
                np.isfinite(np.r_[q, v, p, r.ravel()]).all()
                and not d.warning.number.any()
            )
            err = abs(a - q[j])
            count = max(count, d.ncon)
            rows.append(
                [
                    tid,
                    d.time,
                    k * 0.005,
                    names[j],
                    a,
                    q[j],
                    err,
                    v[j],
                    *q,
                    *v,
                    *p,
                    *r.ravel(),
                    gap(d),
                    d.ncon,
                    contacts(m, d),
                ]
            )
            speeds.append(abs(v))
            angles.append(q[j])
        cols = (
            " ".join(n + "_deg" for n in names)
            + " "
            + " ".join(n + "_deg_s" for n in names)
        )
        save(
            output / f"data/{tid}.csv",
            "trial_id sim_s since_command_s actuator command_deg measured_deg error_deg speed_deg_s "
            + cols
            + " x_mm y_mm z_mm r00 r01 r02 r10 r11 r12 r20 r21 r22 box3_center_distance_mm contacts pairs",
            rows,
        )
        peak = np.max(speeds[-50:], axis=0)
        delta = p - p0
        dist = np.linalg.norm(delta)
        rot = np.rad2deg(np.arccos(np.clip((np.trace(r @ r0.T) - 1) / 2, -1, 1)))
        outside = np.where(abs(np.array(angles) - a) > 2)[0]
        settle = (
            (outside[-1] + 1) * 0.005
            if len(outside) and outside[-1] < 400
            else (0 if not len(outside) else "")
        )
        over = max(0, max(np.sign(a - q0[j]) * (np.array(angles) - a)))
        extra.append(
            [
                tid,
                rot,
                gap(d),
                settle,
                over,
                max(peak),
                max(abs(np.delete(q - q0, j))),
                *delta,
            ]
        )
        if tid.startswith("G"):
            gravity.append([tid, a, g, q[j], err, p[2], count, peak[j], contacts(m, d)])
        else:
            rec = [
                tid,
                names[j],
                a,
                u[j],
                q[j],
                err,
                *p0,
                *p,
                dist,
                peak[j],
                count,
                contacts(m, d),
            ]
            (reps if tid.startswith("R") else sweep).append(rec)
            if tid.isdigit() and a in (15, 60):
                assert (q[j] - q0[j]) > 1
                inventory.append(
                    [
                        names[j],
                        *m.jnt_range[j],
                        *m.actuator_ctrlrange[j],
                        [
                            "pan",
                            "lift axis",
                            "bend elbow",
                            "flex wrist",
                            "axial roll",
                            "open jaw",
                        ][j],
                        f"{a} deg gives XYZ change {delta.round(4)} mm on {m.body(m.jnt_bodyid[j]).name} chain",
                    ]
                )
        print(
            tid,
            *np.round(
                [q[j], err, dist, p[2], rot, gap(d), max(peak), count, *delta], 5
            ),
        )
    m.opt.gravity[:] = [0, 0, -9.81]
    assert len(inventory) == 6
    for file, records in [
        ("Inventory", inventory),
        ("Gravity", gravity),
        ("Sweep", sweep),
        ("Repeats", reps),
    ]:
        header = (
            Path(ROOT, "templates", ("Sweep" if file == "Repeats" else file) + ".csv")
            .read_text()
            .splitlines()[0]
        )
        save(output / (file + ".csv"), header.replace(",", " "), records)
    save(
        output / "Metrics.csv",
        "trial rotation_deg jaw_proxy_mm settle_2deg_s overshoot_deg max_final_speed_all_deg_s max_other_change_deg dx_mm dy_mm dz_mm",
        extra,
    )
    assert all(r[4:] == sweep[5][4:] for r in reps)
    m, d = load("scene_box")
    box = []
    for k in range(401):
        if k:
            mj.mj_step(m, d)
        mj.mj_forward(m, d)
        box.append([d.time, *d.body("box").xpos * 1000, d.ncon, contacts(m, d)])
    save(output / "Box.csv", "time_s x_mm y_mm z_mm contacts pairs", box)
    print("Box nq,nv", m.nq, m.nv, box[-1])


if __name__ == "__main__":
    run()
