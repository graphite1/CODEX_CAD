"""Verify staged assembly access on a common approach axis, plus hatch seating."""

import csv
import math as m
import sys
from pathlib import Path

import cadquery as cq

from duraforce_mk6r import RI
from kc_s603 import frame, pose

p = Path(sys.argv[1])
q = {
    k: cq.importers.importStep(str(p / "STEP" / (k + ".step"))).val()
    for k in [
        "Cowl",
        "Hatch",
        "Left",
        "Right",
        "Rotor",
        "Clip3",
        "Keeper",
        "Lift",
        "Yoke",
        "Follower",
        "Release",
    ]
}
q["Frame3"] = frame(3.45)
stroke = RI * m.pi / 3
parts = pose(q, stroke, 0)


def may(a, b):
    b1, b2 = a.BoundingBox(), b.BoundingBox()
    return all(
        getattr(b1, k + "max") > getattr(b2, k + "min") and getattr(b2, k + "max") > getattr(b1, k + "min")
        for k in "xyz"
    )


done = ["Cowl"]
rows = []


def place(k, others, offsets):
    for dy in offsets:
        a = parts[k].translate((0, dy, 0))
        for j in others:
            b = parts[j]
            if not may(a, b):
                continue
            vol = sum(abs(x.Volume()) for x in a.intersect(b).Solids())
            if vol > 1e-5:
                print("overlap", k, j, dy, vol, flush=True)
            rows.append([k, j, dy, round(vol, 7)])
    print("done", k, flush=True)


# Lay the followers into the slots from opposite sides before entering the cover.
pins = []
for dx in [17.0, 13.0, 10.0, 7.0, 5.0, 4.0, 3.0, 2.0, 1.0, 0.5, 0.0]:
    plug = parts["Follower"].translate((dx, 0, 0))
    v = sum(abs(x.Volume()) for x in plug.intersect(parts["Lift"]).Solids())
    pins.append(["Follower", dx, round(v, 8)])
    assert v < 1e-5
for name, sgn in [("KeeperR", 1), ("KeeperL", -1)]:
    for dx in [11.0, 9.0, 6.0, 4.0, 2.0, 1.0, 0.5, 0.0]:
        a = parts[name].translate((sgn * dx, 0, 0))
        v = sum(abs(x.Volume()) for n in ["Lift", "Follower"] for x in a.intersect(parts[n]).Solids())
        pins.append([name, sgn * dx, round(v, 8)])
        assert v < 1e-5
with (p / "FollowerPath.csv").open("w") as fp:
    w = csv.writer(fp)
    w.writerow(["cam", "offset_X_mm", "overlap_mm3"])
    w.writerows(pins)
for k in ["Release", "Reset", "Right", "Left", "R", "L", "Yoke", "Lift", "Frame", "Clip"]:
    ds = (
        [38, 30, 24, 20, 16, 12, 10, 8, 6, 4, 3, 2, 1.5, 1, 0.5, 0]
        if k == "Frame"
        else [14, 10, 8, 6, 4, 2, 1, 0.5, 0]
    )
    place(k, done, ds)
    if k == "Lift":
        # Rigidly carry the two pawls alongside the lift at this angle.
        for h in ("KeeperR", "KeeperL", "Follower"):
            place(h, done, [38, 30, 24, 20, 16, 14, 10, 8, 6, 4, 3, 2, 1, 0.5, 0])
        done += ["KeeperR", "KeeperL", "Follower"]
    done.append(k)
# Main spring seats and the cover closes from the other side.
place("Soft", done, [-10, -5, -3, -2, -1, -0.5, 0])
place("Hatch", done + ["Soft"], [-8, -4, -2, -1, -0.5, 0])
with (p / "AssemblyPath.csv").open("w") as fp:
    w = csv.writer(fp)
    w.writerow(["added", "stationary", "remaining_offset_Y_mm", "intersection_mm3"])
    w.writerows(rows)
assert all(v < 1e-5 for a, b, x, v in rows)
