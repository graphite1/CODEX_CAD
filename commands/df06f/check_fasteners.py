"""Fastener access, bearing annuli and thread purchase. Plastic thread formation
is represented by the screw major diameter intersecting a printed pilot hole."""

import csv
import math
import sys
from pathlib import Path

import cadquery as cq

import duraforce_mk6r as d
import keeper as k
import print_frame as clip

root = Path(sys.argv[1])


def load(name):
    return cq.importers.importStep(str(root / "STEP" / (name + ".step"))).val()


def volume(a, b):
    return sum(abs(s.Volume()) for s in a.intersect(b).Solids())


def frac(a, b, r):
    return volume(a, b) / (0.05 * math.pi * (2.85**2 - r**2))


def tap(a, b):
    return volume(a, b) / (math.pi * (1.50**2 - 1.27**2))


rows = []


def report(name, size, part, bore, seat, depth, extra):
    print(name, part, bore, seat, depth, extra, flush=True)
    rows.append([name, size, part, round(bore, 6), round(seat, 5), round(depth, 4), extra])
    assert bore < 1e-5 and seat > 0.93 and depth > 3.0 and extra > 0.52


arm = load("Keeper")
for name in ("Cowl", "TestHead"):
    housing = load(name)
    y, z = k.PY0, k.PZ
    x = -k.OUTER

    def rod(i, j, r, y=y, z=z):
        return k.pin(i, j, y, z, r)

    end = x + 30
    thread = rod(k.EAR, end, 1.5)
    shaft = rod(x, k.EAR, 1.5)
    head = rod(x - 1.65, x, 2.85)
    driver = rod(x - 45, x - 1.65, 2.4)
    clear = sum(volume(housing, h) for h in (shaft, head, driver))
    # The bore is coaxial in all intermediate rotations.
    for a in [arm, d.mirror(arm), k.driver(), k.follower()]:
        for t in (-0.55, 0, 8, 16):
            b = a.translate((0, 0, t)) if a.BoundingBox().xmin < 0 < a.BoundingBox().xmax else k.turn(a, t)
            clear += volume(b, shaft)
    report(
        "pivot",
        "M3x30",
        name,
        clear,
        frac(housing, rod(x, x + 0.05, 2.85), 1.715),
        tap(housing, thread),
        round(k.OUTER - end, 3),
    )

frame = load("Frame")
for tag in ("Clip3", "Clip45"):
    q = load(tag)
    for x in (clip.X, -clip.X):

        def rod(a, b, r, x=x):
            return d.cyl(x, clip.Z, r, a, b)

        s = clip.SEAT
        head = rod(s, s + 1.65, 2.85)
        shaft = rod(s - 8, s, 1.5)
        driver = rod(s + 1.65, 50, 2.40)
        occupied = sum(volume(q, o) for o in [head, shaft, driver])
        contact = frac(q, rod(s - 0.05, s, 2.85), 1.73)
        report("clip " + str(x), "M3x8", tag, occupied, contact, tap(frame, shaft), round(s - 8 - 8.55, 3))
    # The complete clip can be seated axially with the phone removed.
    for travel in (0, 0.2, 0.45, 0.7, 1.0, 1.5, 2.0, 4.0, 10.0):
        overlap = volume(frame, q.translate((0, travel, 0)))
        assert overlap < 1e-5, (tag, travel, overlap)
with (root / "ExtraMount.csv").open("w") as f:
    w = csv.writer(f)
    w.writerow(
        [
            "location",
            "fastener",
            "part",
            "unintended_overlap_mm3",
            "head_annulus_fraction",
            "nominal_thread_mm",
            "remaining_length_to_surface_mm",
        ]
    )
    w.writerows(rows)
