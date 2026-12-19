"""Measure the openings crossed by the model paths above the cam and release slots.
The roof is read from the slicer's extrusion lines. Gap sizes come from the
prior mesh layer at its mid-height. This check cannot predict sag or adhesion.
"""

import csv
import sys
from pathlib import Path

import numpy as np
import shapely as shp
import trimesh
from shapely.affinity import translate

from layer_checks import sections
from path_checks import segments


def layout(root):
    with (root / "Plates.csv").open() as f:
        return {r["stl"]: r for r in csv.DictReader(f)}


def windows(root, source):
    pos = layout(root)
    for part, first, step, levels in (
        ("Lift", 3.68, 0.12, [("slot_top", 156, 37.86, 1), ("slot_bottom", 156, 43.91, 1)]),
        ("Release", 4.25, 0.15, [("gate", 136.60, 47.565, 0)]),
    ):
        row = pos[part]
        model = trimesh.load_mesh(root / "STL" / (part + ".stl"))
        below = next(s for z, s in sections(model, step) if abs(z - (first - 1.5 * step)) < 1e-4)
        below = translate(below, float(row["x_min_mm"]), float(row["y_min_mm"]))
        a = segments(source / (row["plate"] + ".gcode"))
        a = a[(abs(a[:, 0] - first) < 0.001) & (a[:, 5] == 1)]
        for name, x, y, axis in levels:
            start = np.array([x, y])
            direction = np.eye(2)[axis]
            line = shp.LineString([start - 20 * direction, start + 20 * direction])
            gap = next(
                q for q in shp.get_parts(line.difference(below)) if q.distance(shp.Point(start)) < 1e-4
            )
            # Count the traces at a transverse section through the opening.
            width = 3.25 if part == "Lift" else 4.30
            origin = np.array([x, y])[axis]
            crossing = a[(a[:, axis + 1] < origin) != (a[:, axis + 3] < origin)]
            other = 1 - axis
            across = crossing[:, other + 1] + (origin - crossing[:, axis + 1]) * (
                crossing[:, other + 3] - crossing[:, other + 1]
            ) / (crossing[:, axis + 3] - crossing[:, axis + 1])
            selected = crossing[abs(across - start[other]) < width]
            assert len(selected) >= 10, (part, name, len(selected))
            lengths = np.abs(selected[:, 3:5] - selected[:, 1:3])
            angles = np.degrees(np.arctan2(lengths[:, other], lengths[:, axis]))
            assert gap.length < (4.3 if part == "Lift" else 12.2), gap.length
            assert np.max(angles) < 1, (part, name, angles)
            yield (
                (part, name, first, round(gap.length, 4), "XY"[axis], len(selected), round(max(angles), 4)),
                below,
                selected,
                gap,
            )


def audit(root, source):
    rows = [row for row, *_ in windows(root, source)]
    with (root / "Bridges.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "part",
                "opening",
                "layer_top_mm",
                "previous_centreline_gap_mm",
                "span_axis",
                "paths",
                "max_off_axis_deg",
            ]
        )
        w.writerows(rows)
    for row in rows:
        print(*row)


if __name__ == "__main__":
    audit(Path(sys.argv[1]), Path(sys.argv[2]))
