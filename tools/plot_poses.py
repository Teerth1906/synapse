"""Plot the three measured holds at the same scale. No model or camera required."""

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
with (ROOT / "experiments/03-tracking/poses.csv").open() as f:
    holds = {row["trial"]: row for row in csv.DictReader(f)}
names = {"A1": "40 cm, straight", "B1": "60 cm, straight", "C1": "40 cm, turned 45°"}
chains = [
    [0, 1, 2, 3, 4],
    [0, 5, 6, 7, 8],
    [5, 9, 10, 11, 12],
    [9, 13, 14, 15, 16],
    [13, 17, 18, 19, 20],
    [17, 0],
]


def points(row):
    return [(float(row[f"x{i}"]), float(row[f"y{i}"])) for i in range(21)]


def span(axis):
    return max(axis) - min(axis)


scale = min(
    min(276 / span(x), 285 / span(y))
    for x, y in (zip(*points(holds[k])) for k in names)
)
svg = [
    '<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="442" viewBox="0 0 1080 442">',
    "<title>Three recorded hand poses at the same scale</title>",
    '<rect width="1080" height="442" fill="#132329" rx="10"/>',
    '<g fill="#e6f3ef" font-family="monospace" font-size="18">',
]
for panel, (key, title) in enumerate(names.items()):
    row = holds[key]
    raw = points(row)
    xs, ys = zip(*raw)
    dx = 180 - (min(xs) + max(xs)) * scale / 2
    dy = 205 - (min(ys) + max(ys)) * scale / 2
    pts = [(x * scale + dx, y * scale + dy) for x, y in raw]
    svg.append(f'<g transform="translate({360 * panel} 0)">')
    if panel:
        svg.append('<path d="M0 24V418" stroke="#365058"/>')
    svg.append(
        f'<text x="24" y="37" fill="#ffbf76">{key}</text><text x="74" y="37">{title}</text>'
    )
    for chain, color, width in [(c, "#a5c4c8", 3) for c in chains] + [
        ([0, 9], "#56dace", 5),
        ([5, 17], "#ffbf76", 5),
    ]:
        path = " ".join(f"{pts[i][0]:.1f},{pts[i][1]:.1f}" for i in chain)
        svg.append(
            f'<polyline points="{path}" stroke="{color}" stroke-width="{width}" fill="none" stroke-linejoin="round"/>'
        )
    for x, y in pts:
        svg.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.7" fill="#e6f3ef" stroke="#132329" stroke-width="1.5"/>'
        )
    for x, k, color in [(24, "width", "#ffbf76"), (178, "height", "#56dace")]:
        svg.append(
            f'<text x="{x}" y="387" fill="{color}">{k[0].upper()} {float(row[k]):.1f} px</text>'
        )
    svg.append(f'<text x="24" y="418">W/H   {float(row["ratio"]):.3f}</text></g>')
svg.append("</g></svg>")
(ROOT / "experiments/poses.svg").write_text("\n".join(svg) + "\n")
