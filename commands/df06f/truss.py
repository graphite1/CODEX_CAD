"""Upper truss. Two buttresses carry each side of the bridge from below.
Coordinates are mm. The arm tops out at Z=117.60, the first bridge is at 119.60.
"""

from duraforce_mk6r import P, S, join, minus, pair, roundedge, xy

LOW, HIGH = 119.60, 134.30


def triangle_xz(points, y0, y1, r=0.95):
    return roundedge(P(points, y0, y1), r, "|Y")


def shoulder():
    # Bridge the short direction from the uprights, flare outward above.
    path = [
        (23.5, -12.75),
        (40.75, -12.75),
        (46.24, -9.81),
        (46.24, 9.56),
        (43.3, 12.5),
        (20.0, 12.5),
        (20.0, 9.35),
        (27.0, 9.35),
        (29.0, 8.5),
        (41.55, 8.5),
        (42.09, 7.61),
        (42.09, -7.61),
        (41.55, -8.50),
        (29.0, -8.50),
        (27.0, -9.15),
        (23.5, -9.15),
    ]
    cap = xy(path, LOW, HIGH)
    edges = [e for e in cap.Edges() if e.Center().x > 38 and abs(e.Length() - (HIGH - LOW)) < 1e-5]
    cap = cap.Solids()[0].fillet(0.87, edges)
    cap = minus(cap, P([(10, 125), (21, 125), (30.8, HIGH), (30.8, 140), (10, 140)], -16, 14))
    # Front strut rises clear of the button and does not enter the moving jaw.
    front = P(
        [
            (29.0, 100.75),
            (37.70, 100.75),
            (40.28, 104.08),
            (40.28, 113.34),
            (46.24, 119.55),
            (46.24, 121.30),
            (29.0, 121.30),
        ],
        -12.75,
        -8.50,
    )
    back = P([(29.0, 97.9), (33.95, 97.9), (46.24, 117.80), (46.24, 121.30), (29.0, 121.30)], 8.5, 12.50)
    bevel1 = xy([(40.75, -12.75), (46.24, -9.81), (49, -9.81), (49, -15), (40.75, -15)], 112, 135)
    bevel2 = xy([(43.3, 12.5), (46.24, 9.56), (49, 9.56), (49, 15), (43.3, 15)], 112, 135)
    slot = triangle_xz([(33.05, 104.35), (33.05, 116.55), (37.98, 111.02)], 7.8, 13.6, 0.73)
    # The springing points are outboard of the two moving side leaves.
    arch = S([(-9.92, 118.10), (0.0, 128.70), (9.92, 118.10)], 40.0, 49.0)

    middle = roundedge(S([(6.85, 124.65), (6.85, 130.82), (3.57, 127.23)], 41.0, 49.0), 0.52, "|X")
    middle = middle.fuse(middle.mirror("XZ"))
    # Small ridge stiffens the existing rear rail, outside the 28 mm clip.
    ridge = S([(11.35, 67.40), (14.62, 74.35), (14.62, 116.90), (12.10, 121.55)], 28.15, 33.60)
    ridge = roundedge(ridge, 0.39, "|X")
    toes = [
        S([(-9.18, 99.80), (-8.50, 100.85), (-8.5, 102.2), (-9.23, 102.2)], 29, 37.70),
        S([(9.36, 96.7), (8.50, 98.1), (8.50, 100.45), (9.45, 100.45)], 29.0, 33.95),
        S([(9.38, 118.30), (8.5, 119.65), (8.5, 122.0), (9.45, 122.0)], 26.5, 29.1),
        S([(-9.18, 118.50), (-8.5, 119.65), (-8.5, 122.0), (-9.21, 122.0)], 26.5, 29.10),
    ]
    return minus(join(cap, back, front, ridge, *toes), slot, middle, arch, bevel1, bevel2)


def mount_ties(body):
    cap = join(body, *pair(shoulder()))
    port = triangle_xz([(30.2, 125.20), (39.60, 125.20), (34.90, 130.60)], -14, 14, 0.75)
    return minus(cap, *pair(port))
