"""DF06R | push release holster prototype. CadQuery 2.7.0.
X right as viewed from the front, +Y towards pouch, Z up, mm.
Base drive only. Run kc_s603.py for the final frame, arms and assemblies.
"""

import math as m
from itertools import pairwise

import cadquery as cq
import numpy as np

from df06r_spring import RESET, trace


def B(x, X, y, Y, z, Z):
    return cq.Solid.makeBox(X - x, Y - y, Z - z, (x, y, z))


def P(pts, y, Y):
    return cq.Workplane("XZ", origin=(0, Y, 0)).polyline(pts).close().extrude(Y - y).val()


def S(pts, x, X):
    return cq.Workplane("YZ", origin=(x, 0, 0)).polyline(pts).close().extrude(X - x).val()


def cyl(x, z, r, y, Y):
    return cq.Solid.makeCylinder(r, Y - y, (x, y, z), (0, 1, 0))


def mirror(q):
    return q.mirror("YZ")


def pair(q):
    return [q, mirror(q)]


def join(*p):
    return p[0].fuse(*p[1:]).clean()


def minus(s, *cuts):
    return s.cut(*cuts).clean()


def hull(half):
    return half + [(-x, z) for x, z in reversed(half)]


def bevel(q, size, sel):
    return cq.Workplane(obj=q).edges(sel).chamfer(size).val()


def roundedge(q, size, sel):
    return cq.Workplane(obj=q).edges(sel).fillet(size).val()


def cutslot(x, z, x1, z1, r, y, Y):
    return (
        cq.Workplane("XZ", origin=((x + x1) / 2, Y, (z + z1) / 2))
        .slot2D(m.hypot(x1 - x, z1 - z) + 2 * r, 2 * r, m.degrees(m.atan2(z1 - z, x1 - x)))
        .extrude(Y - y)
        .val()
    )


GX, GZ = 21.45, 74.0
M = 1.05
RI, RO = 14.7, 8.4
ratio = RO / RI
pitch = m.pi * M
alpha = m.radians(20)
root = 1.36
th = pitch / 4 - 0.05
# Drive layer, output layer. 0.3 side gaps against the fixed cheeks.
I, J = -16.75, -13.05
F, H = -22.55, -17.23
A, D = -25.6, -22.85
bolts = [(x * s, z) for x, z in [(34.5, 7), (26.4, 54.0), (GX, GZ), (20.6, 124.1)] for s in [1, -1]]
outline = hull([(30, -8), (37.7, -0.3), (37.7, 119), (29, 127.7), (13, 127.7), (8, 125.8)])


def outer(y, Y):
    return P(outline, y, Y)


def sector(N, y0, y1):
    R = M * N / 2
    rb = R * m.cos(alpha)

    def half(r):
        b = m.acos(min(1, rb / r))
        return th / R + m.tan(alpha) - alpha - m.tan(b) + b

    def pt(r, a):
        return (GX + r * m.cos(a), GZ + r * m.sin(a))

    wire = cq.Workplane("XZ", origin=(0, y1, 0)).moveTo(*pt(R - root, -half(rb)))
    step = 2 * m.pi / N
    for i in range(N):
        a = i * step
        wire = wire.lineTo(*pt(rb, a - half(rb)))
        for sign in [-1, 1]:
            rs = [rb + (R + M - rb) * (j / 10) ** 1.5 for j in range(11)]
            if sign == 1:
                rs.reverse()
            wire = wire.spline([pt(r, a + sign * half(r)) for r in rs[1:]], includeCurrent=True)
            if sign < 0:
                wire = wire.threePointArc(pt(R + M, a), pt(R + M, a + half(R + M)))
        wire = wire.lineTo(*pt(R - root, a + half(rb))).threePointArc(
            pt(R - root, a + step / 2), pt(R - root, a + step - half(rb))
        )
    return wire.close().extrude(y1 - y0).val()


def rack(low, high, origin, k0, k1):
    # U along motion, V positive toward gear. Valley at origin.
    pts = [(low, -root)]
    for k in range(k0, k1 + 1):
        center = origin + (k + 0.5) * pitch
        for a, b in [(-1, -root), (-1, M), (1, M), (1, -root)]:
            pts.append((center + a * (th - b * m.tan(alpha)), b))
    pts.append((high, -root))
    assert all(p[0] < q[0] for p, q in pairwise(pts)), pts
    return pts


# The lower rail is part of the jaw. Positive Y faces the frame.
PIN_X, PIN_Z, PIN_R = 21.45, 38.32, 1.60
CAM_GAP = 0.32  # horizontal distance to the tangent at nominal engagement
LO, HI = 33.75, 41.8
GUIDE = 0.20  # vertical running clearance per side
DEPTH = 0.40  # total lower running clearance without the leaf
PRELOAD = 0.11
PAD = 37.16
BUMPER = 0.30


def xy(pts, z, Z):
    return cq.Workplane("XY", origin=(0, 0, z)).polyline(pts).close().extrude(Z - z).val()


def gear(bore=6.30):
    # Two separate lands. The middle relief avoids three-point bore binding.
    solid = join(sector(28, I, J), sector(16, F, I + 0.15))
    return minus(
        solid,
        cyl(GX, GZ, bore / 2, -24, -12),
        cyl(GX, GZ, 3.38, -20.48, -15.12),
        *[
            cyl(GX + 10.55 * m.cos(i * m.pi / 3), GZ + 10.55 * m.sin(i * m.pi / 3), 1.02, -13.90, -12)
            for i in range(6)
        ],
    )


def bend(u):
    # End-loaded cantilever, unit tip displacement, tangent 0 at the root.
    u = min(1, max(0, u))
    return 0.5 * u * u * (3 - u)


def strip(x0, x1, fn, thick, steps=13):
    high = [(float(x), fn(x)) for x in np.linspace(x0, x1, steps + 1)]
    return high + [(x, z - thick) for x, z in reversed(high)]


def bow(u):
    u = max(0.0, min(u, 1.0))
    return u * u * (3 - 2 * u)


def guide_bridge(crush):
    # Frame-mounted, supported at BOTH ends. Fore/aft preload moves in the YZ plane.
    # Ends flare into full-depth stock. Contact is beyond the slot even at full travel.
    top, mid, bottom = 55.4, 39.15, 27.6

    def shape(z):
        u = (z - bottom) / (mid - bottom) if z < mid else (top - z) / (top - mid)
        return -11.35 + crush * (1.0 if abs(z - mid) <= 0.32001 else bow(u))

    def ends(z):
        return max(0.0, 1.0 - min(top - z, z - bottom) / 2.25) ** 2

    zs = sorted(
        set(list(map(float, np.linspace(bottom, top, 27))) + [mid - 1.9, mid - 0.32, mid + 0.32, mid + 1.9])
    )

    def crown(z):
        return (DEPTH + PRELOAD) * min(1.0, max(0.0, (1.9 - abs(z - mid)) / 1.58))

    side = [(shape(z) - 0.95 * ends(z) - crown(z), z) for z in zs]
    side += [(shape(z) + 1.32 + 0.52 * ends(z), z) for z in zs[::-1]]
    return S(side, 33.19, 35.65)


STOP_TRAVEL = 0.24


def stop_bridge(travel):
    # The shoe stays solid. A recessed double-ended flexure cushions overtravel.
    crush = max(0.0, -travel - 0.55 + STOP_TRAVEL)

    def level(y):
        return -8.0 - crush * (1.0 if abs(y) <= 0.40001 else bow(1.0 - abs(y) / 10.50))

    def cap(y):
        a = abs(y)
        return 1.31 + 0.62 * max(0.0, (a - 8.8) / 1.7) ** 2 + 2.58 * min(1.0, max(0.0, (2.00 - a) / 1.60))

    ys = sorted(set(list(map(float, np.linspace(-10.5, 10.5, 25))) + [-2.0, -0.4, 0.4, 2.0]))
    profile = [(y, level(y) + cap(y)) for y in ys] + [(y, level(y)) for y in ys[::-1]]
    return S(profile, -1.70, 1.70)


def registered(x, z, radius, top, length):
    cone = cq.Solid.makeCone(radius, radius - 0.30, 0.36, (x, top + length - 0.36, z), (0, 1, 0))
    return join(cyl(x, z, radius, top - 0.2, top + length - 0.35), cone)


def shuttle(travel=0.0):
    side = [(9.8, -3.8), (9.8, 40.6), (7.0, 40.6), (5.19, 42.6)]
    side += [(GX - RI - 0.2 + v, u) for u, v in rack(50.4, 78.2, GZ, -7, 0)]
    side += [(5.19, 79.2), (3.25, 81.5), (3.25, 107.8)]
    a = P(hull(side), I, J)
    tooth = P([(-3.0, 101.2), (-3.25, 101.2), (-6.7, 106.6), (-6.7, 107.8), (-3.0, 107.8)], I, J)
    # The load enters the full 19.6-wide root. The taper grows inside
    # the frame guides, entirely behind the front hoop.
    shoe = xy(
        [
            (9.8, -15.0),
            (9.8, -8.70),
            (24.35, 6.14),
            (24.35, 7.65),
            (-24.35, 7.65),
            (-24.35, 6.14),
            (-9.8, -8.70),
            (-9.8, -15.0),
        ],
        -3.80,
        0.0,
    )
    edges = [e for e in shoe.Edges() if abs(e.Length() - 3.8) < 1e-6 and e.Center().y > -10]
    shoe = shoe.Solids()[0].fillet(0.62, edges)
    # Through mortise. The peg is trapped axially by the hatch and back.
    mortise = roundedge(B(-5.34, 5.34, -18, -12, 36.20, 40.11), 0.66, "|Y")
    body = join(a, tooth, shoe)
    # A continuous inside round spreads the bending load into the rack.
    # Its profile recedes as Y grows, so no ledge appears in the printed orientation.
    root = [
        e
        for e in body.Edges()
        if abs(e.Center().z) < 1e-6 and abs(e.Center().y - J) < 1e-6 and abs(e.Length() - 19.6) < 1e-6
    ]
    assert len(root) == 1
    return minus(body.Solids()[0].fillet(3.80, root), mortise)


def yoke(travel=0.0):
    # Two compliant lips decelerate the carriage just before the upper shoulders touch.
    bar = join(B(-23.38, 23.38, F, -17.08, 36.12, 40.6), B(-9.8, 9.8, -18, -16.98, 36.12, 40.6))
    bar = minus(bar, cyl(0, 34.2, 3.15, -24, -15), *pair(B(5.30, 19.53, -23, -16.93, 38.43, 41.5)))
    compression = max(0.0, travel - (16.0 - BUMPER))

    def limit(x):
        return 40.6 - compression * bend((x - 5.30) / 12.05)

    flex = P(strip(4.98, 18.78, limit, 1.39), F, -17.80)
    flex = join(
        flex,
        P(
            [
                (16.18, 40.02),
                (16.18, limit(16.18)),
                (17.35, 40.6 + BUMPER - compression),
                (18.55, limit(18.55)),
                (18.55, 40.02),
            ],
            F,
            -17.80,
        ),
    )
    bar = join(bar, *pair(flex), *pair(cyl(PIN_X, PIN_Z, PIN_R, -18.60, -12.26)))
    plug = roundedge(B(-5.18, 5.18, -17.68, -13.17, 36.49, 40.11), 0.66, "|Y")
    plug = minus(
        plug, cyl(0, 34.2, 3.15, -19.0, -17.015), S([(-17.03, 37.35), (-15.95, 36.3), (-17.03, 36.3)], -3, 3)
    )
    return join(bar, plug)


def button():
    # Captive stepped gate, assembly inserts from the rear of the cowl.
    s = join(
        B(-11.45, 44.35, F, J, 107.8, 116.4),
        B(15, 28, F, J, 105.45, 118.75),
        B(-11.45, -7.5, F, J, 105.6, 118.6),
    )
    s = minus(s, B(-3.8, 8.15, -17.18, -12, 106, 118), cyl(-12.6, 112.1, 1.78, -23, -12))
    # Front-edge knurling is also tactile on the side of the thumb pad.
    s = bevel(s, 0.83, ">X")
    for h in [109.9, 112.1, 114.3]:
        s = minus(s, cq.Solid.makeCylinder(0.64, 6, (44.48, -20.8, h), (0, 1, 0)))
    return s


def pilot(x, z, y0, y1, r=1.27):
    d = 0.671 * r
    return join(cyl(x, z, r, y0, y1), P([(x - d, z + d), (x + d, z + d), (x, z + 1.44 * r)], y0, y1))


def frame(gap, crush=PRELOAD, travel=0.0, side_outset=0.0, side_cut=None):
    side_edge = 43.5 + side_outset
    back = P(
        hull([(33, -8), (side_edge, 1), (side_edge, 24), (34, 38), (34, 108), (30, 119), (23, 125)]),
        9.35,
        12.5,
    )
    # Gabled ends replace the ceilings of the long lightening slots.
    rear_slot = roundedge(
        P(
            [(15.90, 36.0), (19.15, 32.5), (24.10, 36.0), (28.74, 94.41), (24.86, 100.10), (20.59, 94.78)],
            8,
            14,
        ),
        0.33,
        "|Y",
    )
    short_slot = P([(15.6, 110.30), (27.15, 110.30), (21.375, 116.36)], 8, 14)
    back = minus(back, *pair(rear_slot), *pair(short_slot))
    slab = B(-33, 33, -12.75, 12.5, -8, -4.35)
    foot = P([(32, -8), (37, -8), (side_edge, -1.5), (side_edge, -1.1), (32, -1.1)], -12.75, 12.5)
    side = S(
        [(-12.75, -1.27), (-12.75, 24), (-7, 22.8), (7, 22.8), (12.5, 24), (12.5, -1.27)],
        side_edge - 3.0,
        side_edge,
    )
    side = minus(
        side,
        side_cut
        if side_cut is not None
        else cq.Workplane("YZ", origin=(39, -0.4, 15)).slot2D(15.5, 5.5, 24).extrude(6).val(),
    )
    plate = outer(-12.75, -9.15)
    skid = P([(29, -8), (37, -8), (side_edge, -1.5), (side_edge, 24), (37.7, 34), (29, 34)], -12.75, -9.15)
    # Support the springs from the back without closing off the shelf's assembly passage.
    support = join(
        P(
            [
                (10.05, 18.55),
                (28.10, 0.26),
                (28.10, -3.94),
                (31.31, -3.94),
                (31.31, 10.36),
                (32.15, 12.58),
                (32.15, 52.30),
                (10.05, 52.30),
            ],
            -16.75,
            -12.65,
        ),
        P([(30.85, 23.80), (37.60, 31.10), (37.60, 41.95), (30.85, 41.95)], -16.75, -12.5),
    )
    support = minus(
        support,
        B(23.90, 39, -18, -12.57, 50.28, 55),
        S([(-12.70, -4.03), (-17.25, 0.62), (-17.25, -6), (-12.70, -6)], 27.0, 33.0),
    )
    topguide = S([(-12.42, 90.18), (-12.75, 90.18), (-17.0, 94.5), (-17.0, 100), (-12.42, 100)], 8.1, 37.55)
    topguide = join(
        topguide, S([(-16.80, 94.43), (-19.22, 96.99), (-19.22, 97.42), (-16.80, 97.42)], 8.10, 37.55)
    )
    body = join(plate, slab, back, *pair(foot), *pair(skid), *pair(side), *pair(support), *pair(topguide))
    body = minus(
        body,
        P(hull([(28.10, -4.35), (28.10, 12.72), (0.04, 41.44)]), -18, -8),
        *pair(B(13, 23, -6, 6, -10, -2)),
    )
    # The track opens towards -Y. Its front bearing face is on the removable cowl.
    groove = B(12.47, 39, -18.0, -11.75 + DEPTH, LO - GUIDE, HI + GUIDE)
    channel = S(
        [(-18, 35.67), (-11.95, 35.67), (-11.95, 55.92), (-13.05, 57.16), (-18.0, 57.16)],
        PIN_X - 1.98,
        PIN_X + 1.98,
    )
    ramp = S([(-11.35, 42.0), (-16.75, 47.50), (-18, 47.50), (-18, 41.0), (-11.35, 41.0)], 12.47, 39.0)
    body = minus(body, *pair(groove), *pair(channel), *pair(ramp))
    # Guarded guides in the plate replace cantilevers in the moving parts.
    window = P([(32.44, 27.6), (36.4, 27.6), (36.4, 53.10), (34.42, 55.43), (32.44, 53.10)], -13.20, -8.75)
    body = minus(body, *pair(window), B(-2.60, 2.60, -10.5, 10.5, -8.3, -4.35))
    if crush is not None:
        body = join(body, *pair(guide_bridge(crush)))
    body = join(body, stop_bridge(travel))
    # Bore shoulders and positive case datums; one elongated socket per pair.
    body = join(body, *pair(cyl(GX, GZ, 4.62, -12.87, -12.56)))

    # Registration bosses point toward the cover. Ramp up from the frame.
    def key(x, z):
        rib = registered(x, z, 1.42, 12.75, 1.29).mirror("XZ")
        lower = S(
            [(-12.35, z - 1.61), (-14.39, z + 0.68), (-14.39, z + 2.0), (-12.35, z + 2.0)], x - 2.0, x + 2.0
        )
        return rib.intersect(lower)

    body = join(body, key(12.35, 122.55), key(-34.92, 24.0))
    # Clip spring. The nose bears against solid back, between the lightening slots.
    if gap is None:
        return minus(body, *[pilot(x, z, -18, -9) for x, z in bolts])
    yi = 12.5 + gap
    tip = 12.5 + (1.10 if gap < 4 else 2.20)
    spring = S(
        [
            (11.9, 125),
            (yi + 0.95, 125),
            (yi + 3.45, 122.5),
            (yi + 3.45, 57),
            (yi + 4.30, 47),
            (yi + 1.5, 47),
            (tip, 54),
            (tip, 56),
            (yi, 60),
            (yi, 116.8),
            (12.5, 116.8),
            (11.9, 117),
        ],
        -14,
        14,
    )
    for h in [50.5, 53.5, 56.5]:
        spring = minus(spring, cutslot(-7, h, 7, h, 0.72, yi + 3.45 + (57 - h) * 0.085 - 0.48, yi + 5))
    body = join(body, spring)
    # Rounded transition at inside of spring.
    es = [e for e in body.Edges() if abs(e.Center().y - yi) < 0.01 and abs(e.Center().z - 116.8) < 0.01]
    if es:
        body = body.Solids()[0].fillet(2.15, es)
    return minus(body, *[pilot(x, z, -18, -9) for x, z in bolts])


def bores(o, lower=False):
    return minus(o, *[cyl(x, z, 1.7, -30, -12) for x, z in bolts if (not lower or z < 58)])


def cowl():
    from shell import cowl as make

    return make()


def door():
    from shell import hatch

    return hatch()


def spring_shape(pars, stroke=0, free=False):
    # Offsets of a neutral curve with circular feet at the two axes.
    # Use arc segments with a tight chord tolerance for the hairpins.
    pts, _ = trace(pars, stroke, free, 0.34)
    depth = pars[5]
    pad = pars[6]
    w = pars[4] / 2
    y = -22.225 if pars == RESET else -19.825 - depth / 2
    d = np.gradient(pts, axis=0)
    normal = np.column_stack([-d[:, 1], d[:, 0]]) / np.linalg.norm(d, axis=1)[:, None]

    # Cubic interpolants evaluated piecewise to avoid highly oscillatory spans.
    def spl(x):
        return cq.Edge.makeSpline([cq.Vector(float(u), y, float(z)) for u, z in x], tol=1e-6)

    l = pts + w * normal
    r = pts - w * normal

    def V(p):
        return cq.Vector(float(p[0]), y, float(p[1]))

    edges = []
    # Split by index along the curve, sharing end points.
    for side in (l, r[::-1]):
        if edges:
            edges.append(cq.Edge.makeLine(V(l[-1]), V(r[-1])))
        for a in range(0, len(side) - 1, 14):
            v = side[a : a + 15]
            edges.append(spl(v) if len(v) > 2 else cq.Edge.makeLine(*[V(x) for x in v]))
    edges.append(cq.Edge.makeLine(V(r[0]), V(l[0])))
    strip = cq.Solid.extrudeLinear(cq.Wire.assembleEdges(edges), [], (0, depth, 0))
    spring = join(strip, *[cyl(x, z, pad, y, y + depth) for x, z in pts[[0, -1]]])
    # Full-depth end bearing pads maintain axial capture of the thinner reset spring.
    if pars == RESET:
        spring = join(spring, *[cyl(x, z, pad, -22.225, -13.375) for x, z in pts[[0, -1]]])
    if pars != RESET:
        spring = join(spring, *[cyl(x, z, 1.28, -23.95, -22.28) for x, z in pts[[0, -1]]])
    return spring


def get_pose(q, travel, push, power, reset, key="3", overtravel_frame=frame):
    p = q["Rotor"].rotate((GX, 0, GZ), (GX, 1, GZ), m.degrees(travel / RI))
    return {
        "Frame": q["Frame" + key]
        if travel >= -0.55 + STOP_TRAVEL
        else overtravel_frame(3.45 if key == "3" else 5.35, PRELOAD, travel),
        "Cowl": q["Cowl"],
        "Hatch": q["Hatch"],
        "Lift": q["Lift"].translate((0, 0, travel)),
        "R": p,
        "L": mirror(p),
        "Right": q["Right"].translate((ratio * travel, 0, 0)),
        "Left": q["Left"].translate((-ratio * travel, 0, 0)),
        "Release": q["Release"].translate((-push, 0, 0)),
        "Power": power,
        "Reset": reset,
    }


def check(name, q):
    print(name, len(q.Solids()), round(q.Volume(), 3), q.isValid(), flush=True)
    assert len(q.Solids()) == 1 and q.isValid() and q.Volume() > 0, name
    return q.Solids()[0]


def for_print(name, q):
    from arm import SLOPE
    from shell import ANGLE

    if name.startswith("Frame") or name == "TestTrack":
        pr = q
    elif name == "Follower":
        pr = q.rotate((0, 0, 0), (1, 0, 0), 68.5)
    elif name.startswith(("Right", "Left")) or name == "TestRunner":
        pr = q.rotate((0, 0, 0), (1, 0, 0), 90.0 - m.degrees(m.atan(SLOPE)))
    elif name.startswith("Keeper"):
        pr = q.rotate((0, 0, 0), (0, 1, 0), -90)
    elif name.startswith("Clip"):
        pr = q.rotate((0, 0, 0), (0, 1, 0), 90)
    elif name in ("Cowl", "TestHead"):
        pr = q.rotate((0, 0, 0), (1, 0, 0), 90.0 - m.degrees(m.atan(ANGLE)))
    elif name in ("Rotor", "Release", "TestBack", "Power", "Soft"):
        pr = q.rotate((0, 0, 0), (1, 0, 0), -90)
    else:
        pr = q.rotate((0, 0, 0), (1, 0, 0), 90)
    b = pr.BoundingBox()
    return pr.translate((-b.xmin, -b.ymin, -b.zmin))


def test_track(chassis):
    from arm import plane

    race = chassis.intersect(B(10.05, 38, -17, -8, 25.3, 57.7))
    wall = S([(-16.75, 33.15), (plane(33.15), 33.15), (plane(42.06), 42.06), (-16.75, 42.06)], 32.45, 37.58)
    return join(race, wall)


if __name__ == "__main__":
    raise SystemExit("Run kc_s603.py OUTPUT to build the complete model.")
