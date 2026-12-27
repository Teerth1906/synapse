"""Position-only SO-101 inverse kinematics. Never step physics or command motors."""

import csv
import json
import shutil
from dataclasses import dataclass, field
from time import perf_counter

import bench as b
import numpy as np
from fk07 import save

norm = np.linalg.norm
H = 1e-4
LAMBDA = 10.0
CAP = np.deg2rad(5)
SCALES = (1, 0.5, 0.25, 0.125)
LIMIT = 100
GOAL = 1.0
PASS = 10.0
EPS = 1e-6


def export(out, name, rows):
    with open("templates/" + name + ".csv") as f:
        header = next(csv.reader(f))
    assert all(len(r) == len(header) for r in rows)
    save(out / (name + ".csv"), header, rows)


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


def practice(out):
    q = b.neutral.copy()
    J = jacobian(q)
    export(out, "Jacobian", [[s, *r] for s, r in zip("XYZ", J)])
    linear = []
    for deg in [0.1, 10]:
        delta = np.zeros(5)
        delta[0] = np.deg2rad(deg)
        pred = J @ delta
        real = b.position(q + delta) - b.position(q)
        linear.append([deg, *pred, *real, norm(pred - real)])
    export(out, "Linearization", linear)
    assert linear[0][-1] < 0.01
    rows = []
    trace = []
    for lam in [LAMBDA, 20.0]:
        for s, t in b.targets("Practice.csv"):
            a = solve_one(t, q, lam)
            rows.append([s, lam, a.steps, a.reason, a.error])
            trace.extend([[s, lam, *r] for r in a.trace])
    save(out / "Practice.csv", "sample damping updates reason error_mm", rows)
    save(
        out / "PracticeTrace.csv",
        "sample damping update error_mm contacts pan_deg lift_deg elbow_deg flex_deg roll_deg",
        trace,
    )
    assert np.array_equal(q, b.neutral)


def freeze(out):
    starts = [b.neutral.copy()]
    for q in np.random.default_rng(8).uniform(0.8 * b.lo, 0.8 * b.hi, size=(100, 5)):
        if not b.inspect_pose(q)[1]:
            starts.append(q.copy())
            if len(starts) == 5:
                break
    assert len(starts) == 5
    export(out, "Starts", [[i, *np.rad2deg(q)] for i, q in enumerate(starts, 1)])
    settings = {
        "h_rad": H,
        "damping_mm_rad": LAMBDA,
        "stop_mm": GOAL,
        "score_mm": PASS,
        "cap_deg": float(np.rad2deg(CAP)),
        "multipliers": SCALES,
        "max_updates": LIMIT,
        "improvement_mm": EPS,
        "seed": 8,
        "range_factor": 0.8,
        "pool": 100,
        "jaw_rad": 0,
    }
    (out / "Parameters.json").write_text(json.dumps(settings, indent=2))
    shutil.copy(__file__, out / "FrozenSolver.py")
    return starts


def verified(q):
    if not b.valid(q):
        raise ValueError("Invalid output")
    p, pairs = b.inspect_pose(q)
    gap = norm(p - b.position(q))
    if not gap <= 0.1:
        raise ValueError("FK geometry disagreement")
    return p, pairs, gap


def score(out, starts):
    rows = []
    attempts = []
    trace = []
    for s, t in b.targets("Targets.csv"):
        begin = perf_counter()
        runs = []
        for q in starts:
            a = solve_one(t, q)
            runs.append(a)
            if a.error <= GOAL:
                break
        i = min(range(len(runs)), key=lambda j: runs[j].error)
        best = runs[i]
        hold = best.q is None
        q = starts[0] if hold else best.q
        p, pairs, gap = verified(q)
        err = norm(p - t)
        hit = int(not hold and not pairs and err <= PASS)
        elapsed = (perf_counter() - begin) * 1000
        for j, a in enumerate(runs, 1):
            attempts.append(a.record(s, j))
            trace.extend([[s, j, *r] for r in a.trace])
        first = runs[0]
        rows.append(
            [
                s,
                *t,
                *p,
                first.error,
                int(first.error <= PASS),
                err,
                hit,
                i + 1,
                "hold" if hold else best.reason,
                len(runs),
                sum(a.steps for a in runs),
                elapsed,
                len(pairs),
                sum(a.invalid for a in runs),
                sum(a.clipped for a in runs),
                gap,
                *np.rad2deg(q),
            ]
        )
    export(out, "Results", rows)
    export(out, "Attempts", attempts)
    export(out, "Trace", trace)


def outside(out):
    bound = b.reach_bound()
    rows = []
    for s, t in b.targets("Outside.csv"):
        previous = b.neutral.copy()
        if norm(t) > bound:
            q = previous.copy()
            status = "outside_bound"
        else:
            raise ValueError("Outside fixture falls inside the bound")
        rows.append(
            [
                s,
                norm(t),
                bound,
                status,
                0,
                *verified(q)[0],
                max(abs(np.rad2deg(q - previous))),
            ]
        )
    export(out, "Outside", rows)


def path(out):
    rows = []
    for method in ("neutral", "previous"):
        last = b.neutral.copy()
        for s, t in b.targets("Path.csv"):
            a = solve_one(t, last if method == "previous" else b.neutral)
            hit = False
            if a.q is not None and b.valid(a.q):
                p, pairs, _ = verified(a.q)
                hit = not pairs and norm(t - p) <= PASS
            q = a.q if hit else last
            p = verified(q)[0]
            rows.append(
                [
                    method,
                    s,
                    ("" if hit else "hold_") + a.reason,
                    int(hit),
                    int(not hit),
                    norm(t - p),
                    a.steps,
                    max(abs(np.rad2deg(q - last))),
                    *p,
                    *np.rad2deg(q),
                ]
            )
            last = q.copy()
    export(out, "Continuity", rows)


if __name__ == "__main__":
    out = b.new_run()
    print(out, flush=True)
    practice(out)
    starts = freeze(out)
    score(out, starts)
    outside(out)
    path(out)
