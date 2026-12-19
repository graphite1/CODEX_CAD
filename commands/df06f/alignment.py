"""Removable assembly keys for the open gear train, never left inside the holder.

Use the existing rear ends of the two screw holes as datums. The shoulder
indexes the jaw. The broad stop and two short teeth index a large gear. Two
small bosses sit in the moulded dots. The gap between keys stays clear for
the rack and latch. Dimensions in millimetres.
"""

import csv
import sys
from math import cos, pi, sin
from pathlib import Path

import cadquery as cq
import trimesh

from duraforce_mk6r import GX, GZ, RI, B, P, cyl, join, mirror, ratio
from keeper import turn
from plates import build

TRAVEL = RI * pi / 3
JAW = ratio * TRAVEL
FRONT, BACK = -12.58, -8.96


def peg(x, z, radius, limit, bevel):
    nose = cq.Solid.makeCone(radius - bevel, radius, bevel, (x, limit, z), (0, 1, 0))
    return join(nose, cyl(x, z, radius, limit + bevel, FRONT + 0.10))


def key():
    plate = P(
        [
            (8.20, 71.8),
            (9.6, 70.4),
            (33.6, 70.4),
            (36.4, 68.4),
            (40.1, 68.4),
            (42.1, 70.4),
            (42.1, 77.8),
            (40.3, 79.6),
            (34.9, 79.6),
            (32.6, 77.7),
            (28.2, 77.7),
            (25.1, 80.8),
            (25.1, 90.3),
            (28.0, 93.2),
            (28.0, 97.9),
            (24.6, 101.3),
            (24.6, 126.6),
            (23.1, 128.1),
            (18.1, 128.1),
            (16.6, 126.6),
            (16.6, 102.8),
            (11.8, 98.0),
            (11.8, 90.8),
            (15.2, 87.4),
            (17.4, 85.2),
            (17.4, 80.9),
            (14.2, 77.7),
            (9.6, 77.7),
            (8.20, 76.3),
        ],
        FRONT,
        BACK,
    )
    # Short pilot pins and shallow registration dots. The planar shoulders are
    # the seating surfaces, so the dots never need to carry clamping load.
    pins = [peg(x, z, 1.485, -17.20, 0.36) for x, z in ((20.60, 124.10), (GX, GZ))]
    pads = [cyl(20.60, 124.10, 3.08, -12.75, FRONT + 0.1), cyl(GX, GZ, 2.81, -12.87, FRONT + 0.1)]
    dots = [peg(GX + s * 10.55, GZ, 0.83, -13.69, 0.15) for s in (-1, 1)]
    stop = B(12.05, 15.96, -21.75, FRONT + 0.1, 91.17, 97.87)
    keeper = B(17.60, 27.65, -19.29, FRONT + 0.1, 94.22, 97.61)
    block = B(37.54, 41.77, -15.9, FRONT + 0.1, 69.84, 78.72)
    teeth = []
    for i in [3, 4, 5]:
        a = (i + 0.5) * 2 * pi / 28 - pi / 3

        def pt(r, d, a=a):
            return (GX + r * cos(a) - d * sin(a), GZ + r * sin(a) + d * cos(a))

        # Castellation tangential width at its root is >2.3 mm.
        teeth.append(
            P(
                [
                    pt(15.05, -0.73),
                    pt(16.20, -1.17),
                    pt(17.80, -1.17),
                    pt(17.80, 1.17),
                    pt(16.20, 1.17),
                    pt(15.05, 0.73),
                ],
                -15.90,
                FRONT + 0.1,
            )
        )
    return join(plate, *pins, *pads, *dots, stop, keeper, block, *teeth)


def save(root, q):
    dest = root / "Tools"
    for k in ("STL", "STEP"):
        (dest / k).mkdir(exist_ok=True, parents=True)
    for name, s in [("IndexRight", q), ("IndexLeft", mirror(q))]:
        assert s.isValid() and len(s.Solids()) == 1
        s.exportStep(str(dest / "STEP" / (name + ".step")))
        load = cq.importers.importStep(str(dest / "STEP" / (name + ".step"))).val()
        assert load.isValid() and len(load.Solids()) == 1 and abs(load.Volume() - s.Volume()) < 0.01
        p = s.rotate((0, 0, 0), (1, 0, 0), -90)
        b = p.BoundingBox()
        f = dest / "STL" / (name + ".stl")
        p.translate((-b.xmin, -b.ymin, -b.zmin)).exportStl(str(f), 0.009, 0.065, relative=False)
        m = trimesh.load_mesh(f)
        assert (
            m.body_count == 1
            and m.is_volume
            and m.unique_faces().all()
            and abs(m.volume / s.Volume() - 1) < 0.001
        )
        print(name, m.extents, m.volume, flush=True)
    build(dest, {"Index": [("IndexLeft", 0, 0), ("IndexRight", 49, 0)]}, destination=dest)


def audit(root, q):
    def get(name):
        return cq.importers.importStep(str(root / "STEP" / (name + ".step"))).val()

    placed = {
        k: get(k)
        for k in ["Cowl", "Release", "Keeper", "Yoke", "Lift", "Follower", "Right", "Right-Soft", "Rotor"]
    }
    p = placed
    rotor = p["Rotor"].rotate((GX, 0, GZ), (GX, 1, GZ), 60)
    jaw = p["Right"].translate((JAW, 0, 0))
    flex = p["Right-Soft"].translate((JAW, 0, 0))
    about = [("Cowl", p["Cowl"]), ("Release", p["Release"]), ("Right", jaw), ("Soft", flex), ("Rotor", rotor)]
    later = [(k, p[k].translate((0, 0, TRAVEL))) for k in ["Lift", "Follower", "Yoke"]]
    later += [("Keeper", turn(p["Keeper"], TRAVEL))]
    results = []

    def row(a, b, op, part, delta, blocked=False):
        vol = sum(abs(z.Volume()) for z in a.intersect(b).Solids())
        results.append([op, part, round(delta, 5), "stop" if blocked else "clear", round(vol, 7)])
        if vol > 1e-5 or blocked:
            print(results[-1], flush=True)
        assert vol > 0.001 if blocked else vol < 1e-5, results[-1]

    # A straight withdrawal along +Y increases all local clearances.
    for offset in (0, 0.3, 1.3, 3.1, 5.0, 8.0, 13.0, 20.0):
        x = q.translate((0, offset, 0))
        for n, o in about + later:
            if x.BoundingBox().ymin <= o.BoundingBox().ymax + 0.001:
                row(x, o, "withdraw_Y_mm", n, offset)
        print("withdraw", offset, flush=True)
    for offset in (1.0, 3.0, 6.0, 10.0, 14.0, 22.0, 35.0):
        for n, o in later:
            row(q, o.translate((0, offset, 0)), "place_lift_Y_mm", n, offset)
    for angle in (-120, -60, 60, 120):
        x = rotor.rotate((GX, 0, GZ), (GX, 1, GZ), angle)
        row(q, x, "misindex_deg", "Rotor", angle, True)
    for delta in (-0.5, -1.1):
        row(q, jaw.translate((delta, 0, 0)), "jam_X_mm", "Right", delta, True)
    for delta in (-0.5, 0.5):
        row(q, jaw.translate((0, 0, delta)), "jam_Z_mm", "Right", delta, True)
    assert q.BoundingBox().xmin > 8 and (q.intersect(mirror(q))).Volume() < 1e-5
    with (root / "Tools" / "IndexCheck.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(["test", "other", "offset", "expected", "volume_mm3"])
        w.writerows(results)
    print("checks", len(results), flush=True)
    # Nominal stage, given as a handy reference before the rear frame.
    data = [p["Cowl"], p["Release"], rotor, mirror(rotor), jaw, mirror(jaw), q, mirror(q)]
    cq.Compound.makeCompound(data).exportStep(str(root / "Tools" / "Indexed.step"))


if __name__ == "__main__":
    root = Path(sys.argv[1])
    part = key()
    save(root, part)
    audit(root, part)
