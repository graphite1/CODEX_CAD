"""Positive upper retention, KC-S603 F. Units mm, radians. The phone enters head first.
Two copies of one lever. Coaxial M3 pivot. The double-taper cam pin slides sideways into the vertical rack.
"""

from math import acos, atan2, cos, degrees, hypot, radians, sin, tan

import cadquery as cq

from duraforce_mk6r import B, S, join, minus, roundedge

PY0, PZ = -32.50, 133.30
B0, A0 = 7.50, 10.00  # pin offset from pivot at seated stop
PIN_Y, PIN_Z = PY0 + B0, PZ + A0
R_PIN, R_SLOT = 2.45, 2.72
R_BORE = 1.71
XIN, XOUT = 3.63, 10.03
HALF_CENTRE, EAR, OUTER = 3.25, 10.41, 15.45
PIN_END = 13.85
CHORD, FLAT = 2.21, 21.5
FREE = 3.40
REACH = 0.65
NOMINAL = 162.0
FULL = radians(20.0)
BIAS = radians(8.4)
END = (B0 * cos(FULL) + (A0 + 16) * sin(FULL), (A0 + 16) * cos(FULL) - B0 * sin(FULL))
U = (B0 + END[0]) / 2 - (END[1] - A0) / (2 * tan(BIAS))
V = (A0 + END[1]) / 2 + (END[0] - B0) / (2 * tan(BIAS))
R = hypot(U - B0, V - A0)
start = atan2(A0 - V, B0 - U) - 1.15 / R
finish = atan2(END[1] - V, END[0] - U) + 0.70 / R


def angle(t, offset=0.0, dy=0.0, dz=0.0):
    # A circle fixed to the lever intersects the circle on which the pin lies
    # in lever coordinates. Select the continuous branch through (B0,A0).
    b = B0 + dy
    a = A0 + t + dz
    d = hypot(a, b)
    r = hypot(U, V)
    return atan2(a, b) - atan2(V, U) + acos((d * d + r * r - (R + offset) ** 2) / (2 * d * r))


def turn(shape, t):
    return shape.rotate((0, PY0, PZ), (1, PY0, PZ), degrees(angle(t)))


def pin(x0, x1, y, z, r):
    return cq.Solid.makeCylinder(r, x1 - x0, (x0, y, z), (1, 0, 0))


def cam_slot(x0=XIN - 1, x1=XOUT + 1):
    def pt(a, r, dr=0.0):
        return (PY0 + U + r * cos(a) - dr * sin(a), PZ + V + r * sin(a) + dr * cos(a))

    m = (start + finish) / 2
    lo, hi = R - R_SLOT, R + R_SLOT
    return (
        cq.Workplane("YZ", origin=(x0, 0, 0))
        .moveTo(*pt(start, lo))
        .threePointArc(pt(m, lo), pt(finish, lo))
        .threePointArc(pt(finish, R, R_SLOT), pt(finish, hi))
        .threePointArc(pt(m, hi), pt(start, hi))
        .threePointArc(pt(start, R, -R_SLOT), pt(start, lo))
        .close()
        .extrude(x1 - x0)
        .val()
    )


def profile(length=NOMINAL):
    h = length + FREE - PZ
    tip = REACH - PY0
    return [
        (-5.55, -2.25),
        (-2.25, -5.55),
        (2.25, -5.55),
        (12.55, 1.92),
        (19.25, 10.8),
        (21.42, 16.35),
        (21.55, 22.25),
        (20.44, h - 2.32),
        (20.85, h),
        (tip - 0.75, h),
        (tip, h + 0.75),
        (tip, h + 3.40),
        (tip - 2.87, h + 5.75),
        (17.55, h + 5.75),
        (13.5, h + 3.15),
        (8.05, h - 4.40),
        (-3.87, 6.10),
        (-5.55, 2.40),
    ]


def pawl(length=NOMINAL):
    # Same part for L/R. Full-through arc, no print support in the bearing.
    arm = S([(PY0 + u, PZ + v) for u, v in profile(length)], XIN, XOUT)
    arm = roundedge(arm, 0.94, "|X")
    arm = cq.Workplane(obj=arm).faces(">X or <X").edges().chamfer(0.43).val()
    for v in (16.4, 19.6, 22.8):
        # The ramp joins vertices 15 and 16 of the cam plate.
        u = -3.87 + 11.92 * (v - 6.10) / (length + FREE - PZ - 4.40 - 6.10)
        arm = minus(arm, pin(XIN - 1, XOUT + 1, PY0 + u - 0.23, PZ + v, 0.80))
    return minus(arm, cam_slot(), pin(XIN - 1, XOUT + 1, PY0, PZ, R_BORE))


def driver():
    # Female dovetail. The two identical keepers capture the head from both sides.
    neck = S(
        [
            (-16.75, 105.32),
            (-13.05, 105.32),
            (-13.05, 127.38),
            (-10.12, 130.15),
            (-10.12, 147.55),
            (-12.80, 150.85),
            (-16.75, 150.85),
        ],
        -3.25,
        3.25,
    )
    edges = [
        e
        for e in neck.Edges()
        if e.Center().z > 122 and abs(e.Length() - 6.5) < 1e-5 and abs(e.Center().x) < 1e-5
    ]
    neck = neck.Solids()[0].fillet(0.98, edges)
    slot = S([(-17.0, 139.12), (-13.16, 137.35), (-13.16, 147.84), (-17.0, 146.02)], -4.0, 4.0)
    # Short central key limits each double-supported roof to just over 4 mm.
    # It also reduces rotation at the head.
    key = B(-3.25, 3.25, -16.75, -12.40, 141.55, 143.65)
    return join(minus(neck, slot), key)


def follower():
    # Side-entry double taper at right angles to the direction of actuation.
    insert = S(
        [
            (-27.85, 140.91),
            (-18.25, 137.15),
            (-16.95, 137.15),
            (-16.95, 139.34),
            (-13.36, 137.73),
            (-13.36, 147.45),
            (-16.95, 145.82),
            (-16.95, 147.32),
            (-23.26, 147.32),
            (-27.85, 144.94),
        ],
        -3.25,
        3.25,
    )
    insert = minus(insert, B(-4.0, 4.0, -17.10, -12.75, 141.38, 143.82))
    stud = pin(-PIN_END, PIN_END, PIN_Y, PIN_Z, R_PIN)
    stud = cq.Workplane(obj=stud).faces(">X or <X").edges().chamfer(0.35).val()

    # A chord on the unloaded sector gives the horizontal pin a real
    # bed contact. The working arc is checked over all 663 positions.
    def edge(z):
        return PIN_Y - (CHORD + (z - PIN_Z) * sin(radians(FLAT))) / cos(radians(FLAT))

    flat = S([(edge(131.0), 131.0), (edge(154.0), 154.0), (-5.0, 154.0), (-5.0, 131.0)], -16.0, 16.0)
    return join(insert, stud).intersect(flat).clean()


def latch_cover(old):
    from shell import pivots

    return pivots(old)
