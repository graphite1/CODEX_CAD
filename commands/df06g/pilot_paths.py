"""Estimate open spans at the bore centre lines in actual ECC2 / M83 paths.

The A coupons & Frame are at .15 and B & Cowl at .12 on the same plate.
Select the closest local mid-layer rather than the slicer's global Z increment.
Only the rotated CC2 placement in elegoo.py is supported.
"""

import csv
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import trimesh

from elegoo import STANDARD, TRIAL
from path_check import sample
from stock import shell


def segments(data, i):
    w = data.rindex(b";WIDTH:", 0, i) + 7
    width = float(data[w : data.index(b"\n", w)])
    x = y = None
    result = []
    for line in data[i : data.find(b";LAYER_CHANGE", i)].splitlines():
        if line.startswith(b";WIDTH:"):
            width = float(line[7:])
        if line.startswith(b"G1 "):
            a, b = x, y
            e = 0.0
            for s in line[3:].split():
                k = s[:1]
                if k == b";":
                    break
                if k == b"X":
                    x = float(s[1:])
                if k == b"Y":
                    y = float(s[1:])
                if k == b"E":
                    e = float(s[1:])
            if e > 0 and a is not None and b is not None and (x != a or b != y):
                result.append([a, b, x, y, width])
    return np.array(result)


def seats(root):
    for i, d in enumerate((4.4, 4.5, 4.6, 4.7)):
        for part, depth in (("5A", 6.68), ("5B", 6.71)):
            yield TRIAL, part, part, d, [17 + 13 * i, 0, 5.75], [0, 1, 0], depth
    m = trimesh.load_mesh(root / "Assembly" / "Free_Cowl.stl")
    rot = trimesh.transformations.rotation_matrix(math.pi / 2 - math.atan(shell.ANGLE), [1, 0, 0])
    rot = trimesh.transformations.rotation_matrix(math.pi / 2, [0, 0, 1]) @ rot
    low = m.apply_transform(rot).bounds[0]
    for seat in csv.DictReader((root / "Tests" / "L46-Seats.csv").open()):
        point = np.array([float(seat[k + "_mm"]) for k in "xyz"])
        normal = np.array([int(seat["dir_" + k]) for k in "xyz"])
        if seat["host"] == "Cowl":
            point = rot[:3, :3] @ point - low
            normal = np.rint(rot[:3, :3] @ normal)
        else:
            point += np.array([46.24, 19.22, 8])
        yield STANDARD, seat["host"], seat["joint"], 4.6, point, normal, float(seat["depth_mm"])


def run(root, run_dir):
    rows = []
    cache = {}
    prev = None
    for job, part, seat, pilot, local, normal, depth in seats(root):
        if prev != job:
            data = (run_dir / job / "plate_1.gcode").read_bytes()
            assert b"\nM83" in data and b"; extruder_offset = 0x1.5\n" in data
            offsets = {float(t[1]): t.end() for t in re.finditer(rb"\n;Z:([.\d]+)\n", data)}
            cfg = json.loads((root / "Elegoo" / job / "plate.json").read_text())["plates"][0]["objects"]
            prev = job
        (obj,) = [o for o in cfg if Path(o["path"]).stem.endswith("-" + part)]
        center = np.array(local) + [obj["pos_x"][0], obj["pos_y"][0] - 1.5, 0]
        h = float(obj["print_params"]["layer_height"])
        z = round(0.2 + h * round((center[2] - 0.2 + h / 2) / h), 3)
        if (job, z) not in cache:
            cache[job, z] = segments(data, offsets[z])
        holes, floor = sample(cache[job, z], center, normal, depth, part in ("5B", "Cowl"))
        print(seat, pilot, z, np.round(holes, 4), floor, flush=True)
        key = "5B" if part == "Cowl" else "5A" if part == "Frame" else part
        ref = next((r[6:9] for r in rows if r[2] == key and r[3] == pilot), holes)
        dev = max(abs(a - b) for a, b in zip(holes, ref))
        rows.append(
            [
                job,
                part,
                seat,
                pilot,
                z,
                round(z - h / 2 - center[2], 5),
                *(round(v, 4) for v in holes),
                floor,
                round(dev, 4),
            ]
        )
    assert len(rows) == 19
    with (root / "Tests" / "PilotPaths.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "plate",
                "part",
                "joint",
                "hole_mm",
                "top_z",
                "layer_center_offset_mm",
                "span_25_mm",
                "span_50_mm",
                "span_75_mm",
                "min_blind_floor_traces",
                "max_sample_diameter_change_from_strip_mm",
            ]
        )
        w.writerows(rows)
    assert all(
        (r[9] == "" or r[9] >= 2) and max(abs(v - r[3]) for v in r[6:9]) < 0.1 and r[-1] < 0.1 for r in rows
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
