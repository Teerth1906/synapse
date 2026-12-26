"""Summaries are generated separately for each run, including interrupted runs."""

import csv
import statistics as st
from pathlib import Path


def load(p):
    with p.open() as f:
        return list(csv.DictReader(f))


def report(folder):
    lines = [
        "# Synapse 05 · " + folder.name,
        "",
        "Only completed attempts are scored. Unknown measurements remain blank.",
    ]
    for path in sorted(folder.glob("*/results.csv")):
        mode = path.parent.name.split("-")[-1]
        data = load(path)
        lines += ["", "## " + mode + f" · {len(data)} completed", ""]

        def nums(key, group=data):
            return [float(x[key]) for x in group if x.get(key)]

        if mode == "Calibration" and len(data) == 6:
            lines.append(
                "Calibration holds saved. Check reference.json for accepted endpoints."
            )
        if mode in ["Depth", "Tilt"]:
            depth = mode == "Depth"
            ref, key, err = (
                ("target_cm", "estimated_cm", "abs_error_cm")
                if depth
                else ("reference_deg", "estimate_deg", "abs_error_deg")
            )
            errors = nums(err)
            lines.append(
                f"Valid {len(errors)}/{len(data)}. Mean absolute error "
                + (
                    f"{st.mean(errors):.2f} " + ("cm" if depth else "degrees")
                    if errors
                    else "unavailable"
                )
            )
            if depth:
                lines.append(
                    f"Zone hits including rejected trials as misses: {int(sum(nums('correct')))}/{len(data)}."
                )
            else:
                lines.append(
                    f"Wrong direction or zero on valid nonzero angles: {sum(float(x[key]) * float(x[ref]) <= 0 for x in data if x[key] and float(x[ref]))}."
                )
            lines += [
                "",
                "|Reference|Valid|Mean|Sample SD|MAE|",
                "|---|---|---|---|---|",
            ]
            for target in sorted({x[ref] for x in data}, key=float):
                group = [x for x in data if x[ref] == target]
                v = nums(key, group)
                fmt = lambda x: "—" if x is None else f"{x:.2f}"
                lines.append(
                    f"|{target}|{len(v)}/{len(group)}|{fmt(st.mean(v) if v else None)}|{fmt(st.stdev(v) if len(v) > 1 else None)}|{fmt(st.mean(nums(err, group)) if v else None)}|"
                )
        if mode == "Pinch":
            lines.append(
                f"Clean cycles {int(sum(nums('pass')))}/{len(data)}. Tracking interruptions {int(sum(nums('tracking_interrupted')))}."
            )
            if nums("grip_min"):
                lines.append(
                    f"Observed range {min(nums('grip_min')):.1f} to {max(nums('grip_max')):.1f} percent."
                )
        if mode == "Controls":
            regular = [x for x in data if x["action"] != "hand_removed"]
            removed = [x for x in data if x["action"] == "hand_removed"]
            lines += [
                f"False closes {int(sum(nums('false_close', regular)))}/{len(regular)}. Successful removals {int(sum(nums('invalid_cleared', removed)))}/{len(removed)}.",
                "",
                "|Action|Frames accepted|Height grip span (pp)|Width grip span (pp)|Peak valid depth error vs 40 cm|",
                "|---|---|---|---|---|",
            ]
            for x in data:

                def val(k, x=x):
                    return f"{float(x[k]):.2f}" if x[k] else "—"

                depth = (
                    val("max_error_from_40")
                    if x["action"] in ("sideways_turn", "fingertips_toward_camera")
                    else "—"
                )
                lines.append(
                    f"|{x['action']}|{x['accepted']}/{x['total']}|{val('grip_range')}|{val('width_grip_range')}|{depth}|"
                )
        if mode == "Endurance":
            x = data[0]
            dt = float(x["end_s"]) - float(x["start_s"])
            lines.append(
                f"{dt:.2f} s, {(int(x['total']) - 1) / dt:.2f} FPS, {x['accepted']}/{x['total']} valid."
            )
    (folder / "Report.md").write_text("\n".join(lines))


if __name__ == "__main__":
    import sys

    report(Path(sys.argv[1]))


def plots(folder):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.2,
        }
    )
    for path in sorted(folder.glob("*/results.csv")):
        mode = path.parent.name.split("-")[-1]
        data = load(path)
        if mode in ("Depth", "Tilt"):
            ref, key, unit = (
                ("target_cm", "estimated_cm", "cm")
                if mode == "Depth"
                else ("reference_deg", "estimate_deg", "degrees")
            )
            pairs = [(float(r[ref]), float(r[key])) for r in data if r[key]]
            if not pairs:
                continue
            x, y = zip(*pairs)
            fig, (a, b) = plt.subplots(1, 2, figsize=(9, 4))
            a.scatter(x, y, color="#007665", alpha=0.65)
            a.plot([min(x), max(x)], [min(x), max(x)], "--", color="#aa5025")
            a.set(xlabel="Reference (" + unit + ")", ylabel="Estimate (" + unit + ")")
            b.scatter(x, [abs(i - j) for i, j in pairs], color="#007665")
            b.set(
                xlabel="Reference (" + unit + ")",
                ylabel="Absolute error (" + unit + ")",
            )
        elif mode == "Pinch":
            fig, a = plt.subplots(figsize=(9, 4))
            with open(folder / "frames.csv") as f:
                import math

                for k in range(1, len(data) + 1):
                    f.seek(0)
                    seq = [
                        r
                        for r in csv.DictReader(f)
                        if r["recording"] == "1"
                        and r["batch"] == str(int(path.parent.name[:2]))
                        and r["trial"] == str(k)
                    ]
                    a.plot(
                        [k + float(r["sec"]) / 4 for r in seq],
                        [float(r["grip"]) if r["grip"] else math.nan for r in seq],
                        color="#007665",
                    )
            a.axhspan(20, 35, color="#e8ae6d", alpha=0.3)
            a.set(
                xlabel="Cycle number and fraction of 4-second window",
                ylabel="Opening (%)",
            )
        elif mode == "Controls":
            fig, a = plt.subplots(figsize=(9, 4))
            for key, label, shift in [
                ("grip_range", "Height", -0.18),
                ("width_grip_range", "Width", 0.18),
            ]:
                a.bar(
                    [int(r["trial"]) + shift for r in data],
                    [float(r[key]) if r[key] else float("nan") for r in data],
                    0.36,
                    label=label,
                )
            a.legend()
            a.set(
                xlabel="Interference trial",
                ylabel="Accepted grip range (percentage points)",
            )
        else:
            continue
        fig.tight_layout()
        fig.savefig(path.parent / "measurements.png", dpi=150)
        plt.close(fig)
