"""Generate a local session report using only recorded measurements."""

import csv
from statistics import median


def report(folder):
    def read(path):
        if not path.exists():
            return []
        with path.open() as f:
            return list(csv.DictReader(f))

    lines = [
        "# Synapse 04 · " + folder.name,
        "",
        "Virtual XY only. The camera columns are raw image coordinates. The preview is mirrored.",
        "",
    ]
    for file in sorted(folder.glob("calibration-*.csv")):
        rows = read(file)
        lines += ["## " + file.stem, "", "|Pose|X px|Y px|", "|---|---:|---:|"]
        for r in rows:
            lines.append(
                f"|{r['pose']}|{float(r['median_cx_px']):.2f}|{float(r['median_cy_px']):.2f}|"
            )
        lines.append("")
        if len(rows) == 5:
            x, y = [float(rows[0]["median_c" + axis + "_px"]) for axis in "xy"]
            gains = [
                float(r["median_cx_px"]) - x if i < 2 else float(r["median_cy_px"]) - y
                for i, r in enumerate(rows[1:])
            ]
            if gains[0] * gains[1] < 0 and gains[2] < 0 < gains[3]:
                lines += [
                    "Gain in units per pixel (left, right, up, down) · "
                    + ", ".join(f"{100 / abs(g):.3f}" for g in gains),
                    "",
                ]
            else:
                lines += ["Invalid endpoints. Repeat calibration.", ""]
    attempts = read(folder / "attempts.csv")
    for batch in dict.fromkeys(r["trial"].rsplit("-", 1)[0] for r in attempts):
        a = [r for r in attempts if r["trial"].rsplit("-", 1)[0] == batch]
        lines += ["## " + batch, ""]
        if batch.endswith(("practice", "scored")):
            hits = [r for r in a if r["result"] == "hit"]
            lines += [f"{len(hits)} hits from {len(a)} attempts."]
            if hits:
                lines += [
                    f"Median time on hits {median(float(r['seconds']) for r in hits):.3f} s."
                ]
            if batch.endswith("scored"):
                lines += [
                    "Incomplete"
                    if len(a) != 27
                    else "Passed"
                    if len(hits) >= 24
                    else "Below 24/27"
                ]
        if batch.endswith(("loss", "bounds")):
            lines += [
                f"{sum(r['result'] == 'pass' for r in a)} passes from {len(a)} attempts."
            ]
        lines += [
            "",
            "|Trial|Result|Seconds|Final error|Notes|",
            "|---|---|---:|---:|---|",
        ]
        for r in a:
            er = round(float(r["endpoint_error"]), 2) if r["endpoint_error"] else ""
            lines.append(
                f"|{r['trial']}|{r['result']}|{float(r['seconds']):.2f}|{er}|{r['notes']}|"
            )
        lines.append("")
    for r in read(folder / "performance.csv"):
        lines += [
            f"Performance · {float(r['fps']):.2f} FPS, {float(r['usable_pct']):.2f}% usable, {r['pauses']} pauses, max gap {float(r['max_ms']):.1f} ms.",
            "",
        ]
    filters = read(folder / "filters.csv")
    if filters:
        lines += [
            "## Filtering",
            "",
            "See filters.csv for errors and crossing times. Only complete sets are compared.",
            "",
        ]
        for alpha in (".5", ".2"):
            vals = [r for r in filters if float(r["alpha"]) == float(alpha)]
            j = [float(r["reduction_pct"]) for r in vals if r["reduction_pct"]]
            d = [float(r["delay_ms"]) for r in vals if r["delay_ms"]]
            if len(j) == 3 and len(d) == 5:
                raw = [
                    float(r["rms"])
                    for r in filters
                    if float(r["alpha"]) == 1 and r["rms"]
                ]
                smooth = [float(r["rms"]) for r in vals if r["rms"]]
                if len(raw) == len(smooth) == 3 and median(raw) > 0:
                    reduction = 100 * (1 - median(smooth) / median(raw))
                    lines += [
                        f"Alpha {alpha} · reduction in median RMS {reduction:.2f}%, median of per-hold reductions {median(j):.2f}%, median added delay {median(d):.2f} ms.",
                        "",
                    ]
    (folder / "Report.md").write_text("\n".join(lines))
