# Synapse

Webcam hand tracking for an SO-101 teleoperation project.

Two of my first measurements were **0.35 pixels apart**. In one photo my palm faced the camera at 60 cm. In the other it was turned sideways at 40 cm. If I used apparent palm width to control reach, turning my wrist could pull the arm back.

Here’s the same experiment with MediaPipe tracking the knuckles. Look at the last two hands. Their widths are nearly identical, but the wrist-to-knuckle distance changes by about 43 pixels.

![Hand landmarks at a common scale. The farther palm is 56 pixels wide and 84 high. The turned palm is 58 pixels wide and 127 high.](experiments/poses.svg)

*One frame from each of three live holds. Orange measures palm width, teal measures height. [Measurements](experiments/03-tracking/poses.csv) · [Plot script](tools/plot_poses.py)*

## What works

The MacBook camera tracks one hand and measures palm position, orientation cues and thumb–index separation. The next test is steering a virtual cursor with the palm center while keeping depth fixed. The SO-101 is still disconnected.

| Moving hand, 60 seconds | Loop FPS | Frames with usable landmarks |
|---|---:|---:|
| 640 × 480 | 29.89 | 1,778 / 1,794 |
| 1280 × 720 | 28.11 | 1,679 / 1,687 |

I’m keeping 640 × 480. Both runs tracked every processed frame after the first second, and the smaller frames left more time for drawing and control.

The hardest case so far was [turning my palm edge-on](experiments/README.md#the-sideways-trial). The tracker found a hand in all 119 frames, even as the measurement I wanted to use for grip became unreliable.

## Run the tracker

Tested on an M1 Pro Mac with Python 3.12. Camera capture uses AVFoundation. Run from the repository root.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
curl -fL https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task -o hand_landmarker.task
python hand_lab.py
```

The last command checks a blank image with the camera off. Expect `No hand`. Then start the preview.

```sh
python hand_lab.py --live --size 480
```

Press **Space** to log measurements, **S** to save a skeleton plot and **Q** to quit. Live processing stays on the Mac. The tracker saves coordinates and derived plots locally, without webcam photos. Use `--index 1` to try another camera.

[Experiment notes and commands](experiments/README.md) · [Google Hand Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Python) · [SO-101](https://huggingface.co/docs/lerobot/main/en/so101)

Teerth Mevada · Codex assisted with code, analysis and documentation.
