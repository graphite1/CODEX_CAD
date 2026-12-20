"""Insert envelopes, screw length and cold-tool approach on unassembled parts.

The brass is represented by a smooth core with a clearance bore for the M3
envelope. The knurl and the threaded engagement are NOT geometric threads.
No physical inference about melt flow, torque or pull-out from these tests.
"""

import csv
from dataclasses import dataclass

import cadquery as cq

import insert_model as g
from insert_model import BOLTS, SETBACK, XCLIP, ZCLIP, front, keeper


@dataclass(frozen=True)
class Joint:
    name: str
    host: str
    center: tuple
    vector: tuple
    depth: float
    length: float
    minimum: float
    maximum: float

    def at(self, value):
        return tuple(p + v * value for p, v in zip(self.center, self.vector))

    def rod(self, r, a, b):
        return cq.Solid.makeCylinder(r, b - a, self.at(a), self.vector)

    def ring(self, r, R, a, b):
        return self.rod(R, a, b).cut(self.rod(r, a - 0.01, b + 0.01))


def joints(plan):
    # d positive into the plastic from its actual entry face. The pivot
    # screw enters from the opposite side and thus points back towards d=0.
    minimum = 3.0 if plan.group == "S" else 4.0
    length = 3.5 if plan.group == "S" else 5.7
    if getattr(plan, "nominal_insert", None):
        length = minimum = plan.nominal_insert
    for index, (x, z) in enumerate(BOLTS, 1):
        yield Joint(f"F{index}", "Frame", (x, front(z), z), (0, 1, 0), plan.depth, length, minimum, plan.cap)
    for index, x in enumerate((XCLIP, -XCLIP), 1):
        yield Joint(
            f"R{index}",
            "Frame",
            (x, 13.30 + plan.clip, ZCLIP),
            (0, -1, 0),
            plan.depth,
            length,
            minimum,
            plan.cap,
        )
    yield Joint(
        "P1",
        "Cowl",
        (plan.ear, keeper.PY0, keeper.PZ),
        (-1, 0, 0),
        plan.ear - keeper.EAR,
        length,
        minimum,
        plan.cap,
    )


def screw(plan, joint, d=6.35):
    """Unthreaded maximum-shank model, opening directions as in the guide."""
    j = joint
    if j.name.startswith("F"):
        y = -25.72 + 3.48 - d / 2
        s = y - j.center[1]
        neck = s + d / 2 - 1.70
        head = cq.Solid.makeCone(d / 2, 1.70, neck - s, j.at(s), j.vector)
        return g.join(head, j.rod(1.50, neck, s + 16))
    if j.name.startswith("R"):
        s = -4.50
        return g.join(j.rod(2.85, s - 1.65, s), j.rod(1.5, s, s + 8))
    s = plan.ear - plan.axle_start
    return g.join(j.rod(2.85, s, s + 1.65), j.rod(1.50, s - 30, s))


def brass(plan, j):
    # Core visualization only. Check the full material envelope separately.
    return j.ring(1.525, plan.bore / 2 - 0.01, SETBACK, SETBACK + j.length)


def overlap(a, b):
    return sum(abs(t.Volume()) for t in a.intersect(b).Solids())


def spill(gauge, stock):
    return sum(abs(t.Volume()) for t in gauge.cut(stock).Solids())


def length_margin(plan, j):
    # Reference size bounds including the smallest and largest head in F.
    # Include a setting range, not only an exactly flush insert.
    if j.name[0] == "F":
        tips = [-25.72 + 3.48 - d / 2 + 16.0 - j.center[1] for d in (6.00, 6.72)]
    elif j.name[0] == "R":
        tips = [8.0 - 4.50]
    else:
        tips = [plan.ear - plan.axle_start - 30]
    values = []
    for tip in tips:
        for seat in (0.10, 0.20):
            for length in (j.minimum, j.maximum):
                runout = j.depth - seat - length
                if j.name[0] == "P":
                    engaged = max(0, seat + length - max(seat, tip))
                    tip_room = tip
                else:
                    engaged = max(0, min(length, tip - seat))
                    tip_room = j.depth - tip
                values.append((engaged, runout, tip_room))
    return [min(k) for k in zip(*values)]


def inspect(plan, solids, folder):
    rows = []
    for j in joints(plan):
        host = solids[j.host]
        # Probe the usable circular bore, the surrounding solid cylinder
        # outside the greatest relief and the continuous phone-side cap.
        bore = overlap(host, j.rod(plan.bore / 2 - 0.006, -0.12, j.depth - 0.01))
        wall_start = 0.02 if j.name[0] != "P" else 0.03
        # Full height around the roof too. Test separately at the knurl OD
        # away from the relief; no claim that the brass fills the roof.
        outer = 4.0 if j.name[0] != "P" else 4.65
        rim = 3.16 if j.name == "P1" and plan.bore > 4.2 else 2.86
        annulus = j.ring(rim, outer, wall_start, j.depth - 0.01)
        wall = spill(annulus, host)
        floor = 0.0
        if j.name[0] != "P":
            floor = spill(j.rod(2.80, j.depth + 0.002, j.depth + 1.00), host)
        # The tip enters with the insert. An unheated 2.4 mm pilot and
        # 4.8 mm shoulder sit above the face, then a barrel and handle.
        tools = [
            j.rod(2.5 if plan.bore > 4.2 else 2.4, -0.69, -0.01),
            j.rod(2.60, -8.5, -0.68),
            j.rod(5.0, -42, -8.48),
            j.rod(11.0, -152, -41.98),
        ]
        iron = sum(overlap(host, o) for o in tools)
        fit = overlap(host, brass(plan, j))
        thread, melt, tip = length_margin(plan, j)
        v = [bore, wall, floor, iron, fit]
        record = [
            plan.code,
            j.name,
            j.host,
            *j.center,
            *j.vector,
            plan.bore,
            j.depth,
            outer,
            *[round(k, 7) for k in v],
            round(thread, 3),
            round(melt, 3),
            round(tip, 3),
        ]
        print(j.name, *(round(k, 6) for k in v), record[-3:], flush=True)
        rows.append(record)
    folder.mkdir(exist_ok=True, parents=True)
    with (folder / (plan.code + "-Seats.csv")).open("w") as fp:
        w = csv.writer(fp, lineterminator="\n")
        w.writerow(
            [
                "spec",
                "joint",
                "host",
                "x_mm",
                "y_mm",
                "z_mm",
                "dir_x",
                "dir_y",
                "dir_z",
                "bore_mm",
                "depth_mm",
                "wall_radius_checked_mm",
                "blocked_mm3",
                "missing_wall_mm3",
                "missing_cap_mm3",
                "iron_mm3",
                "core_mm3",
                "minimum_overlap_mm",
                "recess_reserve_mm",
                "tip_room_mm",
            ]
        )
        w.writerows(rows)
    assert len(rows) == 11
    for row in rows:
        assert max(row[12:17]) < 1.0e-5 and row[-3] > 2.5 and min(row[-2:]) > 0.40, row
    return rows


if __name__ == "__main__":
    import sys
    from pathlib import Path

    from build import solid

    root = Path(sys.argv[1])
    for group in sys.argv[2:] or ("S", "L"):
        plan = g.Plan(group, max(g.PILOTS))
        step = root / group / plan.code / "STEP"
        inspect(plan, {name: solid(step, name) for name in ("Frame", "Cowl")}, root / "Tests")
