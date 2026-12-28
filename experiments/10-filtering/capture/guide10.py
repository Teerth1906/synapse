import csv
from pathlib import Path

import numpy as np


class Guide:
    def __init__(self, out, p):
        self.out = out
        self.p = p
        with Path(__file__).resolve().parents[1].joinpath("Schedule.csv").open() as f:
            self.schedule = list(csv.DictReader(f))
        self.i = self.attempt = 0
        self.start = None
        self.notice = ""
        self.locked = False

    def step(self, key, n, t, goal, issue, test):
        if self.i >= 5:
            test.mark = None
            return "All 5 holds recorded. Press Q to finish.", False
        row = self.schedule[self.i]
        test.mark = self.p + np.array([0, float(row["dy_mm"]), float(row["dz_mm"])])
        name = row["id"] + "   " + row["pose"].upper()
        good = goal is not None and not issue and np.isfinite(goal).all()
        close = good and np.linalg.norm(goal - test.mark) <= 8
        save = False
        if self.start is None:
            if key != "s" or not close:
                return name + "   |   " + (
                    "Tap S to begin" if close else "Move white ring to yellow target"
                ) + "   " + self.notice, False
            self.locked = True
            self.start = t
            self.attempt += 1
            self.id = row["id"] + (
                "" if self.attempt == 1 else "-retry" + str(self.attempt - 1)
            )
            self.data = []
            self.notice = ""
            save = True
            with (self.out / "Markers.csv").open("a") as f:
                w = csv.writer(f)
                if f.tell() == 0:
                    w.writerow(
                        ["attempt", "pose", "session", "marker_frame", "marker_t_s"]
                    )
                w.writerow([self.id, row["pose"], self.out.name, n, t])
        self.data.append((t, goal if good else None))
        elapsed = t - self.start
        if elapsed < 13:
            return name + f"    HOLD STILL    {13 - elapsed:.1f} s remaining", save
        window = [v for ts, v in self.data if self.start + 2 <= ts < self.start + 12]
        usable = [v for v in window if v is not None]
        gaps = [
            v[0] - u[0]
            for u, v in zip(self.data, self.data[1:])
            if u[0] < self.start + 12 and v[0] >= self.start + 2
        ]
        self.start = None
        if not window or len(usable) < 0.95 * len(window):
            reason = "tracking"
        elif max(gaps, default=1) > 0.15:
            reason = "read gap"
        elif np.linalg.norm(np.mean(usable, axis=0) - test.mark) > 8:
            reason = "off target"
        else:
            reason = ""
        if reason:
            self.notice = "Retry: " + reason
            return self.notice + "   |   Settle and tap S again", False
        self.i += 1
        self.attempt = 0
        return name + " complete. Relax.", False
