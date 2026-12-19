"""Countersunk M3. The nominal length includes the 90-degree head.
Two reference diameters are used to bound the depth of the conical seat."""

import csv
import math as m
import sys
from pathlib import Path

import cadquery as cq

from duraforce_mk6r import bolts, cyl

p = Path(sys.argv[1])
q = {
    k: cq.importers.importStep(str(p / "STEP" / (k + ".step"))).val()
    for k in ("Cowl", "Hatch", "Frame", "Release", "Rotor")
}


def vol(a, b):
    return sum(abs(s.Volume()) for s in a.intersect(b).Solids())


rows = []
for x, z in bolts:
    plate = "Cowl" if z > 58 else "Hatch"
    top = q[plate]
    for d in [6.0, 6.72]:
        r = d / 2
        y = -25.72 + 3.48 - r

        def cone(r0, r1, r=r, x=x, y=y, z=z):
            return cq.Solid.makeCone(r0, r1, r - 1.7, (x, y, z), (0, 1, 0))

        head = cone(r, 1.70)
        seat = cone(r + 0.04, 1.74).cut(head)
        seating = vol(top, seat) / seat.Volume()
        shank = cyl(x, z, 1.50, y + r - 1.70, y + 16)
        key = cyl(x, z, 1.52, -52, y)
        thread = vol(q["Frame"], shank) / (m.pi * (1.50**2 - 1.27**2))
        body = sum(
            vol(q[n], tool) for n in ("Hatch", "Cowl", "Release", "Rotor") for tool in (shank, head, key)
        )
        rows.append([x, z, d, round(body, 6), round(seating, 5), round(thread, 4), round(-9.15 - y - 16, 3)])
        print(rows[-1], flush=True)
with (p / "Mount.csv").open("w") as f:
    w = csv.writer(f)
    w.writerow(
        [
            "x_mm",
            "z_mm",
            "head_cone_diameter_mm",
            "overlap_mm3",
            "conical_seat_fraction",
            "equivalent_thread_mm",
            "tip_inset_mm",
        ]
    )
    w.writerows(rows)
assert all(
    body < 1e-5 and seat > 0.97 and thread > 2.80 and margin > 0.05
    for x, z, d, body, seat, thread, margin in rows
)

# A plain overlap-volume estimate of the thread length can hide a plug at
# the far end of a pilot. Check an independent central cylinder in both
# thickness variants, past the end of even the smallest reference head.
pilots = []
for variant in ("Frame", "Frame-13"):
    frame = (
        q["Frame"] if variant == "Frame" else cq.importers.importStep(str(p / "STEP" / "Frame-13.step")).val()
    )
    for x, z in bolts:
        limit = -9.17
        gauge = cyl(x, z, 1.265, -14.0, limit)
        obstruction = vol(frame, gauge)
        assert obstruction < 1.0e-5, (variant, x, z, obstruction)
        pilots.append(
            [variant, x, z, 2.53, limit, round(limit - (-25.72 + 3.48 - 3 + 16), 3), round(obstruction, 8)]
        )
with (p / "Pilot.csv").open("w") as f:
    w = csv.writer(f)
    w.writerow(["part", "x_mm", "z_mm", "gauge_d_mm", "end_y_mm", "beyond_longest_tip_mm", "obstruction_mm3"])
    w.writerows(pilots)
print("pilot cores", len(pilots), "clear")
