"""Check the conclusions against the recorded trials without a camera."""

import csv
import statistics
import unittest
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "experiments"


def load(name):
    with (DATA / name).open() as file:
        return list(csv.DictReader(file))


class Measurements(unittest.TestCase):
    def test_width_ambiguity(self):
        widths = {r["Trial"]: float(r["Width px"]) for r in load("01-depth/manual.csv")}
        self.assertAlmostEqual(abs(widths["B1"] - widths["C3"]), 0.35, places=2)

    def test_sideways_ratio(self):
        rows = load("03-tracking/sideways.csv")
        self.assertEqual(len(rows), 119)
        ratios = [
            float(r["pinch"]) / float(r["width"]) for r in rows if float(r["sec"]) > 2.4
        ]
        self.assertEqual(len(ratios), 49)
        self.assertAlmostEqual(statistics.median(ratios), 7.45, places=2)
