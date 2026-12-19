"""Full annular material gauges at the front screw wells, in millimetres.
Measure just outside the cone at a common depth, plus the narrow part of the
Hatch bevel. The numbers are lower bounds for the specified section only.
"""

import csv
import sys
from pathlib import Path

import cadquery as cq

from duraforce_mk6r import GX, GZ, RI, I, J, M, bolts, cyl


def audit(root):
    shapes = {n: cq.importers.importStep(str(root / "STEP" / (n + ".step"))).val() for n in ("Hatch", "Cowl")}
    # Every phase of the large wheels lies within these cylinders.
    # Enlarge the tips by 0.40 radially and both flat faces by 0.20 axially.
    with (root / "PinionSweep.csv").open("w") as file:
        report = csv.writer(file)
        report.writerow(["x", "z", "radius_mm", "radial_reserve_mm", "face_reserve_mm", "overlap_mm3"])
        for x in (-GX, GX):
            guard = cyl(x, GZ, RI + M + 0.40, I - 0.20, J + 0.20)
            volume = sum(abs(v.Volume()) for v in guard.intersect(shapes["Hatch"]).Solids())
            report.writerow([x, GZ, RI + M, 0.40, 0.20, round(volume, 7)])
            assert volume < 1e-5, (x, volume)
    data = []
    for x, z in bolts:
        cover = "Cowl" if z > 58 else "Hatch"
        goals = {7: 1.93, 54: 1.76, 74: 1.9, 124.1: 1.89}
        tests = [(-25.86, -25.745, goals[z])]
        if cover == "Hatch":
            tests.append((-26.46, -26.39, 1.16))
        for low, high, reach in tests:
            ring = cyl(x, z, 3.48 + reach, low, high).cut(cyl(x, z, 3.481, low - 0.1, high + 0.1))
            missing = sum(abs(v.Volume()) for v in ring.cut(shapes[cover]).Solids())
            row = [cover, x, z, low, high, reach, round(missing, 7)]
            print(*row, flush=True)
            data.append(row)
            assert missing < 1e-5, row
    with (root / "RimCheck.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(["cover", "x", "z", "y_min", "y_max", "rim_checked_mm", "missing_mm3"])
        w.writerows(data)


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
