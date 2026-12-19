"""Test the final assembly operation with the two spring pegs already on the lid.

The rack is supported fully open. A preload fixture is unnecessary. Test axial
approach of the spring/cover and whether the slot ends limit further travel.
No claims about friction, snap-through or ability to hold the spring by hand.
"""

import csv
import sys
from pathlib import Path

import cadquery as cq

from df06r_spring import LIGHT, RESET
from duraforce_mk6r import cyl, mirror, ratio, spring_shape, yoke


def test(root):
    def part(n):
        return cq.importers.importStep(str(root / "STEP" / (n + ".step"))).val()

    hatch = part("Hatch")
    arm = part("Right").translate((16 * ratio, 0, 0))
    spring = spring_shape(LIGHT, 16)
    neighbors = {
        "Yoke": yoke(16).translate((0, 0, 16)),
        "Lift": part("Lift").translate((0, 0, 16)),
        "L": mirror(arm),
        "R": arm,
        "Frame": part("Frame"),
        "Cowl": part("Cowl"),
    }
    rows = []

    def check(tag, moving, q, fixed, b, distance, expect_contact=False):
        v = sum(abs(s.Volume()) for s in q.intersect(b).Solids())
        rows.append([tag, moving, fixed, distance, "stop" if expect_contact else "free", round(v, 7)])
        if v > 1.0e-5:
            print(rows[-1], flush=True)
        assert v > 0.001 if expect_contact else v < 1.0e-5, rows[-1]

    # Pre-load the spring on the upturned lid. Projecting pegs face the lid.
    check("seat", "Soft", spring, "Hatch", hatch, 0)
    for name, z, delta in [("lower", -2, -0.43), ("upper", 50, 0.60)]:
        for fraction in [0, 1]:
            pin = cyl(0, z + delta * fraction, 1.28, -23.95, -22.28)
            check("pin_Z_mm", name, pin, "Hatch", hatch, delta * fraction, bool(fraction))
    # Slide the supported, open upper assembly towards the lid.
    for dy in [15.0, 10.0, 7.0, 5.0, 4.0, 3.0, 2.0, 1.0, 0.50, 0.20, 0.0]:
        for key, s in [("Hatch", hatch), ("Soft", spring)]:
            a = s.translate((0, -dy, 0))
            aa = a.BoundingBox()
            for name, q in neighbors.items():
                bb = q.BoundingBox()
                if aa.zmax >= bb.zmin and aa.ymax >= bb.ymin:
                    check("approach_Y_mm", key, a, name, q, dy)
        print("closure", dy, flush=True)
    # The asymmetrical cowl, button and return spring must clear both jigs.
    jig = cq.importers.importStep(str(root / "Tools" / "STEP" / "IndexRight.step")).val()
    reset = spring_shape(RESET)
    for name, q in [("IndexLeft", mirror(jig)), ("IndexRight", jig)]:
        for k, b in [("Cowl", neighbors["Cowl"]), ("Release", part("Release")), ("Reset", reset)]:
            for i in [0, 0.25, 1.0, 2.0, 4.0, 6.0, 9.0]:
                check("tool_Y_mm", name, q.translate((0, i, 0)), k, b, i)
    with (root / "Tools" / "Closure.csv").open("w") as fp:
        w = csv.writer(fp)
        w.writerow(["test", "moving", "fixed", "offset", "expected", "volume_mm3"])
        w.writerows(rows)
    print("total", len(rows), flush=True)


if __name__ == "__main__":
    test(Path(sys.argv[1]))
