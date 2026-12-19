"""Straight tool access in the assembly order. Coordinates and lengths in mm.

The head sweeps a cylinder from the outside to its seat. This also covers the
smaller screwdriver shaft. The grip is a separate cylinder, starting 45 mm
behind the head. The tapped member is checked with a pilot gauge because
cutting a thread intentionally displaces some of the wall. Static, rigid parts.
"""

import csv
import sys
from pathlib import Path

import cadquery as cq

import keeper as pivot
import print_frame as clip
from alignment import TRAVEL
from duraforce_mk6r import bolts, cyl
from kc_s603 import pose


def access(root):
    def step(name):
        return cq.importers.importStep(str(root / (name + ".step"))).val()

    names = [
        "Cowl",
        "Keeper",
        "Release",
        "Rotor",
        "Left",
        "Right",
        "Yoke",
        "Lift",
        "Follower",
        "Clip3",
        "Hatch",
        "Frame",
    ]
    parts = {name: step("STEP/" + name) for name in names}
    parts["Frame3"] = parts["Frame"]
    parts["Clip45"] = step("STEP/Clip45")
    moving = pose(parts, TRAVEL)
    opened = pose(parts, 16.0)
    rows = []

    def check(stage, point, assembly, tools, tapping, pilot):
        total = 0
        count = 0
        for role, tool in tools.items():
            for name, solid in assembly.items():
                body = pilot if name == tapping and role == "shank" else tool
                a, b = body.BoundingBox(), solid.BoundingBox()
                if any(
                    getattr(a, axis + "max") <= getattr(b, axis + "min")
                    or getattr(a, axis + "min") >= getattr(b, axis + "max")
                    for axis in "xyz"
                ):
                    continue
                count += 1
                v = sum(abs(s.Volume()) for s in solid.intersect(body).Solids())
                total += v
                assert v < 1e-5, (stage, point, role, name, v)
        assert count > 0 and total < 1e-5
        rows.append([stage, *(round(value, 4) for value in point), len(assembly), count, round(total, 7)])
        print(rows[-1], flush=True)

    # Slide in the common pivot from the left while both indexing keys remain.
    early = {k: q for k, q in moving.items() if k not in ("Frame", "Hatch", "Soft", "Clip")}
    early.update({k: step("Tools/STEP/" + k) for k in ("IndexLeft", "IndexRight")})
    x, y, z = -pivot.OUTER, pivot.PY0, pivot.PZ

    def along(start, end, radius):
        return pivot.pin(start, end, y, z, radius)

    check(
        "pivot_indexed",
        (x, y, z),
        early,
        {
            "grip": along(x - 150, x - 45, 12),
            "head": along(x - 60, x, 2.85),
            "shank": along(x, x + 30, 1.50),
            "clear": along(x, pivot.EAR, 1.50),
        },
        "Cowl",
        along(x, x + 30, 1.265),
    )
    axle = cq.Compound.makeCompound([along(x - 1.65, x, 2.85), along(x, x + 30, 1.50)])
    fixed = {"Axle": axle}

    def front(stage, assembly, high):
        for x, z in bolts:
            if (z > 58) != high:
                continue
            # Largest 90 degree head and furthest tip of the reference sizes.
            y = -25.72 + 3.48 - 3.36
            end = -25.72 + 3.48 - 3.0 + 16
            neck = y + 3.36 - 1.70
            cone = cq.Solid.makeCone(3.36, 1.70, neck - y, (x, y, z), (0, 1, 0))
            rod = cyl(x, z, 1.5, neck, end)
            check(
                stage,
                (x, y, z),
                {**assembly, **fixed},
                {
                    "grip": cyl(x, z, 12, y - 150, y - 45),
                    "head": cyl(x, z, 3.36, y - 60, y),
                    "cone": cone,
                    "shank": rod,
                },
                "Frame",
                cyl(x, z, 1.265, neck, end),
            )
            fixed["Flat_" + str(x)] = cq.Compound.makeCompound([cone, rod])

    front("upper", {k: q for k, q in moving.items() if k not in ("Clip", "Soft", "Hatch")}, True)
    # Both lip sizes use the same seating plane and hole centers.
    for variant in ("Clip3", "Clip45"):
        near = {k: q for k, q in moving.items() if k not in ("Clip", "Soft", "Hatch")}
        near[variant] = parts[variant]
        for x in (clip.X, -clip.X):
            y, z = clip.SEAT, clip.Z
            rod = cyl(x, z, 1.50, y - 8, y)
            check(
                variant,
                (x, y, z),
                {**near, **fixed},
                {
                    "grip": cyl(x, z, 12, y + 45, y + 150),
                    "head": cyl(x, z, 2.85, y, y + 60),
                    "shank": rod,
                },
                "Frame",
                cyl(x, z, 1.265, y - 8, y),
            )
            near["Button_" + str(x)] = cq.Compound.makeCompound([cyl(x, z, 2.85, y, y + 1.65), rod])
    fixed.update({k: t for k, t in near.items() if k.startswith("Button_")})
    front("lower", opened, False)
    assert len(rows) == 13
    with (root / "Tools" / "Access.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "operation",
                "x_mm",
                "y_mm",
                "z_mm",
                "placed_bodies",
                "intersections_checked",
                "unexpected_mm3",
            ]
        )
        w.writerows(rows)


if __name__ == "__main__":
    access(Path(sys.argv[1]))
