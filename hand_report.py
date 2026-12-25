"""Combine measured sessions without treating unrun tests as passes."""

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "hand-runs"
ROOT.mkdir(exist_ok=True)
lines = [
    "# Synapse 03 · Live results",
    "",
    "Only finished trials appear. Each session folder contains the underlying data.",
    "",
]


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


for path in sorted(ROOT.glob("*/summary.csv")):
    rows = read(path)
    mode = path.parent.name.split("-")[-1]
    lines += [
        "## " + path.parent.name,
        "",
        "|Trial|Delivered|Frames|Usable|FPS|Usable %|",
        "|---|---|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(
            f"|{r['trial']}|{r['actual']}|{r['frames']}|{r['usable']}|{float(r['fps']):.2f}|{float(r['usable_pct']):.2f}|"
        )
    lines += [""]
    if mode == "motion":
        lines.append(
            f"FPS change from preview-off baseline (positive = reduction): {float(r['fps_reduction_pct']):.2f}%. Target of 25 FPS and 95% usable: "
            + (
                "met"
                if float(r["fps"]) >= 25 and float(r["usable_pct"]) >= 95
                else "missed"
            )
        )
    if mode == "steady":
        if int(r["valid_samples"]) == 10:
            lines.append(
                "Ten samples. CV (%) for width, height, ratio: "
                + ", ".join(
                    f"{float(r[k + '_cv']):.2f}" for k in ["width", "height", "ratio"]
                )
                + ". RMS landmark motion (% of mean width): "
                + f"{float(r['rms_jitter_pct_width']):.2f}"
                + "."
            )
        else:
            lines.append("Incomplete detections. Repeat stationary test.")
    if mode == "recovery":
        lines.append(
            f"Absent on cue: {sum(x['loss_detected'] == 'True' for x in rows)} of {len(rows)}. Cue to detection under one second: {sum(bool(x['cue_to_detection_s']) and float(x['cue_to_detection_s']) < 1 for x in rows)}. Includes human movement."
        )
    if mode == "environment" and len(rows) == 12:
        rates = [float(x["usable_pct"]) for x in rows]
        lowest = [x["trial"] for x in rows if float(x["usable_pct"]) == min(rates)]
        lines.append(
            "All trials tied on availability."
            if len(lowest) == len(rows)
            else "Lowest availability: " + ", ".join(lowest)
        )
    if mode == "poses" and len(rows) == 9:
        poses = read(path.parent / "poses.csv")
        lines += [
            "|Pose|Measure|Manual|Automated|Abs. difference %|Manual CV %|Auto CV %|",
            "|---|---|---:|---:|---:|---:|---:|",
        ]
        for x in read(path.parent / "comparison.csv"):
            lines.append(
                "|"
                + x["pose"]
                + "|"
                + x["metric"]
                + "|"
                + "|".join(
                    f"{float(x[k]):.3f}"
                    for k in [
                        "manual",
                        "automatic",
                        "difference_pct",
                        "manual_cv",
                        "auto_cv",
                    ]
                )
                + "|"
            )
        gap = min(float(x["ratio"]) for x in poses[:6]) - max(
            float(x["ratio"]) for x in poses[6:]
        )
        lines += [
            "",
            f"Minimum straight ratio minus maximum turned ratio = {gap:.3f}. A positive gap separates this sample only.",
        ]
    lines += [""]
(ROOT / "Results.md").write_text("\n".join(lines))
print(ROOT / "Results.md")
