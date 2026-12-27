# 09 · Steering the SO-101 with my palm

I gave myself five seconds to get the gripper within 10 mm of each target and stay there for half a second. The sideways targets were 30 mm from center. The vertical ones were 25 mm away.

![Gripper paths for all twelve trials, grouped by direction](results/03-Aiming.png)

Trial 8 took the longest. Just over a second in, my hand was asking the gripper to move 13.71 mm below center. About half a second later that had shrunk to 11.58 mm. You can see the little detour in the trace.

![Trial 8 hand goal and gripper position during the downward move](results/04-Trace.png)

The preview sets each pose directly in MuJoCo. I checked joint limits and contacts at those poses. I haven’t tested the path between them or how quickly a real motor could follow.

[Journal 09](Journal-09.md) · [Target data](results/Targets.csv) · [Tracking losses](results/Recovery.csv) · [Timing runs](results/Steady.csv)

## Run it on a Mac

First follow the [Menagerie checkout instructions](../06-simulation/README.md#repeat-the-run) through the model download. The controller looks for the model in the same folder as Experiment 06. Then start from the repository root.

```sh
cd experiments/09-live
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
curl -fL https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task -o hand_landmarker.task
python check09.py
python lab09.py --dry
python report09.py
```

These checks leave the webcam off. The dry run should reach 17 points and reject both invalid requests. The report redraws the plots from my saved data in `runs/plots/`.

Run `python lab09.py` to open camera 0. I used the built-in camera at 640 × 480. The public preview draws landmarks on black. The screenshot in my journal is from the original camera view with my face covered.

1. Press **C** while paused. Hold your palm still for three seconds at each prompt, starting at center, then left, right, up and down.
2. Line up the white ring with the green dot. Keep tracking steady for two seconds and press **Space** to start. Space also pauses the preview.
3. Return to center and press **T** for the twelve targets. Follow the yellow marker and come back to center between trials.
4. If tracking drops, bring your hand back, line up the markers and press **Space** again. Press **Q** to quit.

I used **J** to measure jitter, **L** for tracking loss, **B** to draw every frame and **F** to draw every other frame. New sessions go in `runs/`. The controller remembers your calibration locally.
