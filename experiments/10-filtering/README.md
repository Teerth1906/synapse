# 10 · What happened when I smoothed the hand signal?

The center hold looked promising. A five-frame average cut the variation by 6.58%. Then I tried holding my palm to the left and above center. Both holds got worse.

![Raw and filtered variation at the five positions](figures/02-Jitter.png)

I measured the position requested by my palm while the simulated arm stayed paused. The 0.594 mm I reported in [Entry 09](../09-live/Journal-09.md) came from the gripper after the controller had already limited its motion. Here each hold has its own raw baseline.

## How I measured delay

I went back to the twelve reaches from Entry 09 and timed when each signal crossed halfway to the target. I counted the first crossing if the next sample was still over the line.

![Three traces of the same downward reach in Trial 8](figures/03-Trial8.png)

On this reach the raw signal and exponential average crossed in the same frame. At roughly 15 updates per second I could easily miss a smaller difference. The [delay table](results/Delay.csv) measures what the filters added in replay. I still need to time the whole trip from hand movement to screen.

## Reproduce the plots

From the repository root with Python 3.12, run the following. The replay only needs NumPy and Matplotlib.

```sh
cd experiments/10-filtering
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install numpy==2.5.5 matplotlib==3.11.2
python analysis10.py
python verify10.py
```

The scripts read the [five holds](inputs/holds/20261227-080200-002561/), [reach samples](inputs/09/) and [pinch samples](inputs/095/). They write fresh tables and five plots under `runs/`. The original [results](results/) and [figures](figures/) stay in place.

## Record another set of holds

I reused the [Entry 09 webcam setup](../09-live/README.md#run-it-on-a-mac). With that environment activated and the model in place, start from the repository root.

```sh
cd experiments/09-live
PYTHONPATH=. python ../10-filtering/capture/holds10.py
```

Press C to calibrate before the first hold. Move the white ring to the yellow target and tap S. Hold for 13 seconds at each position. I scored seconds 2 through 12. Press Q to finish. The preview draws landmarks on black and keeps the arm paused. New recordings go under `09-live/runs/`. The replay scripts use my saved session by default.

[Journal 10](Journal-10.md) · [Predictions](Predictions.md) · [Jitter by position](results/Jitter.csv) · [Pinch replay](results/Pinch.csv)
