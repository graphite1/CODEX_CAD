"""Independent triangulated inspection of G hardware, motion and placement.
World-coordinate STL comes from assembly.py. Flexible springs are checked
only at the end points. Assembly includes the support preload. mm and mm³.
"""

import csv
import sys
from functools import lru_cache
from itertools import combinations
from math import degrees
from pathlib import Path

import manifold3d as md
import numpy as np
import trimesh

import hardware
from build import solid
from insert_model import Plan, drive, keeper
from stock import TRAVEL


def load(path):
    mesh = trimesh.load_mesh(path)
    assert mesh.is_volume, path
    shape = md.Manifold(
        md.Mesh64(
            np.ascontiguousarray(mesh.vertices, dtype=np.float64),
            np.ascontiguousarray(mesh.faces, dtype=np.uint64),
        )
    )
    assert shape.status() == md.Error.NoError and shape.volume() > 0, path
    return shape


def moved(base, t, button=0.0):
    q = base.copy()
    for k, side in (("R", 1), ("L", -1)):
        x = side * drive.GX
        z = drive.GZ
        q[k] = (
            base[k].translate((-x, 0, -z)).rotate((0, side * degrees(t / drive.RI), 0)).translate((x, 0, z))
        )
        y, z = keeper.PY0, keeper.PZ
        a = "Keeper" + k
        q[a] = base[a].translate((0, -y, -z)).rotate((degrees(keeper.angle(t)), 0, 0)).translate((0, y, z))
    for k in ("Lift", "Yoke", "Follower"):
        q[k] = base[k].translate((0, 0, t))
    q["Release"] = base["Release"].translate((-button, 0, 0))
    for k, side in (("Right", 1), ("Left", -1)):
        q[k] = base[k].translate((side * t * drive.ratio, 0, 0))
    return q


def touches(a, b):
    A = a.bounding_box()
    B = b.bounding_box()
    if any(A[i + 3] <= B[i] + 1.0e-6 or B[i + 3] <= A[i] + 1.0e-6 for i in range(3)):
        return None
    s = a ^ b
    assert s.status() == md.Error.NoError
    return abs(s.volume())


def run(root, group, plan=None, folder=None, save=None):
    plan = plan or Plan(group)
    folder = folder or root / "Assemblies" / group
    save = save or root / "Tests" / group
    save.mkdir(exist_ok=True, parents=True)
    meshes = {f.stem: load(f) for f in sorted(folder.glob("*.stl"))}
    base = {k: v for k, v in meshes.items() if not k.startswith(("Free_", "Open_", "Dummy"))}
    assert len(base) == 38
    modified = ["Frame", "Cowl", "Hatch", "KeeperR", "KeeperL"] + [
        k for k in base if k.startswith(("Core_", "M3_"))
    ]
    moving = ["R", "L", "Lift", "Right", "Left", "KeeperR", "KeeperL", "Follower", "Yoke", "Release"]
    rows = []
    cad = []

    @lru_cache(None)
    def exact(name):
        if name == "Reset":
            return drive.spring_shape(drive.RESET, 0.0)
        if name.startswith("M3_"):
            return hardware.screw(plan, next(j for j in hardware.joints(plan) if j.name == name[3:]))
        if name == "Cowl":
            return solid(root / group / plan.code / "STEP", name)
        if name == "Hatch":
            return solid(root / "Common" / "STEP", name)
        raise ValueError(name)

    # A triangulated cylinder against a smooth seat may produce a tiny
    # false intersection when their angular subdivisions differ. Recompute
    # EVERY flagged contact on the original solids. Unknown pairs fail.
    @lru_cache(None)
    def confirm(a, b, dy):
        return hardware.overlap(exact(a).translate((0, dy, 0)), exact(b))

    def check(tag, t, u, pairs, q):
        worst = mesh_max = 0.0
        count = 0
        for a, b in pairs:
            v = touches(q[a], q[b])
            if v is None:
                continue
            count += 1
            mesh_max = max(v, mesh_max)
            if v > 1.0e-5:
                assert (
                    tag == "latch"
                    and (a, b) == ("Reset", "Cowl")
                    or (
                        tag == "lift"
                        and t in (0.0, 16.0)
                        and a in ("Hatch", "Cowl")
                        and (b.startswith("M3_F") or b == "Reset")
                    )
                ), (tag, t, u, a, b, v)
                d = u if tag == "latch" else 0.0
                raw = v
                v = confirm(a, b, d)
                cad.append([plan.code, tag, round(t, 6), a, b, d, round(raw, 8), round(v, 8)])
                print("recheck", cad[-1], flush=True)

            worst = max(v, worst)
        rows.append([plan.code, tag, round(t, 6), round(u, 6), count, round(mesh_max, 8), round(worst, 8)])

    for t in sorted([TRAVEL, *np.arange(0, 16.01, 0.5)]):
        button = 0.0 if t in (0.0, 16.0) else max(0, min(4, 2.91 - (t - 9.8) * 3.45 / 5.4))
        q = moved(base, t, button)
        if t == 16:
            q["Soft"] = meshes["Open_Soft"]
            q["Yoke"] = meshes["Open_Yoke"]
        elif t > 0.0:
            del q["Soft"], q["Reset"]
        checks = [
            (a, b)
            for a, b in combinations(q, 2)
            if (a in modified or b in modified) and (a in moving or b in moving or t in (0.0, 16.0))
        ]
        check("lift", t, button, checks, q)
        if t == 0.0:
            q["Clip"] = meshes["Free_Clip45"]
            check("wide", t, button, [("Clip", k) for k in q if k != "Clip"], q)
        if int(t) == t and t % 4 == 0:
            print(rows[-1], flush=True)
    for press in np.arange(0.25, 4.01, 0.25):
        check("press", 0.0, press, [("Release", k) for k in modified], moved(base, 0.0, press))
    # Sweep conservative slices of a 14 mm phone plus blue keys into the
    # guide channel, from outside down to the lower mechanical stop.
    channel = md.Manifold.cube((80.5, 14.0, 300.0)).translate((-40.25, plan.phone - 7, -0.55))
    keys = md.Manifold.cube((83.0, 12.0, 300.0)).translate((-41.5, plan.phone - 6, 24.45))
    fit = {**base, "Handset": channel, "Keys": keys}
    check(
        "handset",
        -0.55,
        0.0,
        [(k, m) for k in ("Handset", "Keys") for m in modified if not m.startswith("Keeper")],
        fit,
    )
    # Guides and covers are loaded before tightening. Captive inserts
    # accompany their parent as it is brought in. Clip and hardware follow.
    q = moved(base, TRAVEL)
    p = ["Cowl", "Core_P1"]
    holes = [k for k in base if k.startswith(("Core_F", "Core_R"))]
    for stage, items in [
        ("latch", ["Release", "Reset"]),
        ("slider", ["Right", "Left"]),
        ("rotor", ["L", "R"]),
        ("rack", ["Lift", "Follower", "Yoke", "KeeperR", "KeeperL"]),
        ("body", ["Frame", *holes]),
        ("clip", ["Clip"]),
    ]:
        if stage == "body":
            p += ["M3_P1"]
        if stage == "clip":
            p += ["M3_F" + str(i) for i in range(5, 9)]
        for y in [40, 30, 24, 20, 16, 14, 12, 10, 8, 6, 5, 4, 3, 2, 1.5, 1, 0.5, 0.25, 0]:
            tmp = {**q, **{k: q[k].translate((0, y, 0)) for k in items}}
            check(stage, TRAVEL, y, [(a, b) for a in items for b in p], tmp)
        p += items
        print(rows[-1], flush=True)
    q = moved(base, 16.0)
    q["Soft"] = meshes["Open_Soft"]
    q["Yoke"] = meshes["Open_Yoke"]
    for y in [15, 10, 7, 5, 4, 3, 2, 1, 0.5, 0.25, 0.1, 0]:
        lid = ("Hatch", "Soft")
        tmp = {**q, **{k: q[k].translate((0, -y, 0)) for k in lid}}
        check("close", 16.0, -y, [(a, b) for a in lid for b in p], tmp)
    with (save / "Sweep.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "example",
                "stage",
                "lift_mm",
                "push_or_offset_mm",
                "bbox_checks",
                "peak_raw_mesh_mm3",
                "peak_after_recheck_mm3",
            ]
        )
        w.writerows(rows)
    with (save / "Contact.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["example", "stage", "lift_mm", "first", "second", "offset_mm", "mesh_mm3", "exact_mm3"])
        w.writerows(cad)
    print(group, "tested", sum(r[-3] for r in rows), "largest", max(r[-1] for r in rows), flush=True)
    assert max(r[-1] for r in rows) < 1.0e-5


if __name__ == "__main__":
    for key in sys.argv[2:] or ["S", "L"]:
        run(Path(sys.argv[1]), key)
