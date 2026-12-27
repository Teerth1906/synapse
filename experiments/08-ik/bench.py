"""Entry 08 bench utilities. No inverse solver. Run from the Entry-08 folder."""

from datetime import datetime
from pathlib import Path

import mujoco as mj
import numpy as np
from fk07 import names, read, xyz

limits = read("Limits.csv")
assert [r["joint"] for r in limits] == names
lo, hi = np.array([[float(r[k]) for r in limits[:5]] for k in ("min_rad", "max_rad")])
neutral = np.deg2rad([float(read("Neutral.csv")[0][n + "_deg"]) for n in names[:5]])
model = mj.MjModel.from_xml_path(
    "../06-simulation/menagerie/robotstudio_so101/scene.xml"
)
data = mj.MjData(model)


def new_run():
    path = Path("runs") / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    path.mkdir(parents=True)
    return path


def targets(filename):
    for row in read(filename):
        yield row["sample"], np.array([float(row[a + "_mm"]) for a in "xyz"])


def valid(q):
    q = np.asarray(q)
    return bool(
        q.shape == (5,) and np.isfinite(q).all() and (lo <= q).all() and (q <= hi).all()
    )


def position(q):
    """Analytic FK, five angles in radians to three world coordinates in mm."""
    if not valid(q):
        raise ValueError("Expected five finite angles inside the joint limits")
    return xyz(np.r_[q, 0.0])


def inspect_pose(q):
    """Static verification only. Returns model XYZ in mm and contact geometry ID pairs."""
    if not valid(q):
        raise ValueError("Invalid joint vector")
    mj.mj_resetData(model, data)
    for name, angle in zip(names, np.r_[q, 0.0], strict=True):
        data.joint(name).qpos[0] = angle
    mj.mj_forward(model, data)
    pairs = [(int(c.geom1), int(c.geom2)) for c in data.contact]
    return 1000 * data.site("gripperframe").xpos.copy(), pairs


def reach_bound():
    """World-origin upper bound from sum of fixed translations, in mm."""
    return 1000 * sum(
        np.linalg.norm([float(r["t" + a + "_m"]) for a in "xyz"])
        for r in read("Geometry.csv")
    )


if __name__ == "__main__":
    assert valid(neutral)
    assert np.allclose(model.jnt_range[:5], np.column_stack([lo, hi]))
    p, pairs = inspect_pose(neutral)
    assert not pairs and np.linalg.norm(p - position(neutral)) < 1e-6
    for file, count in [
        ("Targets.csv", 30),
        ("Practice.csv", 4),
        ("Outside.csv", 3),
        ("Path.csv", 41),
    ]:
        rows = list(targets(file))
        assert len(rows) == count == len({k for k, p in rows})
        assert all(np.isfinite(p).all() for k, p in rows)
        print(file, count)
    assert all(
        np.linalg.norm(p) > reach_bound() + 10 for _, p in targets("Outside.csv")
    )
    print("Neutral XYZ (mm)", p.round(3))
    print("Radius upper bound (mm)", round(reach_bound(), 3))
    print("Inputs ready. No inverse solutions computed.")
