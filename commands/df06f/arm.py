"""Sloped common print datum for KC-S603. Geometry in installed coordinates."""

from math import hypot

import cadquery as cq

from duraforce_mk6r import (
    CAM_GAP,
    GX,
    GZ,
    HI,
    LO,
    PIN_R,
    PIN_X,
    PIN_Z,
    RO,
    B,
    H,
    P,
    S,
    join,
    minus,
    rack,
    ratio,
)

SLOPE = 0.151


def plane(z):
    return -15.35 - SLOPE * (z - LO)


def mask(front=0.0, y=16.0):
    return S([(plane(25) + front, 25), (plane(125) + front, 125), (y, 125), (y, 25)], -6, 60)


def tab(outset=1.5):
    def edge(z):
        return PIN_X - PIN_R * hypot(1, ratio) - CAM_GAP - (z - PIN_Z) * ratio

    web = P(
        [
            (14.7, LO + 0.8),
            (15.5, LO),
            (38.55 + outset, LO),
            (42.55 + outset, 36.6),
            (42.55 + outset, HI),
            (23.86, HI),
            (23.86, 35.86),
            (edge(35.86), 35.86),
            (edge(HI), HI),
            (14.7, HI),
        ],
        -18.0,
        -11.75,
    )
    es = [e for e in web.Edges() if abs(e.Center().z - 35.86) < 0.01 and abs(e.Length() - 6.25) < 0.001]
    return web.Solids()[0].fillet(0.40, es).intersect(mask()).clean()


def wing(kind="Firm", loaded=0.0):
    from kc_s603_side import flex

    # The two runners and front armour share the print plane. The upper key
    # enters the back, clear of the idler. No suspended floor.
    low = [(u, GZ + RO + 0.20 - v) for u, v in rack(7.30, 41.55, GX, -4, 1)]
    bar = P(low + [(41.55, 100), (8.35, 100), (7.30, 98.95)], -27, H)
    bar = minus(bar, B(3.9, 41.8, -19.55, -15.0, 94.0, 97.83))
    skirt = P(
        [(40.05, LO), (44.05, 36.60), (45.82, 39.25), (45.82, 52.5), (44.1, 56.5), (40.05, 55.0)],
        -21.0,
        -10.65,
    )
    cheek = P(
        [(40.05, 44), (45.82, 44), (45.82, 80.8), (41.56, 80.8), (41.56, 99.5), (40.05, 97.65)], -27, -10.78
    )

    finger = flex(loaded, kind)
    gus = P([(34.8, 83.96), (40.2, 78.26), (40.2, 84.3), (34.8, 84.3)], -24.0, H)
    body = join(bar, skirt, cheek, finger, gus).intersect(mask()).clean()
    from kc_s603_side import SIDE

    wall = SIDE[kind]

    # A continuous corner arris echoes the upper shell.
    def rim(z):
        pts = [
            (wall - 1.13, plane(z) - 0.01),
            (wall + 2.0, plane(z) - 0.01),
            (wall + 2.0, plane(z) + 3.4),
            (wall - 1.13, plane(z) - 0.01),
        ]
        return cq.Wire.makePolygon([(x, y, z) for x, y in pts])

    cham = cq.Solid.makeLoft([rim(34.0), rim(102.0)], ruled=True)
    whole = minus(join(tab(), body), cham)

    # Short chevrons on the outer face. Both walls have positive print draft.
    def notch(z):
        def rim(h, w):
            return cq.Wire.makePolygon(
                [
                    (wall - h, y, z + v)
                    for y, v in [(-14.5, w), (-14.5, -w), (-4.25, 6.12 - w), (-4.25, 6.12 + w)]
                ],
                close=True,
            )

        return cq.Solid.makeLoft([rim(-0.08, 1.06), rim(0.67, 0.18)], ruled=True)

    return minus(whole, *[notch(z) for z in (54.5, 59.2, 63.9)])
