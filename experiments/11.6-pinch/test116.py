from lab116 import *
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest.mock import patch
from contextlib import nullcontext
from analysis116 import analyze


def test():
    with TemporaryDirectory() as path:
        out = Path(path)
        for name in ("Schedule.csv", "Phases.csv"):
            shutil.copy(name, out)
        for row in schedule():
            seq = timeline(row)
            for a, b, p in seq:
                assert seq[cue(seq, a)][2] == p and seq[cue(seq, b - 0.001)][2] == p
                panel(None, row, a, "", False, False, None, None, None, False)
            if row["mode"] != "calibration":
                assert seq[cue(seq, 4)][2] == {
                    "tip": "HOLD TIP",
                    "tilted_pinch": "PINCH TIPPED",
                }.get(row["gesture"], "OPEN")
                if len(seq) == 4:
                    assert seq[cue(seq, 6)][2] == "OPEN"
                assert not panel(
                    None, row, None, "", True, True, None, None, None, True
                )[64:544, :640].any()
        frame = np.zeros((480, 640, 3), np.uint8)
        pts = [NS(x=0.5, y=0.25, z=0.0) for i in range(21)]
        pts[0].y = 0.75
        pts[9].y = 0.5
        pts[5].x = 0.4
        pts[17].x = 0.6
        pts[4].x = 0.27
        cap = NS(
            isOpened=lambda: True,
            set=lambda *a: None,
            read=lambda: (True, frame),
            release=lambda: None,
        )

        def key(ms):
            time[0] += 1 / 15
            if time[0] > 140:
                return 113
            if (out / "Attempts.csv").exists():
                rows = read(out / "Attempts.csv")
                if len(rows) == 18:
                    return 113
                if len(rows) >= 8 and int(time[0] * 15) % 2 == 0:
                    return 110 if len(rows) == 9 else 121
            return 13

        time = [0]

        def detect(*args):
            pts[4].x = 0.47 if len(read(out / "Holds.csv")) in (3, 4, 5) else 0.27
            return NS(hand_landmarks=[pts], hand_world_landmarks=[pts])

        (out / "Holds.csv").write_text(
            "trial,width,height,ratio,angle,pinch,ph,pw,normal_count\n"
        )
        with (
            patch.multiple(
                cv2,
                VideoCapture=lambda *a: cap,
                waitKey=key,
                namedWindow=lambda *a: None,
                resizeWindow=lambda *a: None,
                moveWindow=lambda *a: None,
                getWindowProperty=lambda *a: 1,
                imshow=lambda *a: None,
                destroyAllWindows=lambda: None,
            ),
            patch.object(hand, "model", lambda v: nullcontext()),
            patch.object(hand, "detect", detect),
            patch("lab116.clock", lambda: time[0]),
        ):
            live(out)
        assert (out / "Calibration.json").exists()
        assert len(read(out / "Landmarks.csv")) == 21 * len(read(out / "Frames.csv"))
        assert len(read(out / "Markers.csv")) == 49
        assert [r["protocol_deviation"] for r in read(out / "Attempts.csv")[8:]] == [
            "0",
            "1",
        ] + ["0"] * 8
        analyze(out, out / "derived")
        assert len(read(out / "derived/Trials.csv")) == 10
        print("Synthetic session OK")


if __name__ == "__main__":
    test()
