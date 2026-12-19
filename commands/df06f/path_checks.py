"""Read the Slic3r-style absolute E extrusion of the four specified 220 mm plates.
Use only with the matching 3MF transforms and exported PrusaSlicer profiles.
This script does not send anything to a printer.
"""

import csv
import math
import re
import sys
from pathlib import Path

import numpy as np


def segments(path):
    x = y = z = e = 0.0
    tag = ""
    out = []
    for l in path.open():
        if l.startswith(";TYPE:"):
            tag = l[6:].strip()
        if l.startswith(";Z:"):
            z = float(l[3:])
        if l.startswith("G92 E0"):
            e = 0.0
        if not l.startswith("G1 "):
            continue
        a, b, c = x, y, e
        for code in l[3:].split():
            if code.startswith(";"):
                break
            if code.startswith("X"):
                x = float(code[1:])
            elif code.startswith("Y"):
                y = float(code[1:])
            elif code.startswith("E"):
                e = float(code[1:])
        if e > c and (x != a or y != b):
            k = 0 if tag == "Skirt/Brim" else (2 if tag.startswith("Support") else 1)
            out.append([z, a, b, x, y, k, e - c])
    return np.asarray(out)


def probe(arr, z, axis, pos, lo, hi):
    r = arr[np.abs(arr[:, 0] - z) < 0.075]
    i = axis + 1
    j = 2 - axis
    s = r[(r[:, i] < pos) != (r[:, i + 2] < pos)]
    levels = s[:, j] + (pos - s[:, i]) / (s[:, i + 2] - s[:, i]) * (s[:, j + 2] - s[:, j])
    sub = s[(levels >= lo) & (levels <= hi)]
    return int(sum(sub[:, 5] == 1)), int(sum(sub[:, 5] == 2))


probes = {
    "01-Solid": [
        ("Reset", "return strip", 3.35, 1, 147.326, 169.24, 170.80),
        ("Soft", "long spring", 3.35, 0, 71.80, 60.78, 64.16),
        ("Keeper", "tip", 3.35, 1, 86.306, 103.20, 109.25),
        ("Yoke", "limit strip", 3.35, 0, 73.63, 157.52, 158.93),
        ("Yoke", "tenon", 8.75, 1, 159.5, 56.44, 66.81),
        ("Follower", "cam pin", 2.30, 0, 115.5, 155.77, 160.85),
    ],
    "02-Flat": [
        ("Clip3", "clip shank", 12.8, 0, 158.2, 81.4, 85.10),
        ("Right", "pad section", 29.0, 1, 114.65, 150.31, 154.65),
        ("Left", "pad section", 29.0, 1, 114.65, 65.5, 69.79),
    ],
    "03-Drive": [
        ("Lift", "centre rib", 2.60, 1, 40.84, 152.72, 159.28),
        ("Lift", "short bridge A", 3.68, 1, 37.86, 152.72, 159.28),
        ("Lift", "short bridge B", 3.68, 1, 43.91, 152.72, 159.28),
        ("Lift", "shoe left skin", 9.68, 1, 186.0, 144.5, 146.15),
        ("Lift", "shoe right skin", 9.68, 1, 186.0, 165.85, 167.50),
        ("Cowl", "pinion bearing wall", 8.12, 0, 100.375, 134.2, 137.0),
    ],
    "04-Frame": [
        ("Frame", "guide crown", 47.15, 0, 144.42, 100.44, 102.28),
        ("Frame", "guide strip", 50.75, 0, 144.42, 100.94, 102.28),
        ("Frame", "stop strip first layer", 0.20, 1, 117.15, 108.27, 111.73),
        ("Frame", "stop strip", 0.95, 1, 117.15, 108.27, 111.73),
        ("Frame", "side chord", 140.15, 1, 112.30, 152.0, 158.0),
        ("Frame", "front chord", 140.15, 0, 144.81, 99.4, 103.88),
        ("Frame", "back chord", 140.15, 0, 144.81, 120.7, 124.95),
    ],
}


def save(root, name, cols, rows):
    with (root / (name + ".csv")).open("w") as f:
        w = csv.writer(f)
        w.writerow(cols.split())
        w.writerows(rows)


def inspect(root, source):
    rows = []
    stats = []
    for name, tests in probes.items():
        f = source / (name + ".gcode")
        text = f.read_text()

        def value(k, text=text):
            return re.search("^; " + re.escape(k) + " = (.*)$", text, re.MULTILINE).group(1)

        assert value("filament_diameter") == "1.75" and value("use_relative_e_distances") == "0"
        a = segments(f)
        vol = [sum(a[a[:, 5] == n, 6]) * math.pi * 0.875**2 * 0.001 for n in range(3)]
        pts = a[:, 1:5].reshape(-1, 2)
        lo = pts.min(0)
        hi = pts.max(0)
        assert min(lo) > 1 and max(hi) < 219 and abs(float(value("filament used [cm3]")) - sum(vol)) < 0.02
        stats.append(
            [
                name,
                vol[2] > 0,
                value("brim_width"),
                *np.round(vol, 4),
                round(sum(vol), 4),
                round(1.27 * sum(vol), 2),
                *np.round([*lo, *hi], 4),
                value("estimated printing time (normal mode)"),
            ]
        )
        for part, feature, z, i, p, b, c in tests:
            n, s = probe(a, z, i, p, b, c)
            print(name, part, feature, n, s, flush=True)
            assert n >= 3 and s == 0
            rows.append([name, part, feature, z, "XY"[i], p, b, c, n, s])
        assert not np.any(a[:, 5] == 2)
        if name == "03-Drive":
            # The two clear windows are empty immediately under the bridge layer.
            for y in [37.86, 43.91]:
                assert probe(a, 3.56, 1, y, 152.72, 159.28) == (0, 0)
                strand = a[
                    (np.abs(a[:, 0] - 3.68) < 0.01)
                    & (a[:, 1] > 152.72)
                    & (a[:, 1] < 159.28)
                    & ((a[:, 2] < y) != (a[:, 4] < y))
                    & (a[:, 5] == 1)
                ]
                assert sum(abs(strand[:, 4] - strand[:, 2]) > 10 * abs(strand[:, 3] - strand[:, 1])) >= 8
    save(
        root,
        "PlateSlice",
        "plate supports brim_width_mm brim_cm3 part_cm3 support_cm3 total_cm3 filament_g_at_1p27 xmin ymin xmax ymax duration",
        stats,
    )
    save(
        root, "Paths", "plate part feature layer_z plane at_xy from_mm to_mm model_paths support_paths", rows
    )


if __name__ == "__main__":
    inspect(Path(sys.argv[1]), Path(sys.argv[2]))
