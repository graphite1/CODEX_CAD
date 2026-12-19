"""Kinematics and clearance. ArmTest.csv covers the flexible shell. Requires check_kc.py.
The handset enters top end first. Side buttons are conservative bounds."""

import csv
import sys
from pathlib import Path

import cadquery as cq

from kc_s603 import PAD, B, dummy, ratio, wing
from kc_s603_side import FACE, beam_vertices

p = Path(sys.argv[1])
travel = [float(r["lift_mm"]) for r in csv.DictReader((p / "Travel.csv").open())]
assert len(travel) == 663


def out(name, cols, rows):
    with (p / name).open("w") as f:
        w = csv.writer(f)
        w.writerow(cols.split())
        w.writerows(rows)


def at(pts, h):
    return [
        x + (q - x) * (h - z) / (r - z)
        for (x, z), (q, r) in zip(pts, pts[1:] + pts[:1])
        if min(z, r) <= h <= max(z, r) and z != r
    ]


def minx(pts, lo, hi):
    return min([FACE] + [x for x, z in pts if lo <= z <= hi] + at(pts, lo) + at(pts, hi))


rows = []
grip = []
for mode in ("Soft", "Firm"):
    for width in (75.0, 76.0, 77.0):
        m = []
        for t in travel:
            shift = 1.5 + t * ratio
            delta = max(0.0, width / 2 - PAD - shift)
            pts = beam_vertices(delta, mode)
            blue = minx(pts, 25 + t, 56 + t) + shift - 41.50
            side = minx(pts, 62 + t, 103 + t) + shift - width / 2 - 1.50
            m.append(min(blue, side))
            rows.append([mode, width, t, round(delta, 5), round(blue, 5), round(side, 5)])
        d = round(width / 2 - PAD - 1.5, 6)
        r = [mode, width, d, round(d / ratio, 4), round(min(m), 4)]
        print(r, flush=True)
        grip.append(r)
        assert min(m) > 0.3
out("GripRange.csv", "jaw waist_mm deflection_mm lift_to_clear_mm min_arm_to_key_mm", grip)
out("ButtonTravel.csv", "jaw waist_mm lift_mm deflection_mm gap_blue_mm gap_buttons_mm", rows)


def vol(a, b):
    return sum(abs(v.Volume()) for v in a.intersect(b).Solids())


def read(name):
    return cq.importers.importStep(str(p / "STEP" / (name + ".step"))).val()


# Independent solid checks of the fixed bridges, including passage of the
# largest bumper while inserting, and the blue keys at full opening.
checks = []


def check(part, a, test, b):
    v = vol(a, b)
    print(part, test, round(v, 5), flush=True)
    checks.append([part, test, round(v, 7)])
    assert v < 1e-5


for k in ("Frame", "Frame-13"):
    q = read(k)
    thick = 13.0 if k.endswith("13") else 14.0
    check(k, q, "insertion_bumpers", B(-40.25, 40.25, -thick / 2, thick / 2, -0.55, 280))
    check(k, q, "insertion_keys", B(-41.5, 41.5, -6.0, 6.0, 24.45, 280.0))
    check(k, q, "seated", dummy(77.0, thick))
# Approximate a 20 mm diameter thumb at the centre of the button, with
# the button held in its most inward position over the entire travel.
thumb = cq.Solid.makeSphere(10.0, (50.35, -17.85, 112.1), angleDegrees1=-90, angleDegrees2=90)
for k in ("Frame", "Cowl"):
    check(k, read(k), "thumb", thumb)
for mode in ("Firm", "Soft"):
    for t in (0.0, 8.0, 16.0):
        a = wing(mode, t, 76).translate((ratio * t, 0, 0))
        check(mode, a, "thumb_" + str(t), thumb)
        if t == 16.0:
            check(mode, a, "insertion", B(-40.25, 40.25, -7, 7, 16, 280))
            check(mode, a, "all_keys", B(-41.5, 41.5, -6, 6, 41, 280))
out("ButtonSolid.csv", "part test intersection_mm3", checks)
