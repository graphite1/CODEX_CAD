"""KC-S603 G. M3 heat-set sockets. All dimensions in mm, z up and y toward pouch.

The unmodified parts and the machine coordinates come from the F release. This
module accepts STEP solids in those coordinates, never meshes. It does not
change the previous release, and does not scale the latch or the gear train.
"""

from dataclasses import dataclass
from math import hypot

import cadquery as cq

from stock import drive, keeper, shell

B, S, P = drive.B, drive.S, drive.P
pair, cyl, join, minus = drive.pair, drive.cyl, drive.join, drive.minus

PILOTS = (3.6, 3.8, 4.0, 4.2)
BOLTS = [(s * x, z) for x, z in ((34.5, 7.0), (27.8, 54.0), (21.45, 74.0), (20.6, 124.10)) for s in (1, -1)]
XCLIP, ZCLIP = 8.30, 120.60
SETBACK = 0.15
OUTER = 4.80


@dataclass(frozen=True)
class Plan:
    group: str
    bore: float = 4.0

    def __post_init__(self):
        if self.group not in ("S", "L") or not 3.6 <= self.bore <= 4.2:
            raise ValueError("Use S or L and a pilot diameter in 3.60 .. 4.20 mm")

    @property
    def extra(self):
        return 2.0 if self.group == "L" else 0.0

    @property
    def phone(self):
        return 0.75 + self.extra

    @property
    def clip(self):
        return self.phone + 0.55 + self.extra

    @property
    def cap(self):
        return 4.0 + self.extra

    @property
    def depth(self):
        return self.cap + 0.68

    @property
    def ear(self):
        return 15.45 if self.group == "S" else 17.12

    @property
    def axle_start(self):
        return -15.03 if self.group == "S" else -14.24

    @property
    def code(self):
        return (
            f"{self.group}{self.bore:.2f}".replace(".", "").rstrip("0")
            if self.bore != 4
            else self.group + "40"
        )


def front(z):
    return -12.87 if z == 74.0 else -12.75


def check(q):
    solids = q.Solids()
    if len(solids) != 1 or not q.isValid() or not solids[0].isValid():
        raise ValueError(f"Expected a single valid solid, got {len(solids)}")
    return solids[0]


def grow_depth(frame, delta):
    # Keep the middle stop bridge and its preload intact. Extend only the
    # side cheeks, base slab, and top struts by their exact planar sections.
    far = B(-60, 60, 0, 40, -14, 160).cut(B(-3.5, 3.5, -1, 10.69, -14, 0))
    stationary = frame.cut(far)
    moved = frame.intersect(far)
    spans = []
    for face in stationary.Faces():
        b = face.BoundingBox()
        if b.ylen < 1e-5 and min(abs(b.ymin), abs(b.ymin - 10.69)) < 1e-5:
            spans.append(cq.Solid.extrudeLinear(face.outerWire(), face.innerWires(), (0, delta, 0)))
    assert len(spans) == 9, len(spans)
    result = join(stationary, *spans, moved.translate((0, delta, 0)))
    assert abs(result.Volume() - frame.Volume() - sum(p.Volume() for p in spans)) < 0.1
    # Clear the small strip below the rear panel after moving the wall.
    # Cutting the extension a layer lower would also split the stop crown.
    result = minus(result, B(-3.51, 3.51, 9.20, 9.35 + delta, -4.35, 0.1))
    return check(result)


def reslope(result, offset):
    # Reverse the short horizontal step introduced in the cheek opening at
    # the plane of extension. Both slopes rise approximately one for one.
    patch = B(40.75, 43.75, -8.30, 7.34 + offset, 8.9, 22.32)
    port = S(
        [
            (-8.10, 10.10),
            (-4.40, 9.8),
            (7.05 + offset, 12.50),
            (7.05 + offset, 13.39),
            (0.80 + 0.45 * offset, 21.28),
            (-8.10, 10.78),
        ],
        40.40,
        44.12,
    )
    return check(minus(join(result, *pair(patch)), *pair(port)))


def forward_pad(x, z, face):
    # The pocket has a closed back. A 1:1.15 ramp carries the added stock in
    # the upright print, even on the deeper version. Leave clearance to the phone.
    width = 4.55
    start = -9.42
    z0 = z - 4.48
    slab = S(
        [(start, z0 - 1.15 * (face - start)), (face, z0), (face, z + 4.48), (start, z + 4.48)],
        x - width,
        x + width,
    )
    return slab


def blank_frame(q, plan, thickness=14):
    offset = plan.phone
    b = plan.clip - offset
    result = reslope(grow_depth(q, offset), offset)

    def rail(z0, z1):
        face = offset - (thickness + 0.90) / 2
        y0 = -9.42
        rise = max(3.5, (face - y0) * 1.10)
        block = S([(y0, z0), (face, z0 + rise), (face, z1 - 4.0), (y0, z1)], 32.5, 36.62)
        edges = [edge for edge in block.Edges() if abs(edge.Center().y - face) < 1e-5]
        return block.Solids()[0].fillet(0.65, edges)

    # Move the two lower screws away from the slots. Fill the obsolete
    # printed pilot before machining the offset heat-set pocket.
    old = B(24.90, 27.90, -12.75, -9.15, 52.48, 56.05)
    pads = [forward_pad(x, z, offset - 7.75) for x, z in BOLTS if x > 0]
    crown = P([(15.0, 126.3), (16.17, 128.58), (25.03, 128.58), (26.2, 126.3)], -12.75, -8.97)
    # The clip shoe and its bearing land move together. The gap to the pouch
    # and both edge-printed springs are unchanged from F.
    shoe = S(
        [
            (8.02, 115.15),
            (9.38, 113.62),
            (12.5 + b, 113.62),
            (13.30 + b, 114.85),
            (13.30 + b, 123.70),
            (14.62 + b, 125.02),
            (14.62 + b, 126.36),
            (9.81, 126.36),
            (8.02, 124.57),
        ],
        -14.40,
        14.40,
    )
    bed = S([(12.19, 40.6), (12.50 + b, 44.6), (12.50 + b, 118.0), (12.19, 118.0)], -14.40, 14.40)
    perch = join(shoe, bed).translate((0, offset, 0))
    stock = [old, crown, rail(-1.2, 25.5), rail(57.4, 111.8), *pads]
    return check(join(result, perch, *[bar for solid in stock for bar in pair(solid)]))


def funnel(center, axis, radius):
    # A small lead-in keeps the insert centred and takes some displaced material.
    mouth = tuple(p - a * 0.04 for p, a in zip(center, axis))
    return cq.Solid.makeCone(radius + 0.37, radius, 0.37, mouth, axis)


def arch(r, hi=1.16):
    # Truncated roof. A short bridge instead of a large void above the
    # knurl. The circular portion bears around the bottom and side walls.
    h = r * hi
    half = r * 1.412 - h
    return [(-0.735 * r, 0.677 * r), (0.735 * r, 0.677 * r), (half, h), (-half, h)]


def ear_roof(x0, x1, radius, hi):
    co = 1 / hypot(1, shell.ANGLE)
    si = co * shell.ANGLE
    section = [(keeper.PY0 + co * u - si * v, keeper.PZ + si * u + co * v) for v, u in arch(radius, hi)]
    return S(section, x0, x1)


def pocket(x, y, z, sign, radius, depth, roof=1.16):
    end = y + sign * depth
    start = y - sign * 0.20
    lo, hi = sorted((start, end))
    bore = join(cyl(x, z, radius, lo, hi), P([(x + v, z + u) for v, u in arch(radius, roof)], lo, hi))
    return join(bore, funnel((x, y, z), (0, sign, 0), radius))


def drill(stock, plan):
    holes = [pocket(x, front(z), z, 1, plan.bore / 2, plan.depth) for x, z in BOLTS]
    holes.extend(pocket(x, 13.30 + plan.clip, ZCLIP, -1, plan.bore / 2, plan.depth) for x in (XCLIP, -XCLIP))
    return check(minus(stock, *holes))


def hatch(q):
    # Restore the flat skin and body in the two old wells. Neither intersects
    # a decorative groove. New seats keep the F screw head and entry plane.
    plugs = [cyl(26.4, 54.0, 3.6, shell.FACE, -22.86), cyl(26.4, 54.0, 2.0, -23.9, -12.75)]
    stock = join(q, *[elem for plug in plugs for elem in pair(plug)])
    return check(
        minus(
            stock, *[item for x in (-27.8, 27.8) for item in (cyl(x, 54, 1.70, -44, -12), shell.seat(x, 54))]
        )
    )


def shoulder(stock):
    # Smooth scallops for the 10 mm iron barrel and tool access. The
    # conical fade leaves the original deep screw seat untouched.
    y, z = keeper.PY0, keeper.PZ
    approach = cq.Solid.makeCone(3.30, 5.38, 2.34, (21.55, y, z), (1, 0, 0))
    path = keeper.pin(23.89, 48.0, y, z, 5.38)
    return check(minus(stock, *pair(join(approach, path))))


def blank_cowl(q, plan):
    if plan.ear > keeper.OUTER:
        # This collar starts on the original sloping build face. Its two
        # shoulders stop short of the nearby counterbore and cam follower.
        collar = S(
            [
                (shell.fore(128.08), 128.08),
                (shell.fore(134.69), 134.69),
                (-35.21, 139.52),
                (-29.05, 139.52),
                (-26.56, 137.03),
                (-26.56, 130.18),
                (-28.66, 128.08),
            ],
            keeper.OUTER - 0.43,
            plan.ear,
        )
        q = join(q, collar)
    q = shoulder(q)
    # Sink the button head slightly to obtain useful engagement even with a
    # short insert. Keep the common M3 x 30 pin and both bearing surfaces.
    y, z = keeper.PY0, keeper.PZ
    return check(
        minus(q, keeper.pin(-17.0, plan.axle_start, y, z, 3.14), ear_roof(-17.0, plan.axle_start, 3.14, 1.35))
    )


def cowl_pocket(stock, plan):
    y, z = keeper.PY0, keeper.PZ
    # Straight through this ear only. Fit from the OUTSIDE of the empty cowl.
    # The identical left and centre original clearance/bearing holes remain.
    bore = keeper.pin(keeper.EAR - 0.02, plan.ear + 0.20, y, z, plan.bore / 2)
    return check(
        minus(
            stock,
            bore,
            ear_roof(keeper.EAR - 0.02, plan.ear + 0.20, plan.bore / 2, 1.32),
            funnel((plan.ear, y, z), (-1, 0, 0), plan.bore / 2),
        )
    )


def pawl(plan, length=162.0):
    # Keep the complete pin slot and its pivot. Extend only the free end so
    # the hook retains the same reach relative to the new handset plane.
    pts = keeper.profile(length)
    for i in (9, 10, 11, 12):
        x, z = pts[i]
        pts[i] = (x + plan.phone, z)
    axis_y, axis_z = keeper.PY0, keeper.PZ
    arm = S([(axis_y + u, axis_z + v) for u, v in pts], keeper.XIN, keeper.XOUT)
    arm = drive.roundedge(arm, 0.94, "|X")
    arm = cq.Workplane(obj=arm).faces(">X or <X").edges().chamfer(0.43).val()
    for v in (16.4, 19.6, 22.8):
        u = -3.87 + 11.92 * (v - 6.10) / (length + keeper.FREE - axis_z - 4.40 - 6.10)
        arm = minus(arm, keeper.pin(keeper.XIN - 1, keeper.XOUT + 1, axis_y + u - 0.23, axis_z + v, 0.80))
    return check(
        minus(
            arm, keeper.cam_slot(), keeper.pin(keeper.XIN - 1, keeper.XOUT + 1, axis_y, axis_z, keeper.R_BORE)
        )
    )
