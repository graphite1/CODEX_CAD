"""Inspect the actual STL slots and press fits of the two jaw choices, in mm."""

import csv
import sys
from pathlib import Path

import numpy as np
import trimesh

from kc_s603 import LOWER, PAD, PASS, frame, ratio, wing
from kc_s603 import dummy as phone

p = Path(sys.argv[1])


def spans(mesh, point, axis):
    # Barycentric ray intersection on each triangle after projection along one axis.
    xyz = mesh.triangles
    axis = "XYZ".index(axis)
    uv = [i for i in range(3) if i != axis]
    a, b, c = np.transpose(xyz[:, :, uv], (1, 0, 2))
    det = lambda x, y: x[:, 0] * y[:, 1] - x[:, 1] * y[:, 0]
    v, w, t = b - a, c - a, np.array(point)[uv] - a
    f = det(v, w)
    good = abs(f) > 1e-11
    f[~good] = 1
    u = det(t, w) / f
    v1 = det(v, t) / f
    good &= (u >= -1e-8) & (v1 >= -1e-8) & (u + v1 <= 1.00000001)
    x = xyz[:, :, axis]
    hits = np.unique(np.round(((1 - u - v1) * x[:, 0] + u * x[:, 1] + v1 * x[:, 2])[good], 5))
    assert len(hits) % 2 == 0, (hits, point)
    return hits.reshape(-1, 2)


def width(q, point, axis, value):
    a = spans(q, point, axis)
    print(point, axis, a, flush=True)
    x = a[1][0] - a[0][1]
    assert abs(x - value) < 0.005
    return x


def read(k):
    return trimesh.load_mesh(p / "STL" / (k + ".stl"))


g = read("Fit-Key")
g.apply_translation([-44.8, -23, 0])
width(g, (0, 14.32, 1.3), "X", 80.50)
width(g, (0, -14.32, 1.3), "X", 76.50)
width(g, (53.61, 0, 1.3), "Y", 14.10)
for k in ("Frame", "Frame-13"):
    a = read(k)
    a.apply_translation(np.array([-46.24, -19.22, -8]) - a.bounds[0])
    width(a, (0, 5.3, 6.0), "X", LOWER)
    # Sample each flat where it bears, avoiding filleted edges. They are staggered.
    for z in [12.0, 74.0, 93.7]:
        fa = spans(a, (34.67, 0, z), "Y")
        ra = spans(a, (31.23, 0, z), "Y")
        front = max(v for u, v in fa if v < 0)
        rear = min(u for u, v in ra if u > 0)
        print(k, z, front, rear, flush=True)
        assert abs(rear - front - (13.90 if k.endswith("-13") else PASS)) < 0.005


def vol(a, b):
    return sum(abs(o.Volume()) for o in a.intersect(b).Solids())


rows = []
frame0 = frame(3.45)
for w, W in [(v, x) for v in ("Firm", "Soft") for x in (75.0, 76.0, 77.0)]:
    for t in (0.0, -0.55, 16.0):
        dummy = phone(W).translate((0, 0, t))
        arm = wing(w, t, W).translate((t * ratio, 0, 0))
        assert arm.isValid() and len(arm.Solids()) == 1
        gap = 2 * (PAD + 1.5 + t * ratio)
        displacement = max(0.0, (W - gap) / 2)
        excess = vol(arm, dummy)
        body = vol(frame0, dummy)
        over = vol(frame0, arm)
        print("arm", w, "dummy", W, "stroke", t, "overlap", excess, body, over, flush=True)
        rows.append(
            [
                w,
                W,
                14.0,
                t,
                round(gap, 4),
                round(displacement, 4),
                round(excess, 6),
                round(body, 6),
                round(over, 6),
            ]
        )
with (p / "Phone-fit.csv").open("w") as f:
    writer = csv.writer(f)
    writer.writerow(
        [
            "arm_set",
            "test_width",
            "test_thickness",
            "stroke",
            "free_jaw_gap",
            "one_pad_deflection",
            "pad_overlap_mm3",
            "frame_overlap_mm3",
            "arm_frame_overlap_mm3",
        ]
    )
    writer.writerows(rows)
assert all(max(r[-3:]) < 0.00001 for r in rows)
