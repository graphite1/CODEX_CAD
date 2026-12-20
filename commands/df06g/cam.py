"""Cam motion, tip overlap, and clearance of all height options.
Verify both G variants with python cam.py OUTPUT. Values in mm, angles in degrees.
The signed radial perturbation is a sensitivity study, not a printer specification.
"""

import csv
import sys
from math import atan2, cos, degrees, hypot, sin
from pathlib import Path

import numpy as np
import shapely as shp
import trimesh
from shapely.affinity import rotate

from insert_model import Plan
from insert_model import keeper as k


def path(out, name, fields, rows):
    with (out / (name + ".csv")).open("w") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(fields.split())
        writer.writerows(rows)


def profile(stock, name):
    mesh = trimesh.load_mesh(stock / "STL" / (name + ".stl"))
    assert mesh.is_volume
    # Printing transform was -90 degrees about Y. Recover Y,Z in side view.
    mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
    mesh.apply_translation([k.XIN, k.PY0 - 5.55, k.PZ - 5.55] - mesh.bounds[0])
    pts = trimesh.intersections.mesh_plane(mesh, [1, 0, 0], [(k.XIN + k.XOUT) / 2, 0, 0])[:, :, [1, 2]].round(
        5
    )
    loops = shp.get_parts(shp.polygonize(shp.linestrings(pts)))
    outer = max(loops, key=lambda p: p.area)
    assert outer.is_valid and len(outer.interiors) == 2
    slots = sorted([shp.Polygon(h) for h in outer.interiors], key=lambda p: p.area)
    assert slots[0].centroid.distance(shp.Point(k.PY0, k.PZ)) < 0.005
    return outer, slots[1]


def run(root, group):
    stock = root / group
    out = root / "Tests" / group
    out.mkdir(exist_ok=True, parents=True)
    delta = Plan(group).phone
    travel = np.linspace(-0.55, 16, 663)
    rows = []
    samples = []
    locks = []
    for height in (160, 161, 162, 163, 164):
        part = "Keeper" if height == 162 else "Keeper-" + str(height)
        g, slot = profile(stock, part)
        reach = [(y, z) for y, z in g.exterior.coords if abs(z - height - k.FREE) < 0.0001]
        assert reach and g.bounds[2] > 0
        flat = max(y for y, z in reach)
        gapwall = g.exterior.distance(slot)
        assert gapwall > 2.25
        for off in [0.0, -0.27, 0.27, -0.70, 0.70]:
            # Outer Y limit includes thickness and modest fore/aft skew. Compare
            # nominal phone in centre and a parallel envelope .5 taller, 1.6 forward.
            data = []
            for t in travel:
                theta = k.angle(t, off)
                a = k.B0 * cos(theta) + (k.A0 + t) * sin(theta)
                b = (k.A0 + t) * cos(theta) - k.B0 * sin(theta)
                alpha = atan2(b - k.V, a - k.U)
                end = min(alpha - k.start, k.finish - alpha) * k.R
                assert end > 0
                error = hypot(a - k.U, b - k.V) - k.R
                assert abs(error - off) < 1e-7
                pin = shp.Point(k.PY0 + a, k.PZ + b)
                gap = slot.exterior.distance(pin) - k.R_PIN
                if off == 0:
                    assert gap > 0.258
                q = rotate(g, theta, origin=(k.PY0, k.PZ), use_radians=True)
                nominal = shp.box(delta - 7.0, t, delta + 7.0, height + t)
                wide = shp.box(delta - 8.60, t, delta + 8.60, height + t + 0.5)
                d = q.distance(nominal)
                s = q.distance(wide)
                reach = q.bounds[2] + 7.0 - delta
                assert d > 0.4 and s > 0.03, (height, t, off, d, s)
                data.append([t, degrees(theta), reach, d, s, end, gap])
                if off == 0 and height == 162:
                    samples.append([*data[-1], t * 8 / 14])
            x = np.asarray(data)
            idx = x[:, 4].argmin()
            assert (np.diff(x[:, 1]) > 0).all() and (x[-1, 2] + 1.60) < -2.0
            row = [
                height,
                off,
                x[22, 1],
                x[-1, 1],
                x[22, 2],
                -x[-1, 2],
                x[x[:, 2] < 0, 0][0],
                min(x[:, 3]),
                min(x[:, 4]),
                x[idx, 0],
                min(x[:, 5]),
                gapwall,
            ]
            if off == 0 or off == -0.70:
                print(np.round(row, 4), flush=True)
            rows.append(np.round(row, 6))
        # With the latch engaged at zero lift (and a separate +0.30 slack scenario),
        # simulate a pull with lateral play. Require flat pad area over the narrower face.
        for t in [0.0, 0.30]:
            for off in (0.0, 0.27, 0.70):
                theta = k.angle(t, off)
                q = rotate(g, theta, origin=(k.PY0, k.PZ), use_radians=True)
                overlap = (
                    k.PY0 + (flat - k.PY0) * cos(theta) - (height + k.FREE - k.PZ) * sin(theta) + 4.40 - delta
                )
                through = q.intersection(shp.box(delta - 4.40, 0, delta + 4.40, 250))
                free_rise = through.bounds[1] - height - t
                test = shp.box(delta - 4.40, t, delta + 4.40, height + t + free_rise + 0.3)
                blocked = q.intersection(test).area
                assert overlap > 1.1 and blocked > 0.1
                locks.append(np.round([height, t, off, overlap, free_rise, blocked], 6))
    path(
        out,
        "CamMotion",
        "lift_mm angle_deg reach_from_nominal_face_mm gap_mm gap_with_forward1p6_and_plus0p5_mm arc_end_margin_mm cam_radial_clearance_mm one_arm_mm",
        np.round(samples, 6),
    )
    path(
        out,
        "CamRange",
        "nominal_phone_length_mm radial_offset_mm seated_deg open_deg seated_reach_mm open_horizontal_clear_mm lift_to_clear_mm min_gap_nominal_mm min_gap_with_forward1p6_and_plus0p5_mm at_lift_mm min_slot_end_arc_margin_mm min_slot_wall_mm",
        rows,
    )
    path(
        out,
        "CamLock",
        "nominal_phone_length_mm lift_clearance_mm radial_offset_mm flat_overlap_after_rearward_shift_mm rise_before_contact_mm contact_section_after_extra_0p30_mm2",
        locks,
    )
    print(
        "poses",
        len(rows) * len(travel),
        "axial stops",
        len(locks),
        "min flat overlap",
        min(r[3] for r in locks),
        flush=True,
    )


if __name__ == "__main__":
    for group in sys.argv[2:] or ("S", "L"):
        run(Path(sys.argv[1]), group)
