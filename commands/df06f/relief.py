"""Ruled chamfers and V-grooves. The shoulders close progressively on the bed."""

from math import hypot

import cadquery as cq

from duraforce_mk6r import minus, pair


def panel(points, offsets, deep, func, slope):
    def rim(p, h):
        return cq.Wire.makePolygon([(x, func(z) + h, z + slope * h) for x, z in p], close=True)

    return cq.Solid.makeLoft([rim(points, -0.015), rim(offsets, deep)], ruled=True)


def line(x, z, X, Z, width, func, slope):
    length = hypot(X - x, Z - z)
    a, b = (X - x) / length, (Z - z) / length

    def rim(end, w, d):
        return cq.Wire.makePolygon(
            [
                (x + a * i - b * j, func(z + b * i + a * j) + d, z + b * i + a * j + slope * d)
                for i, j in [(end, -w), (length - end, -w), (length - end, w), (end, w)]
            ],
            close=True,
        )

    return cq.Solid.makeLoft(
        [rim(-0.1, width / 2 + 0.035, -0.035), rim(0.38 * width, 0.054, 0.54 * width)], ruled=True
    )


def upper(s):
    from shell import ANGLE, fore

    def slot(x, z, X, Z, w):
        return line(x, z, X, Z, w, fore, ANGLE)

    # Long outside facets, ending on the shoulders of the thumb gate.
    side = panel(
        [(34.10, 55), (39.7, 55), (39.7, 129), (34.10, 129)],
        [(38.30, 55), (39.7, 55), (39.7, 129), (38.30, 129)],
        4.53,
        fore,
        ANGLE,
    )
    a = minus(s, *pair(side))
    for row in [
        (2.15, 104.90, 32.98, 84.25, 2.45),
        (4.6, 108.80, 32.8, 90.0, 3.75),
        (7.25, 81.40, 15.21, 75.95, 1.96),
        (7.25, 86.55, 19.01, 78.45, 2.08),
        (8.10, 91.11, 26.86, 78.14, 2.25),
        (4.62, 78.6, 16.20, 66.67, 1.67),
        (16.2, 66.67, 24.65, 65.32, 1.67),
        (24.65, 65.32, 31.6, 69.1, 1.67),
        (31.60, 69.1, 31.60, 80.60, 1.67),
    ]:
        a = minus(a, *pair(slot(*row)))
    for z in (115.25, 118.93, 122.61):
        a = minus(a, slot(-10.8, z, 10.8, z, 1.95))
    for x in (30.7, 25.4):
        a = minus(a, slot(x, 106.2, x - 5.0, 110.75, 2.53), slot(x - 5.0, 110.75, x, 115.30, 2.53))
    return a


def lower(s):
    from shell import FACE

    def slot(x, z, X, Z, w):
        return line(x, z, X, Z, w, lambda z: FACE, 0)

    a = s
    for row in [
        (8.5, 7.06, 27.64, 21.4, 2.46),
        (8.5, 15.60, 27.64, 29.94, 2.46),
        (8.5, 24.14, 27.64, 38.48, 2.46),
        (4.31, 32.33, 21.3, 45.07, 2.15),
        (4.31, 38.29, 19.51, 49.69, 1.80),
        (4.23, 48.38, 10.15, 52.83, 1.98),
        (5.02, -0.21, 8.90, -0.21, 1.52),
        (8.90, -0.21, 31.92, 17.06, 1.52),
        (31.92, 17.06, 31.92, 40.9, 1.52),
    ]:
        a = minus(a, *pair(slot(*row)))
    return a
