"""Optional pull-test blank. Pocket toward bed +Z, head enters first.
Use the finished holster's PETG profile. No extra item is fitted to the holder.
"""

import csv
import sys
from pathlib import Path

import cadquery as cq
import trimesh

from kc_s603 import B, base, dummy, join, minus, pair


def blank(t):
    h = t * 0.5
    q = dummy(thick=t, keys=False)
    # Sloping undersides avoid supports on the mock side switches.
    for z0, z1, x in [(25.0, 56.0, 41.5), (62.0, 103.0, 39.5)]:
        lug = base.xy([(36, -6), (x - 3.6, -6), (x, -2.4), (x, 5.4), (x - 0.6, 6), (36, 6)], z0, z1)
        q = join(q, *pair(lug))
    well = base.roundedge(B(-27, 27, -h + 2.6, h + 2, 18, 134), 6, "|Y")
    eye = base.cutslot(-4.0, 150.0, 4.0, 150.0, 4.0, -h - 1, h + 1)
    arrow = base.P(
        [(-6, 10), (-2.3, 10), (-2.3, 15), (2.3, 15), (2.3, 10), (6, 10), (0, 3.7)], h - 0.78, h + 1
    )
    plane = cq.Plane(origin=(0, h - 0.75, 140.0), xDir=(-1, 0, 0), normal=(0, 1, 0))
    tag = (
        cq.Workplane(plane)
        .text("76 / " + str(t), 5.1, 1.35, font="DejaVu Sans", kind="bold", combine=True)
        .val()
    )
    return minus(q, well, eye, arrow, tag)


def build(dest):
    root = Path(dest) / "TestPhone"
    root.mkdir(exist_ok=True, parents=True)
    rows = []
    for t in [13, 14]:
        q = blank(t)
        assert q.isValid() and len(q.Solids()) == 1
        extra = sum(abs(s.Volume()) for s in q.cut(dummy(thick=t)).Solids())
        assert extra < 1e-5, extra
        label = "Trial-" + str(t)
        q.exportStep(str(root / (label + ".step")))
        pr = base.for_print("Trial", q)
        fn = root / (label + ".stl")
        pr.exportStl(str(fn), 0.01, 0.07, relative=False)
        part = trimesh.load_mesh(fn)
        assert part.is_volume and part.is_watertight and part.body_count == 1 and part.unique_faces().all()
        assert abs(part.volume / q.Volume() - 1) < 1e-3
        assert max(abs(part.extents - [83, 162, t])) < 1e-4
        rows.append([label, *part.extents, round(q.Volume(), 2), extra])
        print(rows[-1], flush=True)
    with (root / "Check.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "name",
                "incl_keys_width_mm",
                "height_mm",
                "thickness_mm",
                "volume_mm3",
                "excess_over_test_envelope_mm3",
            ]
        )
        w.writerows(rows)


if __name__ == "__main__":
    build(sys.argv[1])
