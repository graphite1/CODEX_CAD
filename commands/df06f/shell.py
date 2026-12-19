"""Two front shells. The spring and lower guides share a flat structural cover."""

import cadquery as cq

from arm import plane
from duraforce_mk6r import (
    GX,
    GZ,
    B,
    D,
    P,
    S,
    bevel,
    bolts,
    cutslot,
    cyl,
    join,
    minus,
    outer,
    pair,
    xy,
)

ANGLE = 0.193
FACE = -26.48


def fore(z):
    return -25.85 - ANGLE * (z - 58.23)


def seat(x, z):
    return join(cyl(x, z, 3.48, -45, -25.72), cq.Solid.makeCone(3.48, 1.60, 1.88, (x, -25.72, z), (0, 1, 0)))


def mount(q, upper=False):
    return minus(
        q,
        *[piece for x, z in bolts if (z > 58) == upper for piece in (cyl(x, z, 1.70, -44, -12), seat(x, z))],
    )


def hatch():
    # Main spring, shoe and two outer runners enter from the rear.
    foot = outer(D, -12.75).intersect(B(-40, 40, -23, -12, -9, -4.18))
    foot = minus(foot, cyl(0, -2.20, 3.15, -24, -12.0), B(-11, 11, -17, -12, -4.46, 0))
    sides = outer(D, -12.75).intersect(B(32.45, 39, -23, -12, -7, 59.25))
    sides = join(sides, P([(32.60, 1.5), (31.65, 3.9), (31.65, 10.1), (32.60, 12.5)], D, -12.75))
    stop = join(B(8.08, 37.7, D, -12.75, 56.6, 59.25), B(23.91, 37.7, D, -12.75, 50.6, 59.25))
    # The large wheel reaches 58.25 at the bottom of its sweep. Keep 0.48 radial clearance.
    stop = minus(stop, B(7.9, 38, -17.08, -12, 57.77, 60))
    tie = B(-10, 10, D, -17.1, 56.6, 59.25)
    p = outer(FACE, D).intersect(B(-40, 40, -28, -22, -9, 59.25))
    cheek = P([(36.0, -1.3), (39.92, 2.62), (39.92, 11.15), (37.7, 16.50), (36.0, 16.50)], FACE, -12.75)
    p = join(bevel(p, 0.6, "<Y"), *pair(cheek), *pair(cyl(34.5, 7, 5.16, FACE, D)))
    shell = join(p, foot, *pair(sides), *pair(stop), tie)
    shell = minus(shell, *pair(P([(31.95, 24.48), (39, 32.0), (39.0, 44.47), (31.95, 44.47)], -17.04, -12)))
    flange = S([(-17.40, 33.82), (plane(33.82), 33.82), (plane(41.75), 41.75), (-17.40, 41.75)], 32.45, 37.7)
    # A broad stop above the outboard runner carries vertical loads.
    pad = B(32.45, 37.70, -17.4, -13.42, 42.0, 44.62)
    shell = join(shell, *pair(flange), *pair(pad))
    p = minus(shell, cutslot(-34.92, 23.7, -34.92, 24.3, 1.65, -14.48, -12))
    p = minus(p, cyl(0, -2, 1.59, -24.31, -22), cutslot(0, 33.35, 0, 50.15, 1.59, -24.31, -22))
    from relief import lower

    return mount(lower(p))


def cowl():
    head = outer(D - 0.1, -12.75).intersect(B(-40, 40, -24, -12, 100.38, 130))
    guard = P(
        [(34.6, 101.25), (37.5, 101.25), (40.85, 104.6), (40.85, 107.43), (34.6, 107.43)], D - 4.1, -12.75
    )
    brow = P(
        [(34.5, 116.77), (40.85, 116.77), (40.85, 118.55), (36.5, 120.2), (34.5, 120.2)], D - 4.1, -12.75
    )
    side = xy([(36.95, D - 4.1), (40.95, D - 4.1), (40.95, D + 0.45)], 95, 125)
    head = join(head, minus(guard, side), minus(brow, side))
    head = minus(
        head,
        B(-33.15, -7.02, D, -12, 102.6, 121.60),
        cyl(-32, 112.1, 1.78, D, -12),
        B(-10, 43, D, -12, 107.45, 116.75),
        B(11, 28, D, -12, 105.1, 119.1),
        B(-7.22, 3.81, -17.18, -12, 99, 124.44),
    )
    # The opening in the cover follows the sloping front plane of the racks.
    # A continuous raised rim surrounds the deep 90-degree head wells.
    high = P(
        [(12.8, 125.5), (16.7, 129.48), (27.22, 129.48), (30.3, 126.40), (29.6, 124.2), (12.8, 124.2)],
        -41.0,
        D,
    )
    face = (
        join(outer(-41.0, D), *pair(high))
        .intersect(
            S(
                [
                    (fore(59.55), 59.55),
                    (D, 59.55),
                    (D, 81.0),
                    (plane(100.35) - 0.32, 100.35),
                    (D, 100.35),
                    (D, 130.0),
                    (fore(130.0), 130.0),
                ],
                -39,
                39,
            )
        )
        .clean()
    )
    # The plate returns to full thickness behind the terminal shoulder.
    post = cyl(GX, GZ, 3, D - 0.3, -12.87)
    shell = join(face, head, *pair(post), *pair(cyl(GX, GZ, 4.62, D - 0.23, D + 0.12)))
    return minus(shell, cyl(12.35, 122.55, 1.65, -14.48, -12))


def pivots(old):
    from keeper import EAR, HALF_CENTRE, OUTER, PY0, PZ, pin

    outer = S(
        [
            (fore(113.0), 113.0),
            (fore(135.0), 135.0),
            (-31.20, 144.32),
            (-29.10, 145.62),
            (-27.72, 144.99),
            (-27.72, 139.62),
            (-14.94, 126.95),
            (-14.94, 122.50),
            (-15.52, 120.55),
            (-23.07, 117.4),
            (-23.07, 113.0),
        ],
        EAR,
        OUTER,
    )
    outer = minus(outer, B(8, 17, -22.85, -12, 98, 121.95))
    inner = S(
        [
            (fore(113.0), 113.0),
            (fore(135.28), 135.28),
            (-34.48, 138.72),
            (-30.52, 138.72),
            (-28.40, 136.26),
            (-28.40, 133.92),
            (-18.64, 125.65),
            (-18.64, 122.65),
            (-23.36, 122.65),
            (-23.36, 113.0),
        ],
        -HALF_CENTRE,
        HALF_CENTRE,
    )
    foot = S([(fore(113.0), 113.0), (fore(126.30), 126.30), (-22.95, 126.30), (-22.95, 113.0)], -OUTER, OUTER)
    body = join(old, foot, inner, *pair(outer))
    body = minus(
        body,
        B(-3.80, 3.81, -17.18, -11, 121, 145),
        pin(-17, EAR + 0.02, PY0, PZ, 1.715),
        pin(EAR - 1, 17, PY0, PZ, 1.27),
    )

    # Teardrop over the transverse pivot, aligned to the tilted print direction.
    def roof(x0, x1, r):
        from math import sqrt

        co = 1 / sqrt(1 + ANGLE**2)
        si = ANGLE * co

        def uv(u, v):
            return PY0 + co * u - si * v, PZ + si * u + co * v

        a = 0.70710678118 * r
        return S([uv(a, -a), uv(a, a), uv(2 * a, 0)], x0, x1)

    body = minus(body, roof(-17, EAR + 0.02, 1.715), roof(EAR, 17, 1.27))
    from relief import upper

    return mount(upper(body), True)
