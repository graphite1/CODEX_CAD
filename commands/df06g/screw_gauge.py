"""A cold grip-length gauge. Rest the printed underside against one coupon at a time.
F uses the shallowest of the eight counterseats to bound maximum penetration.
The printed gauge is not for heat setting, strength tests or final assembly.
"""

import csv
import sys
from pathlib import Path

import cadquery as cq
import trimesh

import hardware
import insert_model as g
import strips
from build import plate


def size(groups=("S", "L")):
    yield "R", 4.50, "A"
    yield "F", 25.72 + g.front(74.0), "A"
    for group in groups:
        yield "P" + group, g.keeper.EAR - g.Plan(group).axle_start, "B"


def create(root, groups=("S", "L")):
    folder = root / "Tools"
    rows = []
    base = cq.Workplane(obj=g.B(0, 13 * (2 + len(groups)), 0, 18, 0, 3.0)).edges("|Z").chamfer(1.8).val()
    holes = []
    for i, (name, h, letter) in enumerate(size(groups)):
        x = 6.5 + 13 * i
        pos = (x, 11.0, 0.0)

        def cylinder(r, z0, z1, x=x):
            return cq.Solid.makeCylinder(r, z1 - z0, (x, 11, z0))

        boss = cylinder(5.25, 2.88, h)
        boss = cq.Workplane(obj=boss).edges(">Z").chamfer(0.4).val()
        base = g.join(base, boss)
        r = 1.70 if name == "F" else 1.82
        holes.extend(
            [
                cylinder(r, -0.20, h + 0.6),
                cq.Solid.makeCone(r + 0.32, r, 0.32, pos),
                strips.labels(name, x, 3.2, 3.0),
            ]
        )
        if name == "F":
            holes.append(cq.Solid.makeCone(1.6, 3.58, 1.98, (x, 11, h - 1.88)))
        else:
            holes.append(cq.Solid.makeCone(r, r + 0.25, 0.25, (x, 11, h - 0.24)))
        rows.append([name, letter, x, 11, round(h, 3)])
    gauge = g.check(g.minus(base, *holes))
    for n in ("STEP", "STL"):
        (folder / n).mkdir(parents=True, exist_ok=True)
    path = folder / "STEP" / "Depth.step"
    target = folder / "STL" / "Depth.stl"
    gauge.exportStep(str(path))
    read = g.check(cq.importers.importStep(str(path)).val())
    assert abs(read.Volume() - gauge.Volume()) < 0.01
    gauge.exportStl(str(target), 0.008, 0.08, relative=False)
    mesh = trimesh.load_mesh(target)
    assert mesh.is_volume and mesh.unique_faces().all() and mesh.body_count == 1
    assert abs(mesh.volume / gauge.Volume() - 1) < 0.001
    for name, letter, x, y, h in rows:
        if name == "F":
            j = next(j for j in hardware.joints(g.Plan("S")) if j.name == "F5")
            for d in (6.0, 6.35, 6.72):
                bolt = hardware.screw(g.Plan("S"), j, d)
                bolt = (
                    bolt.translate(tuple(-p for p in j.center))
                    .rotate((0, 0, 0), (1, 0, 0), -90)
                    .translate((x, y, 0))
                )
                assert hardware.overlap(read, bolt) < 1.0e-5
                assert hardware.overlap(read, bolt.translate((0, 0, -0.10))) > 0.01
        else:
            l = 8 if name == "R" else 30
            bolt = g.join(
                cq.Solid.makeCylinder(1.50, l, (x, y, h - l)), cq.Solid.makeCylinder(2.85, 1.65, (x, y, h))
            )
            assert hardware.overlap(read, bolt) < 1.0e-5
            assert hardware.overlap(read, bolt.translate((0, 0, -0.10))) > 0.01
    plate(folder, {"Depth": target}, {"Depth": [("Depth", 0, 0)]})
    with (folder / "Depth.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["bore", "coupon", "x_mm", "y_mm", "gauge_height_mm"])
        w.writerows(rows)
    print(rows, flush=True)


if __name__ == "__main__":
    create(Path(sys.argv[1]))
