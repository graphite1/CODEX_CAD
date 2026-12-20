"""Cross-check native external bridges with cross sections of the prior layer.

A G1 may be longer than the actual space between supports. Report the longest
straight run over open space in each external bridge, ignoring anchoring and
spans that rest on the previous solid. Does not simulate sag, infill or cooling.
"""

import csv
import json
import re
import sys
from pathlib import Path

import numpy as np
import shapely as shp
import trimesh

from elegoo import STANDARD, TRIAL

sys.path.append(str(Path(__file__).resolve().parents[1] / "df06f"))
from layer_checks import sections


def bridges(file):
    data = file.read_bytes()
    for entry in re.finditer(rb";TYPE:Bridge\n", data):
        at = entry.start()
        k = data.rindex(b";Z:", 0, at) + 3
        height = float(data[k : data.index(b"\n", k)])
        # Include the approach before every bridge, even when other moves intervene.
        stop = data.index(b";TYPE:", entry.end())
        block = data[max(at - 2400, 0) : stop]
        start = min(at, 2400)
        x = y = None
        for move in re.finditer(rb"^G1 ([^;\n]+)", block, re.MULTILINE):
            words = {s[0]: float(s[1:]) for s in move[1].split() if s[:1] in (b"X", b"Y", b"E")}
            a, b = x, y
            x = words.get(88, x)
            y = words.get(89, y)
            if move.start() < start or words.get(69, 0.0) <= 0 or (x == a and y == b):
                continue
            assert None not in (a, b, x, y)
            yield height, np.array([[a, b], [x, y]])


def inspect(root, job, run):
    folder = root / "Elegoo" / job
    objects = json.loads((folder / "plate.json").read_text())["plates"][0]["objects"]
    path = run / job / "plate_1.gcode"
    moves = list(bridges(path))
    ctr = 0
    for obj in objects:
        f = Path(obj["path"])
        step = float(obj["print_params"]["layer_height"])
        mesh = trimesh.load_mesh(f)
        xy = np.array([obj["pos_x"][0], obj["pos_y"][0] - 1.50])
        trips = {}
        for z, pts in moves:
            q = pts - xy
            if q.min() >= -0.5 and np.all(q <= mesh.extents[:2] + 0.5):
                trips.setdefault(z, []).append(q)
                ctr += 1
        islands = 0
        footprint = 0
        worst = []
        prev = None
        for i, (center, polygon) in enumerate(sections(mesh, step)):
            if not i:
                footprint = polygon.area
            else:
                islands += sum(1 for p in shp.get_parts(polygon) if p.area > 0.002 and shp.disjoint(p, prev))
                top = round(0.2 + i * step, 3)
                if top in trips:
                    open_spans = shp.get_parts(shp.difference(shp.linestrings(trips.pop(top)), prev))
                    if len(open_spans):
                        ss = max(open_spans, key=lambda p: p.length)
                        worst.append((round(ss.length, 3), top))
            prev = polygon
        assert not trips, trips.keys()
        length, level = max(worst, default=(0, 0))
        row = [job, f.stem, round(footprint, 2), islands, length, level]
        print(*row, flush=True)
        yield row
    assert ctr == len(moves), (ctr, len(moves))


if __name__ == "__main__":
    root, run = map(Path, sys.argv[1:])
    rows = [r for name in (TRIAL, STANDARD) for r in inspect(root, name, run)]
    with (root / "Tests" / "Spans.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "plate",
                "object",
                "first_section_mm2",
                "detached_sections_over_0.002_mm2",
                "longest_external_bridge_gap_mm",
                "gap_at_z_mm",
            ]
        )
        w.writerows(rows)
    assert not any(r[3] for r in rows)
