import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from analysis10 import HOLD_DIR, METHODS, D, P, colors, finish, read

rows = read(D / "Filtered.csv")
holds = read(D / "Holds.csv")
assert len(holds) == 5 and sum(int(x["valid"]) for x in holds) == 750
fig, axs = plt.subplots(2, 1, figsize=(9, 5), sharex=True)
for k, h in enumerate(holds):
    ts = float(h["window_start_s"])
    for j, method in enumerate(METHODS):
        r = [x for x in rows if x["trial"] == h["attempt"] and x["method"] == method]
        t = np.array([float(x["time_s"]) - ts for x in r])
        v = np.array(
            [[float(x[key]) for key in ("filtered_y_mm", "filtered_z_mm")] for x in r]
        )
        z = (t >= 0) & (t < 10)
        assert z.sum() == int(h["valid"])
        assert not any(x["reset_reason"] for x, on in zip(r, z) if on)
        if k == 0 and j == 2:
            print("EMA", t[1] - t[0], v[0], r[1]["raw_y_mm"], v[1])
        if k in [2, 3]:
            print(
                k,
                method,
                v[z][0],
                v[z][-1],
                v[z][:15].mean(0),
                v[z][-15:].mean(0),
                v[z].min(0),
                v[z].max(0),
            )
            ax = axs[k - 2]
            ax.plot(
                t, v[:, 1] - P[1] - [0, 25][k - 2], c=colors[j], label=method, lw=1.6
            )
            ax.set_ylabel(["Left · Z error (mm)", "Up · Z error (mm)"][k - 2])
for ax in axs:
    ax.axvspan(-0.5, 0, alpha=0.1, color=colors[0])
    ax.set_xlim(-0.5, 10)
    ax.axhline(0, c="gray", ls="--", lw=0.7)
axs[0].legend(ncol=3)
axs[1].set_xlabel("Seconds from scoring start")
finish("05-Drift")
for m in METHODS[1:]:
    vals = [
        float(x["reduction_pct"]) for x in read(D / "Jitter.csv") if x["method"] == m
    ]
    print(m, np.median(vals), sum(a < 0 for a in vals))
a = read(D / "PinchTrace.csv")
print("mismatch", sum(r["logged_state"] != r["replay_state"] for r in a))
print(
    "full",
    sum(
        int(x["accepted"]) for x in read(HOLD_DIR / holds[0]["session"] / "Frames.csv")
    ),
)
