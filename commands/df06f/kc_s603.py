"""DF-06R / KC-S603 F. Head down, 80 mm end bumpers, 76 mm at grip. Dimensions in mm.
Run: python kc_s603.py OUTPUT. Uses two captive PETG inserts and supports head-first insertion.
"""

import json
import sys
from pathlib import Path

import cadquery as cq

import arm as slide
import duraforce_mk6r as base
import keeper as lock
from df06r_spring import LIGHT, MAIN
from duraforce_mk6r import (
    PRELOAD,
    RESET,
    B,
    S,
    check,
    for_print,
    join,
    minus,
    mirror,
    pair,
    ratio,
    spring_shape,
)
from kc_s603_side import PAD
from print_frame import clip
from truss import mount_ties

WIDTH = 80.0
HEIGHT = 162.0
DEPTH = 14.0
PASS = 14.90
LOWER = 81.50
WAIST = 76.0


def wing(kind="Firm", travel=0.0, loaded_width=None):
    flex = 0.0 if loaded_width is None else max(0.0, loaded_width / 2 - PAD - 1.50 - travel * ratio)
    return slide.wing(kind, flex)


def frame(gap, crush=PRELOAD, travel=0.0, passage=PASS):
    from print_frame import saddle, under_guide

    port = S(
        [(-8.10, 10.10), (-4.40, 9.8), (7.05, 12.50), (7.05, 14.80), (1.30, 21.6), (-8.10, 11.25)], 39.0, 46.0
    )
    q = base.frame(None, crush, travel, (LOWER - 81.0) / 2, port)
    q = saddle(join(q, *[t for w in under_guide() for t in pair(w)]))
    q = mount_ties(q)

    # The front pads straddle the opening of the recessed guide bridge.
    # The rear runners stop below the camera region. Gliding lead-ins at both ends.
    def runner(x0, x1, lo, hi, front):
        flat = (-1 if front else 1) * passage / 2
        root = -9.42 if front else 9.62
        s = S([(root, lo), (flat, lo + 3.5), (flat, hi - 4.0), (root, hi)], x0, x1)
        edges = [e for e in s.Edges() if abs(e.Center().y - flat) < 1e-5]
        return s.Solids()[0].fillet(0.65, edges)

    rails = [
        # The lower runner slightly overlaps the drilled front slab. Carry
        # the pilot into the root of this runner, keeping >1.5 mm of PETG
        # between the end of the pilot and the handset contact face.
        minus(runner(32.5, 36.62, -1.2, 25.5, True), base.pilot(34.5, 7, -10, -9.00)),
        runner(32.5, 36.62, 57.4, 111.8, True),
        runner(29.35, 33.6, -1.2, 107.8, False),
    ]
    return join(q, *[r for bar in rails for r in pair(bar)])


def pose(parts, t, push=0.0, key="3", kind="Firm", loaded_width=None, power=False):
    q = base.get_pose(
        parts, t, push, spring_shape(MAIN if power else LIGHT, t), spring_shape(RESET, push), key, frame
    )
    if not power:
        q["Soft"] = q.pop("Power")
    q["Yoke"] = (base.yoke(t) if t > 15.70 else parts["Yoke"]).translate((0, 0, t))
    q["Follower"] = parts["Follower"].translate((0, 0, t))
    lever = lock.turn(parts["Keeper"], t)
    q.update(KeeperR=lever, KeeperL=mirror(lever), Clip=parts["Clip" + key])
    if loaded_width is not None or kind != "Firm":
        arm = wing(kind, t, loaded_width).translate((ratio * t, 0, 0))
        q.update(Right=arm, Left=mirror(arm))
    return q


def test_head(cowl):
    # A crop through the two V grooves would leave sharp stubs at the bed.
    # Restore the front skin only on the cut-down, hand-operated test fixture.
    from shell import fore

    low, high = 100.38, 111.40
    sample = cowl.intersect(B(-40, 44, -42, -12, low, 175))
    skin = S([(fore(low), low), (-30.5, low), (-30.5, high), (fore(high), high)], -25, 25)
    return join(sample, skin)


def gauge():
    # Opposite fork openings 80.5 and 76.5, 14.1 at the right end. Smooth contact edges.
    plate = B(-44.8, 44.8, -23, 23, 0, 3.4)
    q = minus(plate, B(-40.25, 40.25, 4.5, 24, -1, 5), B(-38.25, 38.25, -24, -4.5, -1, 5))
    q = join(q, B(44.2, 62.8, -11.8, -7.05, 0, 3.4), B(44.2, 62.8, 7.05, 11.8, 0, 3.4))
    edges = [
        e
        for e in q.Edges()
        if abs(e.Length() - 3.4) < 1e-5 and (abs(e.Center().y) > 22.9 or e.Center().x > 61)
    ]
    q = q.Solids()[0].fillet(0.80, edges)
    q = cq.Workplane(obj=q).edges(">Z or <Z").chamfer(0.32).val()

    def label(text, x, y, angle=0):
        t = cq.Workplane("XY").text(text, 4.25, 1.0, font="DejaVu Sans", kind="bold", combine=True).val()
        return t.rotate((0, 0, 0), (0, 0, 1), angle).translate((x, y, 2.70))

    top = (
        cq.Workplane("XY", origin=(0, 0, 2.7))
        .polyline([(-23.0, 0.4), (-19.0, 0.4), (-21.0, 3.0)])
        .close()
        .extrude(1.0)
        .val()
    )
    marks = [
        label("80.5", -12.0, 0),
        label("76.5", 12.0, 0),
        label("14.1", 42.0, 0, 90),
        top,
        top.rotate((0, 0, 0), (0, 0, 1), 180),
    ]
    return minus(q, *marks)


def save_part(out, k, part):
    s = check(k, part.clean())
    step = str(out / "STEP" / (k + ".step"))
    s.exportStep(step)
    t = cq.importers.importStep(step).val()
    assert t.isValid() and len(t.Solids()) == 1, k
    v = s.Volume()
    if k.startswith("Keeper"):
        # On fluted mixed surfaces OCC can integrate identical trims differently.
        # Compare fine independent tessellations and the actual face counts.
        import trimesh

        def volume(part):
            vertices, faces = part.tessellate(0.0003, 0.035)
            m = trimesh.Trimesh([p.toTuple() for p in vertices], faces, process=True)
            assert m.is_volume and m.is_watertight
            return m.volume

        v = volume(s)
        assert len(t.Faces()) == len(s.Faces()) and abs(volume(t) / v - 1) < 0.00001, k
    else:
        assert abs(t.Volume() / v - 1) < 0.0001, k
    mesh = s if k == "Fit-Key" else for_print(k, s)
    if k == "Fit-Key":
        b = mesh.BoundingBox()
        mesh = mesh.translate((-b.xmin, -b.ymin, -b.zmin))
    fine = k in ("Rotor", "Power", "Reset", "Soft")
    medium = k in ("Hatch", "Release", "TestPost", "TestRunner", "TestTrack", "TestBack")
    tol, angular = (0.004, 0.055) if fine else ((0.014, 0.09) if medium else (0.012, 0.075))
    mesh.exportStl(str(out / "STL" / (k + ".stl")), tol, angular, relative=False)
    return v


def save_assembly(out, name, parts):
    path = out / (name + ".step")
    cq.Compound.makeCompound(parts).exportStep(str(path))
    test = cq.importers.importStep(str(path)).val()
    assert len(test.Solids()) == len(parts) and test.isValid(), name
    print("Verified", name, len(parts), flush=True)


def build(out):
    out = Path(out)
    for folder in ["STL", "STEP"]:
        (out / folder).mkdir(parents=True, exist_ok=True)
    dims = {}
    solids = {}

    def put(k, part):
        dims[k] = save_part(out, k, part)
        solids[k] = part

    put("Frame", frame(3.45, 0))
    put("Frame-13", frame(3.45, 0, passage=13.90))
    for tag, gap in [("3", 3.45), ("45", 5.35)]:
        put("Clip" + tag, clip(gap))
    put("Cowl", lock.latch_cover(base.cowl()))
    put("Hatch", base.door())
    put("Lift", join(base.shuttle(), lock.driver()))
    put("Keeper", lock.pawl())
    for n in [160, 161, 163, 164]:
        put("Keeper-" + str(n), lock.pawl(n))
    put("Follower", lock.follower())
    put("Yoke", base.yoke())
    for name, params in [("Power", MAIN), ("Soft", LIGHT), ("Reset", RESET)]:
        put(name, spring_shape(params, free=True))
    put("Release", base.button())
    put("Rotor", base.gear())
    for kind in ("Firm", "Soft"):
        arm = wing(kind)
        ext = "" if kind == "Firm" else "-Soft"
        for k, o in [("Right", arm), ("Left", mirror(arm))]:
            put(k + ext, o)
    put("Fit-Key", gauge())
    put("TestTrack", base.test_track(solids["Frame"]))
    put("TestRunner", solids["Right"].intersect(B(10.0, 55.0, -23.0, -8.0, 30.0, 48.0)))
    c = base.cyl
    spindle = join(c(0, 0, 8.5, base.A, base.D + 0.12), c(0, 0, 3, base.D, -12.87))
    put("TestPost", minus(spindle, c(0, 0, 1.7, -30, -12)))
    # Reduced hand-operated test rig. No gears or power spring.
    put("TestHead", test_head(solids["Cowl"]))
    rail = B(3.62, 7.65, -17.55, -12.52, 92.65, 99.85)
    guard = join(base.outer(-12.75, -9.15).intersect(B(-40, 40, -14, -9, 92.5, 130)), *pair(rail))
    guard = minus(guard, c(12.35, 122.55, 1.60, -14, -11.13))
    put("TestBack", minus(guard, *[c(x, z, 1.27, -14, -8) for x, z in base.bolts[-2:]]))
    key = join(
        solids["Lift"].intersect(B(-8, 8, -18, -12, 84, 109)),
        B(-3.25, 3.25, base.I, base.J, 73, 86),
        B(-10, 10, base.I, base.J, 67, 74),
        lock.driver(),
    )
    put("TestKey", key)
    save_assembly(
        out,
        "Test-Release",
        [solids[k] for k in ("TestBack", "TestHead", "TestKey", "Follower", "Release")]
        + [spring_shape(RESET), *pair(solids["Keeper"])],
    )
    (out / "volume_mm3.json").write_text(json.dumps(dims, indent=2))
    guide = frame(3.45)
    solids.update(Frame3=guide, Frame45=guide)
    for t, key in [(0, "3"), (16, "3"), (0, "45")]:
        q = pose(solids, t, key=key)
        assert len(q) == 16
        save_assembly(out, "Assembly-" + key + ("-Open" if t else ""), list(q.values()))


def dummy(w=WAIST, thick=DEPTH, keys=True):
    # Conservative, symmetric side envelopes. Bottom of the drawing
    # corresponds to the front camera at Z=0 in the actual holder.
    s = base.P(
        base.hull([(40, 0), (40, 27), (w / 2, 43), (w / 2, 119), (40, 135), (40, 162)]), -thick / 2, thick / 2
    )
    if not keys:
        return s
    blue = B(35.0, 41.5, -6.0, 6.0, 25.0, 56.0)
    buttons = B(35.0, w / 2 + 1.50, -6.0, 6.0, 62.0, 103.0)
    return join(s, *pair(blue), *pair(buttons))


if __name__ == "__main__":
    build(sys.argv[1])
