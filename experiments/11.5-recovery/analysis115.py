from lab115 import *
from collections import defaultdict
import math

W, O, X, B, U = "WAIT_OPEN OPEN CLOSED BLOCKED UNKNOWN".split()


def num(v):
    return float(v) if v not in ("", None) else math.nan


class Gate:
    def __init__(self):
        self.last = None
        self.reset("startup")

    def reset(self, source):
        self.source = source
        self.ready = False
        self.label = None
        self.count = 0
        self.first = None

    def step(self, t, g, a=0, valid=True, normal=True, gap=0, age=0):
        dt = 0 if self.last is None else t - self.last
        fault = next(
            (
                k
                for k, v in [
                    ("geometry", not valid),
                    ("normal", not normal),
                    ("missing", not all(map(math.isfinite, (t, g, a, gap, age)))),
                    ("clock", self.last is not None and dt <= 0),
                    ("gap", dt > 0.150000001 or gap > 150 or gap < 0),
                    ("age", age > 150 or age < 0),
                ]
                if v
            ),
            None,
        )
        self.last = t if math.isfinite(t) else None
        if fault:
            self.reset("invalid")
            self.reason = fault
            return U
        if a > 30:
            self.reset("angle")
            self.reason = "angle"
            return B
        if not self.ready:
            if g < 35:
                self.first = None
                self.count = 0
                self.reason = "below open"
                return W
            if self.first is None or dt > 0.075000001:
                self.first = t
                self.count = 0
            self.count += 1
            if self.count < 3 or t - self.first < 0.099999999:
                self.reason = "qualifying"
                return W
            self.ready = True
            self.label = O
            self.reason = "qualified"
            return O
        self.first = None
        self.count = 0
        self.reason = "threshold" if g <= 20 or g >= 35 else "retain"
        if g <= 20:
            self.label = X
        elif g >= 35:
            self.label = O
        return self.label


def write(path, cols, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def tests():
    rows = []

    def run(seq):
        c = Gate()
        s = [c.step(t / 1000, *args) for t, *args in seq]
        return s, c.count

    def check(k, seq, expected, count=None):
        s, n = run(seq)
        ok = s[-len(expected) :] == expected and (count is None or n == count)
        rows.append(
            dict(
                zip(
                    header("StateChecks"),
                    [
                        k,
                        " ".join(expected),
                        " ".join(s[-len(expected) :]),
                        int(ok),
                        f"count {n}",
                    ],
                )
            )
        )
        assert ok, k

    arm = [(t, 80) for t in [0, 40, 80, 120]]
    block = [(-30, 5, 40)]
    check(1, arm, [W, W, W, O])
    check(2, [(0, 10)], [W])
    check(3, arm + [(160, 20), (190, 28), (220, 35)], [X, X, O])
    check(4, arm + [(150, 10, 30), (180, 10, 30.1)], [X, B])
    check(5, arm + [(150, 24.66, 30.71), (182, 14.47, 21.36)], [B, W])
    check(6, block + [(i * 1000 / 30, 10) for i in range(61)], [W] * 61)
    check(7, block + [(0, 35), (50, 35), (100, 35), (130, 10)], [W, W, O, X])
    check(8, block + [(0, 40), (50, 40), (80, 34), (120, 40)], [W] * 4, 1)
    check(9, [(0, 40), (40, 40), (120, 40)], [W] * 3, 1)
    check(10, arm + [(150, 10, 0, False), (180, 10)], [U, W])
    for i, v in enumerate(
        [
            (150, 10, 0, True, False),
            (150, math.nan),
            (150, 10, 0, True, True, 200),
            (150, 10, 0, True, True, 30, 200),
            (120, 10),
            (310, 10),
        ]
    ):
        check("11." + str(i + 1), arm + [v, (v[0] + 30, 0)], [U, W])
    run(arm)
    check(12, [(0, 0), (40, 100)], [W, W])
    assert run(arm + [(150, 0)])[0][:-1] == run(arm + [(150, 80)])[0][:-1]
    write(Path("results/StateChecks.csv"), header("StateChecks"), rows)
    print("12 C checks passed including fault variants")


def replay(path):
    out = Path("results") / path.name
    out.mkdir(exist_ok=True)
    sched = {r["id"]: r for r in read(path / "Schedule.csv")}
    ph = read(path / "Phases.csv") if (path / "Phases.csv").exists() else PH
    groups = defaultdict(list)
    pairs = {}
    rows = []
    bad = []
    for r in read(path / "Frames.csv"):
        k = r["session"], r["trial"]
        if k not in pairs:
            pairs[k] = Pair(), Gate()
        p, c = pairs[k]
        t, s, g, a, gap, age = [
            num(r[i])
            for i in (
                "time_s",
                "phase_s",
                "opening_pct",
                "angle_deg",
                "read_gap_ms",
                "age_ms",
            )
        ]
        v = r["valid_2d"] == "1"
        n = r["valid_normal"] == "1"
        b = p.step(g, a, v, gap, age)[1]
        if b != r["state_b"]:
            bad.append(dict(trial=k[1], frame=r["frame"], saved=r["state_b"], replay=b))
        state = c.step(t, g, a, v, n, gap, age)
        seq = timeline(sched[k[1].split("-retry")[0]], ph)
        prompt = next((z for l, h, z in seq if l <= s < h), "")
        if path.name == "reference" and not k[1].startswith("C"):
            prompt = "OPEN" if s < 2 or s >= 4 else sched[k[1]]["gesture"].upper()
        d = dict(
            zip(
                header("Decisions"),
                [
                    *k,
                    r["frame"],
                    t,
                    s,
                    prompt,
                    r["opening_pct"],
                    r["angle_deg"],
                    int(state != U),
                    b,
                    state,
                    c.reason,
                    c.count,
                    0 if c.first is None else (t - c.first) * 1000,
                    int(c.ready),
                    c.source,
                ],
            )
        )
        rows.append(d)
        prev = groups[k][-1]["time_s"] if groups[k] else t
        groups[k].append(dict(d, gap=max(gap, 1000 * (t - prev))))
    write(out / "Replay.csv", ["trial", "frame", "saved", "replay"], bad)
    print(len(rows), "frames", len(bad), "B mismatches")
    assert not bad
    write(out / "Decisions.csv", header("Decisions"), rows)
    return groups, out


def score(path, groups, out):
    attempts = (
        {x["trial"]: x for x in read(path / "Attempts.csv")}
        if (path / "Attempts.csv").exists()
        else {}
    )
    scores = []
    coverage = []
    costs = []
    for row in read(path / "Schedule.csv"):
        if row["mode"] != "scored":
            continue
        k = row["id"]
        a = groups.get((path.name, k), [])
        seq = timeline(row, read(path / "Phases.csv"))
        attempt = attempts.get(k, {})
        done = attempt.get("complete") == "1"
        follow = {"0": "Y", "1": "N"}.get(attempt.get("protocol_deviation"), "")
        paired = done and follow == "Y"
        cov = []
        gaps = []
        for l, h, p in seq:
            part = [r for r in a if l <= r["phase_s"] < h]
            n = sum(r["valid_joint"] for r in part)
            pct = 100 * n / max(1, len(part))
            gap = max((r["gap"] for r in part), default=0)
            cov.append(pct)
            gaps.append(gap)
            if (
                not part
                or part[0]["phase_s"] > l + 0.15
                or part[-1]["phase_s"] < h - 0.15
                or gap > 150
                or pct < 50
            ):
                paired = False
            counts = [sum(r["state_c"] == s for r in part) for s in (B, U, W)]
            ready = next((r["phase_s"] for r in part if r["armed"]), None)
            coverage.append(
                dict(
                    zip(
                        header("PhaseCoverage"),
                        [path.name, k, l, p, len(part), n, pct, gap, *counts, ready],
                    )
                )
            )
        start = [r for r in a if r["phase_s"] < 2]
        armed = bool(start and start[-1]["armed"])
        tip = [r for r in a if r["prompt"] == "TIP"]
        blocks = [r for r in tip if r["state_c"] == B]
        invalid = any(not r["valid_joint"] for r in tip)
        target = next((l for l, h, p in seq if p.startswith("PINCH")), None)
        z = dict(
            session=path.name,
            trial=k,
            gesture=row["gesture"],
            followed=follow,
            complete=int(done),
            coverage_min_pct=min(cov),
            max_gap_ms=max(gaps),
            paired=int(paired),
            armed_before_action=int(armed),
            angle_block_in_tip=int(bool(blocks)),
            invalid_in_tip=int(invalid),
        )
        notes = []
        if not a:
            notes.append("no frames")
        if not paired:
            notes.append("ineligible")
        if tip and not blocks:
            notes.append("no observed angle block")
        if invalid:
            notes.append("invalid in tip")
        for m in "bc":
            state = "state_" + m
            entries = [
                i
                for i, r in enumerate(a)
                if r[state] == X and (i == 0 or a[i - 1][state] != X)
            ]
            first = entries[0] if entries else None
            t = a[first]["phase_s"] if entries else None
            release = (
                next((r for r in a[first + 1 :] if r[state] != X), None)
                if entries
                else None
            )
            rt = release["phase_s"] if release and release[state] == O else None
            early = t is not None and t < (target or 2)
            clean = bool(
                paired
                and target
                and start[-1][state] == O
                and len(entries) == 1
                and target <= t < target + 2
                and rt is not None
                and target + 2 <= rt < target + 4
            )
            z.update(
                {
                    "early_" + m: int(early),
                    "clean_" + m: int(clean),
                    "close_" + m + "_s": t,
                    "release_" + m + "_s": rt,
                }
            )
        if z["clean_b"] and z["clean_c"]:
            z["added_ms"] = 1000 * (z["close_c_s"] - z["close_b_s"])
        confirmed = False
        if target is None:
            errors = [r for r in a if 2 <= r["phase_s"] < 6 and r["state_b"] == X]
            cerror = any(r["state_c"] == X and 2 <= r["phase_s"] < 6 for r in a)
            notes.append(f"false B={int(bool(errors))} C={int(cerror)}")
            if errors:
                end = errors[-1]["phase_s"]
                confirmed = bool(
                    paired
                    and armed
                    and not cerror
                    and not z["early_c"]
                    and blocks
                    and blocks[0]["phase_s"] < errors[0]["phase_s"]
                    and all(
                        r["state_c"] == W and r["reset_source"] == "angle"
                        for r in errors
                    )
                    and all(r["valid_joint"] for r in a if 2 <= r["phase_s"] <= end)
                    and any(
                        r["phase_s"] > end and r["armed"] and r["state_c"] == O
                        for r in a
                    )
                )
                if not confirmed:
                    notes.append(
                        "not armed" if not armed else "inconclusive or not prevented"
                    )
        z["confirmed_prevention"] = int(confirmed)
        z["notes"] = "; ".join(notes)
        scores.append(z)
        if row["gesture"] in ("quick", "reopen"):
            last = blocks[-1]["phase_s"] if blocks else None
            reg = next(
                (
                    r["phase_s"]
                    for r in a
                    if last is not None and r["phase_s"] > last and r["armed"]
                ),
                None,
            )
            uninterrupted = bool(
                paired
                and blocks
                and all(r["valid_joint"] for r in a if last <= r["phase_s"] < target)
            )
            costs.append(
                dict(
                    trial=k,
                    last_block_s=last,
                    pinch_cue_s=target,
                    rearmed_s=reg,
                    recovery_ms=1000 * (reg - last) if reg else None,
                    uninterrupted=int(uninterrupted),
                )
            )
    for name, rows in [
        ("Scoring", scores),
        ("PhaseCoverage", coverage),
        ("Recovery", costs),
    ]:
        write(
            out / (name + ".csv"),
            list(rows[0]) if name == "Recovery" else header(name),
            rows,
        )
    delays = [r["added_ms"] for r in scores if "added_ms" in r]
    print(
        "Paired",
        sum(r["paired"] for r in scores),
        "joint cycles",
        len(delays),
        "median/max ms",
        (np.median(delays), max(delays)) if delays else "N/A",
    )


if __name__ == "__main__":
    tests()
    if sys.argv[1] != "--check":
        path = Path(sys.argv[1])
        groups, out = replay(path)
        if path.name != "reference":
            score(path, groups, out)
