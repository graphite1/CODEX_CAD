"""Sweep the screwdriver handle, head and shank along the actual assembly axes.

The shaft fits inside the sweep of the head. The M3 envelope enters the smooth
clearance bore of a schematic insert, so no pilot gauge or tapping is assumed.
The clip is fitted before putting in the lower panel. All distances are mm.
"""

import csv
import sys
from pathlib import Path

import cadquery as cq

import assembly
import hardware
from insert_model import Plan
from stock import TRAVEL


def check(root, group, plan=None, out=None):
    plan = plan or Plan(group)
    q = assembly.parts(root, plan)
    tmp = assembly.pose(q, TRAVEL)
    opened = assembly.pose(q, 16.0)
    seats = {j.name: j for j in hardware.joints(plan)}
    fixed = {"Core_" + n: hardware.brass(plan, j) for n, j in seats.items()}
    rows = []

    def sweep(name, stage, body, fastened):
        j = seats[name]
        if name.startswith("F"):
            # One volume bounds both the farthest tip and widest head.
            s = -25.72 + 3.48 - 3.36 - j.center[1]
            e = s + 3.36 - 1.70
            cone = cq.Solid.makeCone(3.36, 1.7, e - s, j.at(s), j.vector)
            tools = [j.rod(12, s - 150, s - 45), j.rod(3.36, s - 60, s), cone, j.rod(1.5, e, s + 0.36 + 16)]
        elif name.startswith("R"):
            s = -4.50
            tools = [j.rod(12, s - 150, s - 45), j.rod(2.85, s - 60, s), j.rod(1.5, s, s + 8)]
        else:
            s = plan.ear - plan.axle_start
            tools = [j.rod(12, s + 45, s + 150), j.rod(2.85, s, s + 60), j.rod(1.50, s - 30, s)]
        obj = {**body, **fastened}
        checks = 0
        hit = 0.0
        for i, gauge in enumerate(tools):
            a = gauge.BoundingBox()
            for key, solid in obj.items():
                b = solid.BoundingBox()
                if any(
                    getattr(a, k + "max") <= getattr(b, k + "min")
                    or getattr(a, k + "min") >= getattr(b, k + "max")
                    for k in "xyz"
                ):
                    continue
                checks += 1
                vol = hardware.overlap(solid, gauge)
                assert vol < 1.0e-5, (name, stage, i, key, vol)
                hit += vol
        assert checks > 0 and hit < 1.0e-5
        rows.append(
            [plan.code, stage, name, *[round(x, 4) for x in j.at(s)], len(obj), checks, round(hit, 7)]
        )
        fastened["M3_" + name] = hardware.screw(plan, j)
        print(rows[-1], flush=True)

    p = {k: q for k, q in tmp.items() if k not in ("Hatch", "Soft", "Clip")}
    early = {k: q for k, q in p.items() if k != "Frame"}
    for k in ("IndexLeft", "IndexRight"):
        early[k] = assembly.solid(root / "Tools" / "STEP", k)
    first = {"Core_P1": fixed["Core_P1"]}
    sweep("P1", "pivot_indexed", early, first)
    fixed["M3_P1"] = first["M3_P1"]
    for i in (5, 6, 7, 8):
        sweep("F" + str(i), "upper", p, fixed)
    for k in ("Clip45", "Clip3"):
        both = fixed.copy()
        for i in (1, 2):
            sweep("R" + str(i), k, {**p, k: q[k]}, both)
    for i in (1, 2, 3, 4):
        sweep("F" + str(i), "lower", opened, both)

    assert len(rows) == 13
    path = out or root / "Tests" / group
    path.mkdir(exist_ok=True, parents=True)
    with (path / "Access.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "example",
                "stage",
                "fastener",
                "x_mm",
                "y_mm",
                "z_mm",
                "placed_bodies",
                "bbox_checks",
                "overlap_mm3",
            ]
        )
        w.writerows(rows)


if __name__ == "__main__":
    for key in sys.argv[2:] or ["S", "L"]:
        check(Path(sys.argv[1]), key)
