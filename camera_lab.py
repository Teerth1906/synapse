"""Synapse Entry 02. Default to an in-memory test. No pictures are written."""

import argparse
import csv
from pathlib import Path
from statistics import mean, median
from time import perf_counter

import cv2
import numpy as np

SIZES = [(320, 240), (640, 480), (1280, 720), (1920, 1080), (3840, 2160)]


def measure(size, seconds, camera=None, preview=False):
    width, height = size
    if camera is None:
        # Reuse a fixed test pattern so timing excludes random number generation.
        frame = np.random.default_rng(42).integers(
            256, size=(height, width, 3), dtype=np.uint8
        )
    else:
        camera.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, height)

    samples = []
    for_capture = camera is not None
    start = None
    warmup = 10
    while True:
        if for_capture:
            ok, frame = camera.read()
            if not ok or frame is None:
                raise RuntimeError("No camera frame received. Check camera access.")
        if warmup:
            warmup -= 1
            continue
        if start is None:
            shape = frame.shape
            start = perf_counter()
        if frame.shape != shape:
            raise RuntimeError(
                "Frame size changed during the test. Retry with fixed framing."
            )
        before = perf_counter()
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        samples.append((perf_counter() - before) * 1000)
        elapsed = perf_counter() - start
        if preview:
            label = f"{shape[1]} x {shape[0]}   {len(samples) / elapsed:.1f} FPS   Q to stop"
            cv2.putText(
                frame, label, (8, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 2
            )
            cv2.imshow("Synapse", frame)
            if (
                cv2.waitKey(1) & 255 in (27, ord("q"))
                or cv2.getWindowProperty("Synapse", cv2.WND_PROP_VISIBLE) < 1
            ):
                return None
        if not preview and elapsed >= seconds:
            break
    return {
        "source": "camera" if for_capture else "synthetic",
        "requested": f"{width}x{height}",
        "actual": f"{shape[1]}x{shape[0]}",
        "bytes_per_frame": rgb.nbytes,
        "frames": len(samples),
        "seconds": round(elapsed, 4),
        "loop_fps": round(len(samples) / elapsed, 2),
        "mean_conversion_ms": round(mean(samples), 5),
        "median_conversion_ms": round(median(samples), 5),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "mode",
        choices=["synthetic", "live", "benchmark"],
        nargs="?",
        default="synthetic",
    )
    parser.add_argument("--seconds", type=float, default=5)
    parser.add_argument("--index", type=int, default=0)
    args = parser.parse_args()
    if not 0 < args.seconds <= 600:
        parser.error("Choose a duration above zero and at most 600 seconds.")
    camera = None
    try:
        if args.mode != "synthetic":
            camera = cv2.VideoCapture(args.index, cv2.CAP_AVFOUNDATION)
            if not camera.isOpened():
                raise SystemExit(
                    "Camera unavailable. Check macOS Camera permissions and camera index."
                )
        if args.mode == "live":
            measure((640, 480), args.seconds, camera, preview=True)
            return
        rows = []
        for size in SIZES:
            row = measure(size, args.seconds, camera)
            print(row, flush=True)
            rows.append(row)
        folder = Path(__file__).resolve().parent / "camera-runs"
        folder.mkdir(exist_ok=True)
        path = folder / (args.mode + "-timings.csv")
        with path.open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
    finally:
        if camera is not None:
            camera.release()
        if args.mode == "live":
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
