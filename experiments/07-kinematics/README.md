# 07 · Where can the gripper go?

[Download the interactive workspace](https://raw.githubusercontent.com/Teerth1906/synapse/main/experiments/07-kinematics/results/Explore.html) and open the saved HTML file in a browser. It runs offline. If you already cloned the repo, open [Explore.html](results/Explore.html) locally.

Try **Folded arm** first. In the side view the tool looks well above the floor. In the [measurements for sample 467](results/Workspace.csv#L468), the first contact pair is `6:15`. I looked up those numbers in the [geometry table](results/Geoms.csv) and found the shoulder and lower arm. Switch to **Farthest reach** to see how the same links line up when the arm stretches out.

## Why I used the measured angles

I went back to [the shoulder test](../06-simulation/README.md) and worked out the gripper position twice. With the 15° command, my calculation put the tool 34.56 mm too high at the peak of the swing. With the angles recorded at that instant, I got the same 123.99 mm height as MuJoCo.

![The measured angles reproduce the recorded height at both times. The command misses by 34.56 mm at the peak.](results/02-Overshoot.png)

The calculation matched all [18 checks](results/Validation.csv) within 0.1 mm. Both sides use the same model geometry. I haven’t measured the physical arm yet.

[Journal and calculations](Journal-07.md) · [Forward kinematics code](lab07.py) · [Sampled bounds](results/Bounds.csv)

## Repeat the run

I used the [same model and Python environment as Entry 06](../06-simulation/README.md#repeat-the-run). If you’re starting fresh, follow those steps through the package install. You can skip the two simulation scripts there.

From the repository root on macOS, run

```sh
source experiments/06-simulation/.venv/bin/activate
cd experiments/07-kinematics
python lab07.py
run=$(ls -dt runs/2*/ | head -1)
python explore.py "$run"
open "${run}Explore.html"
```

Each run writes to its own directory under `runs/`. The files in [results](results/) are the original journal run. I used seed 7, held the jaw at zero and sampled each of the five other joints inside 90% of its limits.
