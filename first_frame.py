"""Entry 02 • Inspect one frame in memory. No photo is saved."""

import sys

import cv2
import numpy as np


def capture_frame(index=0):
    camera = cv2.VideoCapture(index, cv2.CAP_AVFOUNDATION)
    try:
        if not camera.isOpened():
            raise SystemExit(
                "Cannot open camera. Check camera access and device index."
            )
        ok, frame = camera.read()
        if not ok or frame is None:
            raise SystemExit(
                "Camera opened but no frame arrived. Close other camera apps and retry."
            )
        return frame
    finally:
        camera.release()


def describe(frame):
    height, width, _channels = frame.shape
    print("Shape (height, width, channels):", frame.shape)
    print("Resolution:", width, "x", height)
    print("Data type:", frame.dtype)
    print("Bytes in one frame:", frame.nbytes)
    print("Center pixel (blue, green, red):", frame[height // 2, width // 2].tolist())


if __name__ == "__main__":
    if "--practice" in sys.argv:
        print("Practice frame • camera off")
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        # NumPy indexes by row then column. OpenCV orders colors blue, green, red.
        frame[240, 320] = [0, 255, 0]
    else:
        print("Requesting one frame from camera 0...")
        frame = capture_frame()
        print("Camera released.")
    describe(frame)
