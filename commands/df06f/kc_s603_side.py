"""Swept side leaf. Z is height from the phone camera end."""

from duraforce_mk6r import P, S, bend, join, roundedge, xy

CONTACT_LOW, CONTACT_HIGH = 111.0, 115.0
PAD = 35.16
ROOTS = {"Firm": 85.0, "Soft": 78.0}
FACE = 41.30
SIDE = {"Firm": 47.42, "Soft": 46.0}


def beam_vertices(loaded=0.0, kind="Firm"):
    z0 = ROOTS[kind]
    p = [
        (42.8, z0),
        (SIDE[kind], z0),
        (45.48 if kind == "Firm" else 45.1, 105.6),
        (40.88, 111.45),
        (40.88, 114.45),
        (41.6, 117.6),
        (39.1, 117.6),
        (36.66, 115),
        (36.66, 111),
        (41.48, 105.0),
    ]
    if not loaded:
        return [(x - 1.5, z) for x, z in p]

    def edge(a, b):
        n = max(1, round(abs(b[1] - a[1]) / 0.94))
        for j in range(n):
            x, z = (u + (v - u) * j / n for u, v in zip(a, b))
            yield x - 1.5 + loaded * bend((z - z0) / (111 - z0)), z

    return [o for a, b in zip(p, p[1:] + p[:1]) for o in edge(a, b)]


def flex(loaded=0.0, kind="Firm"):
    root = ROOTS[kind]
    # Extend the contact down into a full cheek. An open, radiused slot
    # separates the pressure leaf from the rear corner of the shield.
    arm = [(x + 1.50, z) for x, z in beam_vertices(loaded, kind)]
    tip = P([(42.8, 37.0), (SIDE[kind], 37.0)] + arm[1:] + arm[:1], -28.0, 12.30)
    tip = roundedge(tip, 0.78, "|Y and >Z")
    start = -9.60 if kind == "Firm" else -13.90
    limit = S(
        [
            (-28.0, 38.3),
            (-13, 42.5),
            (-1.35, 42.5),
            (12.3, 57.3),
            (12.3, 88.8),
            (8.7, 93.1),
            (start - 2.0, root - 6.60),
            (start - 2.0, root + 1.45),
            (1.50, 94.6),
            (7.15, 106.8),
            (7.15, 119.0),
            (2.10, 119),
            (-9.8, 104.12),
            (-13.32, 101.10),
            (-17.0, 100),
            (-28, 100),
        ],
        31.0,
        51.0,
    )
    edges = [
        e
        for e in limit.Edges()
        if e.Length() > 19.9
        and abs(e.Center().x - 41) < 0.01
        and abs(e.Center().y - start + 2.0) < 0.01
        and e.Center().z < 90
    ]
    limit = limit.Solids()[0].fillet(2.6, edges)
    rear = xy([(42.8, 7.78), (39.18, 11.74), (39.18, 12.30), (44.00, 12.30), (44.0, 7.78)], 52, 99)
    rear = rear.intersect(P([(38.5, 60.7), (44.0, 55.2), (44.0, 88.8), (38.5, 83.3)], 7, 13)).clean()
    return join(tip.intersect(limit).clean(), rear)
