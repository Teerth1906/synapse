# 09.5 · What else moves when I pinch?

For the tilt test I froze the simulated arm and looked at two numbers from the same camera frame. My palm measured 74.83 pixels from wrist to middle knuckle. The gap between my thumb and index finger was down to 13.65 pixels. Dividing one by the other gave me 0.182, close to the 0.164 I’d measured with my fingers touching.

![Opening and apparent distance during the first fingertip tilt](figures/05-Interference.png)

The red dots are requests to close. The gray gaps are missing measurements. Only seven of the twelve interference trials had usable readings for at least half the action. All three fist trials fell short of that cutoff.

[Journal 09.5](Journal-09.5.md) · [Interference trials](results/gestures/Interference.csv) · [Gesture schedule](Schedule.csv)

## Replot my runs

From this folder, use the [Entry 09 Python environment](../09-live/README.md#run-it-on-a-mac) or install the packages in requirements.txt. Run `python analysis095.py` to rebuild the five charts in `runs/plots/`. The script reads the compressed frame logs directly.

I stopped my first wrist test after T8. The [first run](results/reach/Trials.csv) includes those eight attempts. I used the [complete second run](results/gestures/Trials.csv) for the roll and grip scores.

## Try it on a Mac

Follow the [Entry 09 setup](../09-live/README.md#run-it-on-a-mac) first. From the repository root with that environment active, run these checks with the camera off.

```sh
cd experiments/09.5-gestures
cp ../09-live/hand_landmarker.task .
python check095.py
python lab095.py --dry
python replay_grip095.py
```

I tested tracking loss live for [reach and roll](results/recovery/Loss.csv). The [grip check](results/replay/Loss.csv) replays a gap from the first tilt, extended to two seconds, with scripted jaw commands and a simulated Space press. I still need a live grip recovery trial.

Run `python lab095.py` for the webcam preview. Press Enter for each of the three open holds and three pinches. Between trials press P to pause, then choose 1 for reach, 2 for roll, 3 for grip or 4 to keep the arm still while recording all three signals. For the moving modes, line up with the held pose and wait two seconds before pressing Space. Enter starts a cue. Q quits.

The preview draws landmarks on black. Each session gets its own folder under `runs/`. Only the simulated pose changes.
