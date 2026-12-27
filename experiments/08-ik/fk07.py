"""Forward kinematics from Synapse 07. Input angles in radians. xyz returns mm."""

import csv

import matplotlib
import numpy as np

matplotlib.use("Agg")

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
        w = csv.writer(f)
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
