"""Short PETG fit coupons from the upright frame and flat drive STEP.
Use 04 settings for Bridge, 03 for Sockets and 01 for Inserts. No rescaling.
"""

import csv
import shutil
import sys
from pathlib import Path

import cadquery as cq
import trimesh

from kc_s603 import B, for_print
from plates import build


def make(root):
    d = root / "Checks"
    for name in ["STEP", "STL"]:
        (d / name).mkdir(parents=True, exist_ok=True)
    rows = []

    def load(n):
        return cq.importers.importStep(str(root / "STEP" / (n + ".step"))).val()

    frame = load("Frame")
    lift = load("Lift")
    for name, part, window in [
        ("TestStop", "Frame", B(-7, 7, -18, 17, -9, 1.45)),
        ("TestTruss", "Frame", B(29.65, 49, -18, 17, 106.60, 137.0)),
        ("TestLower", "Lift", B(-11, 11, -20, -11, 30.5, 45.0)),
        ("TestUpper", "Lift", B(-5, 5, -20, -8, 126.0, 152.0)),
    ]:
        q = (frame if part == "Frame" else lift).intersect(window).clean()
        assert q.isValid() and len(q.Solids()) == 1
        q.exportStep(str(d / "STEP" / (name + ".step")))
        s = for_print(part, q)
        file = d / "STL" / (name + ".stl")
        s.exportStl(str(file), 0.012, 0.075, relative=False)
        m = trimesh.load_mesh(file)
        assert m.is_volume and m.body_count == 1 and m.unique_faces().all()
        assert abs(m.volume / s.Volume() - 1) < 0.001
        b = q.BoundingBox()
        rows.append(
            [name, part, *[round(v, 4) for v in (b.xmin, b.ymin, b.zmin)], *m.extents, round(m.volume, 4)]
        )
        print(rows[-1], flush=True)
    with (d / "Extraction.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(
            ["name", "source", "min_x", "min_y", "min_z", "width", "depth", "height", "stl_volume_mm3"]
        )
        w.writerows(rows)
    for part in ("Follower", "Yoke"):
        shutil.copyfile(root / "STL" / (part + ".stl"), d / "STL" / (part + ".stl"))
    build(
        d,
        {
            "Bridge": [("TestStop", 0, 0), ("TestTruss", 33, 0)],
            "Sockets": [("TestLower", 0, 0), ("TestUpper", 36, 0)],
            "Inserts": [("Follower", 0, 0), ("Yoke", 40, 2)],
        },
        destination=d,
    )


if __name__ == "__main__":
    make(Path(sys.argv[1]))
