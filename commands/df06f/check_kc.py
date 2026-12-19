"""Check the printed meshes, nominal cut planes, latch motion and static spring estimates.
Usage: python check_kc.py KC-build [--solid]"""

import csv
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely as s
import trimesh
from shapely.affinity import rotate, translate

from df06r_spring import LIGHT, MAIN, RESET, E, trace

p = Path(sys.argv[1])
specs = json.loads((p / "volume_mm3.json").read_text())
meshes = {}
result = {}
for n, v in specs.items():
    g = trimesh.load_mesh(p / "STL" / (n + ".stl"))
    err = g.volume / v - 1.0
    assert (
        g.is_volume
        and g.is_watertight
        and g.unique_faces().all()
        and g.is_winding_consistent
        and g.body_count == 1
        and abs(err) < 0.001
    ), n
    result[n] = {
        "single_volume": True,
        "watertight": True,
        "triangle_count": len(g.faces),
        "error_fraction": err,
    }
    if n not in ("Rotor", "Lift", "Right", "Release"):
        continue
    from arm import SLOPE, plane

    phi = math.pi / 2 if n in ("Rotor", "Release") else -math.pi / 2
    if n == "Right":
        phi += math.atan(SLOPE)
    g.apply_transform(trimesh.transformations.rotation_matrix(phi, [1, 0, 0]))
    if n == "Rotor":
        g.apply_translation([21.45, -17.8, 74] - g.bounds.mean(axis=0))
    else:
        low = {
            "Lift": [-24.35, -16.75, -3.8],
            "Right": [7.30, plane(100), 33.75],
            "Release": [-11.45, -22.55, 105.45],
        }[n]
        g.apply_translation(low - g.bounds[0])
    meshes[n] = g


def section(n, y):
    lines = trimesh.intersections.mesh_plane(meshes[n], (0, 1, 0), (0, y, 0))[:, :, [0, 2]].round(5)
    q = s.get_parts(s.polygonize(s.linestrings(lines)))
    if n == "Release":
        parts = [x for x in q if x.area > 10]
        assert len(parts) == 2
        return s.union_all(parts)
    poly = max(q, key=lambda g: g.area)
    print(n, poly.bounds, round(poly.area, 3))
    assert poly.area > 100 and poly.is_valid
    return poly


ri = section("Rotor", -14.46)
ro = section("Rotor", -18.62)
lift = section("Lift", -14.46)
jaw = section("Right", -18.62)
catch = section("Release", -14.46)


def cam(t):
    # Minimum button movement needed for the cut gate to clear the tooth.
    return max(0, min(2.9, 2.9 - (t - 9.8) * 3.45 / 5.4))


# The transverse drive studs run in open-ended oblique slots in the jaw tails.
# Measure from ideal stud centre to the actual contour cut in the rail.
bar = section("Right", -13.85)
rows = []
for t in np.linspace(-0.55, 16, 663):
    a = -t / 14.7
    g = rotate(ri, a, origin=(21.45, 74), use_radians=True)
    h = rotate(ro, a, origin=(21.45, 74), use_radians=True)
    r = translate(lift, yoff=t)
    j = translate(jaw, xoff=t * 8 / 14)
    button = 0 if t < 1e-7 else min(4, cam(t) + 0.005)
    c = translate(catch, xoff=-button)
    stud = s.Point(21.45 - t * 8 / 14, 38.32 + t)
    gap = bar.distance(stud) - 1.6
    assert gap > 0.1, (t, gap)
    rows.append(
        [
            t,
            t * 8 / 14,
            math.degrees(a),
            g.distance(r),
            h.distance(j),
            g.intersection(r).area,
            h.intersection(j).area,
            button,
            c.intersection(r).area,
            gap,
        ]
    )
assert np.max(rows, axis=0)[[5, 6, 8]].max() < 0.00001
assert np.min(rows, axis=0)[3:5].min() > 0.10
assert lift.intersection(catch).area < 0.0001
assert translate(lift, yoff=0.5).intersection(catch).area > 1
assert translate(lift, yoff=0.5).intersection(translate(catch, xoff=-4)).area < 0.00001
with (p / "Travel.csv").open("w") as fp:
    w = csv.writer(fp)
    w.writerow(
        [
            "lift_mm",
            "one_arm_mm",
            "pinion_angle_deg",
            "input_gap_mm",
            "output_gap_mm",
            "input_overlap_mm2",
            "output_overlap_mm2",
            "gate_left_mm",
            "gate_overlap_mm2",
            "stud_gap_mm",
        ]
    )
    w.writerows(np.round(rows, 7))
print("Travel", len(rows), np.min(rows, axis=0), np.max(rows, axis=0))
springdata = []
for n, pars, span in [
    ("Power", MAIN, [-0.55, *np.linspace(0, 16, 33)]),
    ("Soft", LIGHT, [-0.55, *np.linspace(0, 16, 33)]),
    ("Reset", RESET, np.linspace(0, 4, 17)),
]:
    for t in span:
        pts, f = trace(pars, t, step=0.32)
        g = s.LineString(pts)
        assert (
            g.is_simple
            and g.buffer(pars[4] / 2).area > (pars[4] * g.length + math.pi * (pars[4] / 2) ** 2) * 0.999
        )
        assert f["xmax"] < (9.5 if n == "Reset" else 32.45)
        springdata.append([n, t, E, *[round(f[k], 5) for k in ["mid_z", "F_N", "stress_MPa", "xmax"]]])
        if t in [0, 16, 4] or t < 0:
            print(springdata[-1])
with (p / "Springs.csv").open("w") as fp:
    w = csv.writer(fp)
    w.writerow(
        [
            "part",
            "lift_or_push_mm",
            "assumed_E_MPa",
            "seat_centres_mm",
            "axial_N",
            "nominal_bending_MPa",
            "half_width_mm",
        ]
    )
    w.writerows(springdata)
(p / "Parts.json").write_text(json.dumps(result, indent=2))
if "--solid" in sys.argv:
    import cadquery as cq

    from duraforce_mk6r import spring_shape
    from kc_s603 import WAIST, dummy, frame, pose

    q = {k: cq.importers.importStep(str(p / "STEP" / (k + ".step"))).val() for k in specs}
    q["Frame3"] = frame(3.45)
    log = []

    def can_meet(b, c):
        return all(
            getattr(b, k + "max") > getattr(c, k + "min") and getattr(c, k + "max") > getattr(b, k + "min")
            for k in "xyz"
        )

    def check(o, t, d, only=None):
        bounds = {k: v.BoundingBox() for k, v in o.items()}
        for (n, a), (k, b) in itertools.combinations(o.items(), 2):
            if only and (n in only or k in only):
                continue
            vol = (
                sum(abs(j.Volume()) for j in a.intersect(b).Solids())
                if can_meet(bounds[n], bounds[k])
                else 0.0
            )
            if vol > 1e-5:
                raise AssertionError((n, k, vol, t, d))
            log.append([t, d, n, k, round(vol, 7)])

    for i, (t, d) in enumerate(
        [(0, 0), (16, 0), (-0.55, 0), (3.2, 4), (10, 4), (11, cam(11) + 0.01), (15.85, 0), (-0.40, 0)]
    ):
        k = spring_shape(RESET, d)
        o = pose(q, t, d, loaded_width=WAIST)
        o["Dummy"] = dummy().translate((0, 0, t))
        check(o, t, d)
        check(
            {
                "KeeperL": o["KeeperL"],
                "KeeperR": o["KeeperR"],
                "TestHead": q["TestHead"],
                "TestBack": q["TestBack"],
                "Reset": k,
                "Release": o["Release"],
                "Follower": o["Follower"],
                "TestKey": q["TestKey"].translate((0, 0, t)),
            },
            t,
            d,
        )
        print("CAD pass", t, d, flush=True)
    with (p / "SolidCheck.csv").open("w") as fp:
        w = csv.writer(fp)
        w.writerow(["lift_mm", "press_mm", "first", "second", "overlap_mm3"])
        w.writerows(log)
