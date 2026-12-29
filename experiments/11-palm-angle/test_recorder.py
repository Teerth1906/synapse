from contextlib import nullcontext
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest.mock import patch

from analysis11 import replay
from lab11 import Path, cv2, hand, live, np, read


def test():
    with TemporaryDirectory() as path:
        out = Path(path)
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
            if time[0] > 30:
                return 113
            return 13

        time = [0]

        def detect(*args):
            pts[4].x = 0.47 if len(read(out / "Holds.csv")) >= 3 else 0.27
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
            patch("lab11.clock", lambda: time[0]),
        ):
            live(out)
        assert (out / "Calibration.json").exists()
        assert "Practice-pinch" in replay(out)


if __name__ == "__main__":
    test()
