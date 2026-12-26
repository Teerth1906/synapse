# 06 · How low did the gripper go?

I gave the simulated shoulder a 15° target. Two seconds later the angle was 15.038°. I almost stopped there.

![Shoulder and jaw responses over the first 550 milliseconds](figures/response.png)

At 155 ms the shoulder reached 20.668°. The point I was tracking on the gripper dipped to **123.99 mm above the floor**, then settled at 158.17 mm. If I’d used the final height to plan a move over an object, I’d have missed 34 mm of travel.

[Full journal](Journal-06.md) · [Trial 4 samples](data/4.csv) · [Six-joint replay (MP4)](Synapse-06.mp4)

## What I measured

I left the webcam off. After each reset I held every target at zero for one simulated second, changed one target and recorded two seconds at 5 ms intervals. I tracked the model’s `gripperframe` site. Its height tells me where that point went. I still need the lowest point on the jaw to check clearance.

- [14 commands](Sweep.csv) and [two elbow repeats](Repeats.csv). The three elbow endpoints matched at full precision in simulation.
- [Gravity comparison](Gravity.csv). At +15° the final tool height changed by 0.386 mm when I turned gravity off.
- [Joint limits](Inventory.csv), [settling times and overshoot](Metrics.csv), and [box contacts](Box.csv). The box rested on the floor. I didn’t attempt a grasp.

## Repeat the run

From the repository root, use a separate Python 3.12 environment for MuJoCo. The first three Git commands fetch the [SO-101 model](https://github.com/google-deepmind/mujoco_menagerie/tree/0b8773ab17a2472e819ac366cd9f73d4df352435/robotstudio_so101) at the revision I used. The model directory includes its license and credits.

```sh
cd experiments/06-simulation
git clone --filter=blob:none --no-checkout https://github.com/google-deepmind/mujoco_menagerie.git menagerie
git -C menagerie sparse-checkout set --cone robotstudio_so101
git -C menagerie checkout --detach 0b8773ab17a2472e819ac366cd9f73d4df352435

python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python lab06.py
python plots.py
```

The simulation writes all 22 traces and the summary tables to a fresh folder under `runs/`. The repo includes the two traces used in the response plot. Running `python plots.py` redraws the published charts in `runs/plots/`. To plot a new run, pass its folder path to `plots.py`.

To inspect the arm interactively, run `python -m mujoco.viewer --mjcf=menagerie/robotstudio_so101/scene.xml`.
