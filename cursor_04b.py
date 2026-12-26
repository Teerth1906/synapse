"""Entry 04B. Extend the original lab without changing its code or results."""

import csv
from datetime import datetime
from pathlib import Path
from statistics import mean, median
from time import perf_counter as clock

import cv2

import cursor_lab as old

ROOT = Path(__file__).resolve().parent
TITLE = "Synapse 04.5 | Timing and recovery"


class Lab(old.Lab):
    def __init__(self, folder, c=None):
        super().__init__(folder, c)
        self.lock = False
        self.valid_since = None
        self.last_space = -10
        self.armed_at = None
        self.first_inside = None
        self.rejects = 0
        self.presentation = None
        self.offscreen = None
        self.auto = 0
        self.drift = 0

    def next(self, t):
        super().next(t)
        self.first_inside = None
        self.presentation = None
        self.offscreen = None
        if self.mode in ("practice", "scored"):
            self.offscreen = self.target
            self.target = None

    def present(self, t):
        if self.offscreen is not None and self.ctrl.active and t >= self.wait:
            self.target, self.offscreen = self.offscreen, None
            return True
        return False

    def onset(self, t):
        self.presentation = self.start = t
        old.append(
            self.folder / "presentations.csv",
            {
                "trial": self.tag(),
                "imshow_request_s": t,
                "x": self.target[0],
                "y": self.target[1],
            },
        )

    def finish(self, t, status, notes=""):
        if self.mode in ("practice", "scored"):
            old.append(
                self.folder / "acquisitions.csv",
                {
                    "trial": self.tag(),
                    "status": status,
                    "onset_s": self.presentation,
                    "first_inside_s": self.first_inside,
                    "final_hold_s": self.dwell,
                    "completion_s": t,
                    "elapsed_s": t - self.presentation
                    if self.presentation is not None
                    else None,
                },
            )
        super().finish(t, status, notes)

    def run(self, t, dt, key):
        if self.mode in ("practice", "scored"):
            if self.start is None:
                return
            if (
                self.ctrl.active
                and old.math.dist(self.ctrl.xy, self.target) <= 10
                and self.first_inside is None
            ):
                self.first_inside = t
        super().run(t, dt, key)

    def tick(self, pt, t, dt, age, key, key_time=None):
        if self.cal:
            return super().tick(pt, t, dt, age, key)
        active = self.ctrl.active
        frozen = self.ctrl.xy
        valid = pt is not None and max(dt, age) <= 0.15
        if not valid:
            if active:
                self.lock = True
            self.valid_since = None
            self.armed_at = None
        if self.lock and valid:
            if self.valid_since is None:
                self.valid_since = t
            if t - self.valid_since >= 2 and self.armed_at is None:
                self.armed_at = t
        if self.mode == "loss" and self.phase in ("wait", "align") and not valid:
            self.phase = "return"
        gated = self.lock and (
            self.armed_at is None or (self.mode == "loss" and self.phase != "align")
        )
        approved = False
        if key == " ":
            when = t if key_time is None else key_time
            repeat = when - self.last_space < 0.45
            self.last_space = when
            if gated or repeat or (self.lock and when < self.armed_at):
                self.rejects += 1
                old.append(
                    self.folder / "blocked.csv",
                    {
                        "trial": self.tag(),
                        "time_s": t,
                        "reason": "wait or repeated Space",
                    },
                )
                key = ""
            else:
                approved = True
        saved = super().tick(pt, t, dt, age, key)
        if self.ctrl.active:
            if not active and not approved:
                self.auto += 1
            self.lock = False
            self.armed_at = None
            self.valid_since = None
        elif not self.cal and self.ctrl.xy != frozen:
            self.drift += 1
        if self.lock and valid and self.armed_at is None:
            self.ctrl.reason = f"Locked {max(0, 2 - t + self.valid_since):.1f}s"
        return saved


def main():
    folder = ROOT / "cursor-runs-04B" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    folder.mkdir(parents=True)
    path = ROOT / "04b-reference.csv"
    lab = Lab(folder, old.load_calibration(path) if path.exists() else None)
    cam = cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)
    profiles = []
    try:
        if not cam.isOpened():
            raise RuntimeError("Camera unavailable")
        cam.set(3, 640)
        cam.set(4, 480)
        with (
            old.hand.model(True) as net,
            (folder / "frames.csv").open("w", newline="") as file,
        ):
            writer = csv.writer(file)
            writer.writerow(
                [
                    "elapsed_s",
                    "trial",
                    "state",
                    "usable",
                    "cx",
                    "cy",
                    "x",
                    "y",
                    "key",
                    "reason",
                    "interval_ms",
                    "target_x",
                    "target_y",
                ]
            )
            prev = start = clock()
            key = ""
            key_t = 0
            last = -1
            count = 0
            while True:
                before = clock()
                ok, frame = cam.read()
                capture = clock()
                if not ok or frame.shape[:2] != (480, 640):
                    raise RuntimeError("Expected 640 x 480")
                last = max(last + 1, int((capture - start) * 1000))
                m = old.hand.geometry(old.hand.detect(net, frame, last), 640, 480)
                now = clock()
                t = now - start
                dt = now - prev
                prev = now
                pt = (
                    (m["cx"], m["cy"])
                    if m and 0 <= m["cx"] < 640 and 0 <= m["cy"] < 480
                    else None
                )
                tag = lab.tag()
                target = lab.target
                running = lab.mode == "performance" and lab.start is not None
                lab.tick(pt, t, dt, now - capture, key, key_t)
                count += 1
                log = clock()
                writer.writerow(
                    [
                        t,
                        tag,
                        "ACTIVE" if lab.ctrl.active else "PAUSED",
                        int(bool(pt)),
                        *(pt or ("", "")),
                        *lab.ctrl.xy,
                        key,
                        lab.ctrl.reason,
                        dt * 1000,
                        *(target or ("", "")),
                    ]
                )
                if count % 60 == 0:
                    file.flush()
                drawing = clock()
                old.hand.draw(frame, m)
                showing = lab.present(t)
                view = old.render(frame, lab, count / t, t)
                cv2.rectangle(view, (0, 640), (1280, 684), (55, 40, 23), -1)
                old.text(
                    view,
                    "04.5    SPACE activate / pause    L recovery    V 60s    P practice    T scored    R recalibrate    Q quit",
                    15,
                    668,
                    old.INK,
                    0.55,
                )
                submit = clock()
                cv2.imshow(TITLE, view)
                shown = clock()
                code = cv2.waitKey(1) & 255
                key_t = clock() - start
                if showing:
                    lab.onset(submit - start)
                key = chr(code).lower() if code < 128 else ""
                if key not in (" ", "l", "v", "p", "t", "r", "q", chr(27)):
                    key = ""
                closed = cv2.getWindowProperty(TITLE, cv2.WND_PROP_VISIBLE) < 1
                end = clock()
                if running or (lab.mode == "performance" and lab.start is not None):
                    profiles.append(
                        [
                            tag,
                            t,
                            *[
                                1000 * (b - a)
                                for a, b in zip(
                                    [before, capture, now, log, drawing, submit, shown],
                                    [capture, now, log, drawing, submit, shown, end],
                                )
                            ],
                        ]
                    )
                if key in ("q", chr(27)) or closed:
                    if lab.mode and lab.start is not None:
                        lab.finish(end - start, "miss", "quit")
                    break
    finally:
        cam.release()
        cv2.destroyAllWindows()
        cols = [
            "trial",
            "t",
            "camera_ms",
            "inference_geometry_ms",
            "control_ms",
            "frame_log_ms",
            "draw_ms",
            "imshow_ms",
            "events_ms",
        ]
        with (folder / "profile.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(profiles)
        for trial in sorted({a[0] for a in profiles}):
            data = [a for a in profiles if a[0] == trial]
            for i in range(2, len(cols)):
                vals = [a[i] for a in data]
                old.append(
                    folder / "stage-summary.csv",
                    {
                        "trial": trial,
                        "metric": cols[i],
                        "mean": mean(vals),
                        "median": median(vals),
                    },
                )
        old.append(
            folder / "audit.csv",
            {
                "blocked_keys": lab.rejects,
                "automatic_resumes": lab.auto,
                "paused_movements": lab.drift,
            },
        )
        from cursor_report import report

        report(folder)
        print(folder)


if __name__ == "__main__":
    main()
