"""Test the two captive drive joints. A positive volume in a blocked test is intentional.
Displacements are relative to one adjacent part at a time, not accumulated tolerance.
"""

import csv
import sys
from math import atan2, cos, degrees, radians, sin
from pathlib import Path

import cadquery as cq
import numpy as np

import keeper as k
from duraforce_mk6r import mirror, yoke


def write(root, name, fields, rows):
    with (root / (name + ".csv")).open("w") as f:
        w = csv.writer(f)
        w.writerow(fields.split())
        w.writerows(rows)


def verify(root):
    def get(name):
        return cq.importers.importStep(str(root / "STEP" / (name + ".step"))).val()

    lift, foot, pin, lever, hatch = map(get, ["Lift", "Yoke", "Follower", "Keeper", "Hatch"])
    moves = []

    def test(subject, stop, t, part, wall, dx, dy, dz, blocking):
        collision = part.translate((dx, dy, dz)).intersect(wall)
        vol = sum(abs(b.Volume()) for b in collision.Solids())
        row = [subject, stop, round(t, 4), dx, dy, dz, "blocked" if blocking else "free", round(vol, 7)]
        print(*row, flush=True)
        moves.append(row)
        assert vol > 0.001 if blocking else vol < 1e-5, row

    for dx, dy, dz, hit in [
        (0.15, 0, 0, False),
        (-0.15, 0, 0, False),
        (0.2, 0, 0, True),
        (-0.2, 0, 0, True),
        (0, 0, -0.28, False),
        (0, 0, 0.05, True),
        (0, 0, -0.34, True),
        (0, 0.32, 0, True),
    ]:
        test("Yoke", "Lift", 0.0, foot, lift, dx, dy, dz, hit)
    for dx, dy, dz, hit in [
        (0, 0, 0.16, False),
        (0, 0, -0.16, False),
        (0, 0, 0.21, True),
        (0, 0, -0.21, True),
        (0, 0.25, 0, True),
        (0, -1.0, 0, True),
        (0, 0.15, 0, False),
        (0, -0.3, 0, False),
    ]:
        test("Follower", "Lift", 0.0, pin, lift, dx, dy, dz, hit)
    for t in [-0.55, 0.0, 3.2, 8.0, 12.0, 16.0]:
        stud = pin.translate((0, 0, t))
        arm = k.turn(lever, t)
        for sign, wall in [(1, arm), (-1, mirror(arm))]:
            for offset, blocked in [(0.37, False), (0.435, True)]:
                test("Follower", "Keeper", t, stud, wall, sign * offset, 0, 0, blocked)
        plate = (foot if t < 15.7 else yoke(t)).translate((0, 0, t))
        test("Yoke", "Hatch", t, plate, hatch, 0, -0.4, 0, True)
    write(root, "JointStops", "moving against stroke_mm dx_mm dy_mm dz_mm intended intersection_mm3", moves)
    rows = []
    for off in [0.0, 0.27, -0.27, 0.7, -0.7]:
        data = []
        for t in np.linspace(-0.55, 16.0, 663):
            a = k.angle(t, off)
            b = k.B0 * cos(a) + (k.A0 + t) * sin(a)
            h = (k.A0 + t) * cos(a) - k.B0 * sin(a)
            bearing = atan2(h - k.V, b - k.U) + a
            # Both sides of the arc. Positive means the contact point is on the retained circle.
            margin = k.CHORD - abs(k.R_PIN * cos(bearing - radians(k.FLAT)))
            data.append([degrees(bearing), margin])
        deg, dist = np.asarray(data).T
        assert min(dist) > 0.02
        rows.append([off, len(data), round(min(deg), 5), round(max(deg), 5), round(min(dist), 5)])
    write(root, "PinArc", "radial_offset_mm count min_deg max_deg retained_contact_to_flat_mm", rows)


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
