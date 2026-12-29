# 11 · When a tilt looks like a pinch

On the left I was touching my thumb and index finger together. In the middle I was tipping my fingers toward the camera. Both gaps were small enough to trigger a close.

![Recorded hand landmarks for a pinch and a tilt, alongside a sketch of the palm normal](figures/01-Geometry.png)

Rule A uses the gap between my fingertips divided by the height of my palm. Rule B checks the same gap, then blocks the signal if the estimated palm angle is more than 30° from my starting pose.

I planned [40 trials](Start.md) and ran a [ten-trial pilot](results/20261227-210050-323454/Schedule.csv) after restarting. On the second tilt the tracker still gave me a palm angle, but the finger check rejected every frame during the two-second action. I couldn’t count that as a save.

[Journal 11](Journal-11.md) · [Frame log](results/20261227-210050-323454/Frames.csv) · [Coverage by trial](results/20261227-210050-323454/Coverage.csv)

## Replay the pilot

From the repository root on my Mac, I used the same Python packages as [09.5](../09.5-gestures/README.md). These commands leave the camera off.

```sh
cd experiments/11-palm-angle
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r ../09.5-gestures/requirements.txt
python lab11.py --check
python test_recorder.py
python analysis11.py
python figures11.py
```

The recorder test uses a simulated camera. The analysis unpacks the saved landmarks, recomputes the two decisions and compares them with the log. I got 12 dry checks, 2,456 frames with zero discrepancies and ten scored trials. The frame count includes calibration and practice. Fresh tables and plots go under `runs/`.

## Record a new session

The public recorder follows the shorter schedule. It draws landmarks on black and saves numeric measurements. No robot or simulator is connected. With the same environment active, download the model next to the shared tracker if you haven’t already.

```sh
curl -fL https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task -o ../09.5-gestures/hand_landmarker.task
python lab11.py
```

Use your right hand. Press Enter for three open holds, then three pinched holds at about 40 cm. The initial distance guide uses my old calibration, so check the position yourself. After two practice cues, follow the distance and gesture on screen. Each scored trial lasts six seconds. Start open, make the gesture and return open for two seconds each.

Press Y if you followed the cue or N if you made a mistake. Q exits. To score your own recording, pass its session folder to `python analysis11.py`. The figure script is specific to my saved pilot.
