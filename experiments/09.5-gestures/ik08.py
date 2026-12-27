"""Position-only SO-101 inverse kinematics. Never step physics or command motors."""

from dataclasses import dataclass, field

import bench as b
import numpy as np

norm = np.linalg.norm
H = 1e-4
LAMBDA = 10.0
CAP = np.deg2rad(5)
SCALES = (1, 0.5, 0.25, 0.125)
LIMIT = 100
GOAL = 1.0
PASS = 10.0
EPS = 1e-6


def jacobian(q, h=H):
    q = np.asarray(q, float)
    if not b.valid(q) or not np.isfinite(h) or h <= 0:
        raise ValueError("Invalid finite difference")
    J = np.empty((3, 5))
    for j in range(5):
        p, m = q.copy(), q.copy()
        p[j] = min(q[j] + h, b.hi[j])
        m[j] = max(q[j] - h, b.lo[j])
        J[:, j] = (b.position(p) - b.position(m)) / (p[j] - m[j])
    return J


@dataclass
class Attempt:
    q: object = None
    error: float = np.inf
    reason: str = "iteration_limit"
    clipped: int = 0
    invalid: int = 0
    contacts: int = 0
    trace: list = field(default_factory=list)

    @property
    def steps(self):
        return max(0, len(self.trace) - 1)

    def record(self, s, i):
        return [
            s,
            i,
            self.steps,
            self.reason,
            self.error,
            self.contacts,
            self.clipped,
            self.invalid,
            *(np.rad2deg(self.q) if self.q is not None else [""] * 5),
        ]


def solve_one(target, start, damping=LAMBDA):
    a = Attempt()
    t = np.asarray(target, float)
    q = np.array(start, dtype=float, copy=True)
    if t.shape != (3,) or not np.isfinite(t).all():
        a.reason = "invalid_target"
        return a
    if not b.valid(q):
        a.reason = "invalid_start"
        a.invalid = 1
        return a
    for k in range(LIMIT + 1):
        e = t - b.position(q)
        dist = norm(e)
        point, pairs = b.inspect_pose(q)
        verified = norm(t - point)
        if not np.isfinite([dist, verified]).all():
            a.reason = "nonfinite"
            break
        a.trace.append([k, dist, len(pairs), *np.rad2deg(q)])
        if pairs:
            a.contacts += 1
        elif verified < a.error:
            a.q, a.error = q.copy(), verified
        if dist <= GOAL:
            a.reason = "contact" if pairs else "tolerance"
            break
        if k == LIMIT:
            break
        J = jacobian(q)
        try:
            dq = J.T @ np.linalg.solve(J @ J.T + damping**2 * np.eye(3), e)
        except np.linalg.LinAlgError:
            a.reason = "linear_solve_failed"
            break
        peak = np.max(abs(dq))
        if not np.isfinite(peak):
            a.reason = "nonfinite"
            break
        if peak > CAP:
            dq *= CAP / peak
        for scale in SCALES:
            raw = q + scale * dq
            proposal = np.clip(raw, b.lo, b.hi)
            a.clipped += int(np.any(proposal != raw))
            if not b.valid(proposal):
                a.invalid += 1
                a.reason = "invalid_proposal"
                return a
            if norm(t - b.position(proposal)) < dist - EPS:
                q = proposal
                break
        else:
            a.reason = "stalled"
            break
    return a
