"""Upright bridge frame with detachable edge-printed pouch clip, millimetres.
The two clip openings share the saddle and fastener locations. Positive Y is back.
"""

from duraforce_mk6r import P, S, cutslot, cyl, join, minus, pair

X, Z = 8.3, 120.60
SEAT = 17.80
FACE = 13.30
LOW, HIGH = 116.80, 125.0
THROAT = 2.10


def bolts(r, y0, y1):
    return pair(cyl(X, Z, r, y0, y1))


def saddle(frame):
    from duraforce_mk6r import pilot

    # Short ramp at the bottom and register along the upper edge.
    # All screw tips remain buried behind a supplementary inward land.
    foot = S(
        [
            (8.55, 115.0),
            (9.35, 114.20),
            (12.50, 114.20),
            (FACE, 115.00),
            (FACE, 123.70),
            (14.62, 125.02),
            (14.62, 126.36),
            (9.81, 126.36),
            (8.55, 125.1),
        ],
        -14.40,
        14.40,
    )
    return minus(join(frame, foot), *pair(pilot(X, Z, 7.55, 14.0)))


def clip(gap):
    yi = 12.5 + gap
    tip = 12.5 + (1.10 if gap < 4 else 2.20)
    # The flat underside bears on the seam. Matching angled shoulder traps the shoe.
    spring = S(
        [
            (FACE, 123.32),
            (14.98, 125.0),
            (yi + 1.90, 125.0),
            (yi + 3.45, 123.45),
            (yi + 3.45, 57),
            (yi + 4.30, 47),
            (yi + 1.5, 47),
            (tip, 54),
            (tip, 56),
            (yi, 60),
            (yi, LOW),
            (FACE, LOW),
        ],
        -14,
        14,
    )
    es = [e for e in spring.Edges() if abs(e.Center().y - yi) < 0.01 and abs(e.Center().z - LOW) < 0.01]
    spring = spring.Solids()[0].fillet(THROAT, es)
    for h in [50.5, 53.5, 56.5]:
        spring = minus(spring, cutslot(-7, h, 7, h, 0.72, yi + 3.45 + (57 - h) * 0.085 - 0.48, yi + 5))

    def hole(x, r, lo):
        # Print from +X. A short pitched roof closes the bores above a round fastener.
        t = 0.707106781 * r
        return join(cyl(x, Z, r, lo, 23), P([(x - t, Z - t), (x - t, Z + t), (x - 2 * t, Z)], lo, 23))

    return minus(spring, *[hole(x, r, lo) for x in (X, -X) for r, lo in [(1.73, 12.35), (3.16, SEAT)]])


def under_guide():
    # Slopes just outside the pinion sweep carry the front ledge.
    return [
        S([(-17, 90.25), (-12.63, 90.25), (-12.63, 85.79)], a, b) for a, b in [(8.10, 10.15), (32.75, 37.55)]
    ]
