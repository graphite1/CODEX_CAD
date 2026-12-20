"""Measure the actual exported STLs and compare each hole with its trial piece.
Sample 72 radial directions on three transverse planes. Axial samples verify the
floor or the through-hole independently of the model construction. All in mm.
"""

import csv
import sys
from math import atan, cos, sin
from pathlib import Path

import numpy as np
import trimesh

import hardware
import insert_model as g


def crossings(triangles, point, i=0):
    a, b, c = triangles.transpose((1, 0, 2))
    j, k = (i + 1) % 3, (i + 2) % 3

    def det(u, v):
        return u[:, j] * v[:, k] - v[:, j] * u[:, k]

    v, w, d = b - a, c - a, np.asarray(point) - a
    den = det(v, w)
    ok = np.abs(den) > 1.0e-11
    den[~ok] = 1.0
    r = det(d, w) / den
    t = det(v, d) / den
    ok &= (r >= -1.0e-8) & (t >= -1.0e-8) & (r + t <= 1.00000001)
    return np.unique(np.round((a[:, i] + r * v[:, i] + t * w[:, i])[ok], 6))


def profile(mesh, origin, axis, depth, through, pivot=False):
    angle = atan(g.shell.ANGLE)
    up = (0, cos(angle), sin(angle)) if pivot else (0, 0, 1)
    transform = np.array([np.cross(axis, up), up, axis]).T
    points = (mesh.vertices - origin) @ transform
    tri = points[mesh.faces]
    # Cull using the box enclosing each face, including the axis and roof.
    keep = (tri.max(axis=1) > [-3.4, -3.4, -0.1]).all(axis=1) & (
        tri.min(axis=1) < [3.4, 3.4, depth + 2.0]
    ).all(axis=1)
    tri = tri[keep]
    radial = []
    for theta in np.linspace(0, np.pi, 36, endpoint=False):
        a, b = cos(theta), sin(theta)
        probe = tri @ np.array([[a, -b, 0], [b, a, 0], [0, 0, 1]])
        for z in [0.47, depth / 2, depth - 0.31]:
            x = crossings(probe, (0, 0, z))
            radial.extend([-np.max(x[x < 0]), np.min(x[x > 0])])
    for x, y in [(0.03, -0.01), (-0.8, 0.9), (1.15, -0.14)]:
        zs = crossings(tri, (x, y, 0), i=2)
        if through:
            assert not np.any((zs > 0.001) & (zs < depth - 0.001)), zs
        else:
            zs = zs[zs > 0]
            assert abs(zs[0] - depth) < 0.003 and zs[1] - zs[0] > 0.998, (origin, zs)
    return np.array(radial)


def position(path, part):
    mesh = trimesh.load_mesh(path / (part + ".stl"))
    assert mesh.is_volume and mesh.body_count == 1 and mesh.is_watertight and mesh.unique_faces().all()
    if part.startswith("Frame"):
        mesh.apply_translation([-46.24, -19.22, -8])
    if part == "Cowl":
        mesh.apply_transform(
            trimesh.transformations.rotation_matrix(atan(g.shell.ANGLE) - np.pi / 2, [1, 0, 0])
        )
        mesh.apply_translation(np.array([-37.70, -40.72065, 59.55]) - mesh.bounds[0])
    return mesh


def report(root, groups, thin):
    rows = []
    fit = []
    for group in groups:
        samples = {letter: position(root / "Strips" / "STL", group + letter) for letter in ("A", "B")}
        for i, d in enumerate(g.PILOTS):
            plan = g.Plan(group, d)
            folder = root / group / plan.code / "STL"
            for key in ["Cowl", "Frame"] + (["Frame-13"] if thin else []):
                shape = position(folder, key)
                if key.startswith("Frame"):
                    # Independent of changes to the ends and front boss wall.
                    c = shape.triangles
                    w = crossings(c, (0, 5.3, 6.0), 0)
                    width = np.min(w[w > 0]) - np.max(w[w < 0])
                    assert abs(width - 81.5) < 0.005, width
                    for z in (12.0, 74.0, 93.7):
                        v = crossings(c, (34.67, 0, z), 1)
                        u = crossings(c, (31.23, 0, z), 1)
                        a, b = np.max(v[v < plan.phone]), np.min(u[u > plan.phone])
                        nominal = 13.90 if key == "Frame-13" else 14.90
                        assert abs(b - a - nominal) < 0.005 and abs((a + b) / 2 - plan.phone) < 0.005, (
                            key,
                            z,
                            a,
                            b,
                        )
                        fit.append([plan.code, key, z, a, b, round(b - a, 5), width])
                through = key == "Cowl"
                label = "B" if through else "A"
                depth = plan.ear - g.keeper.EAR if through else plan.depth
                test = profile(samples[label], [17 + 13 * i, 0, 5.75], [0, 1, 0], depth, through)
                for j in hardware.joints(plan):
                    if j.host != key.split("-")[0]:
                        continue
                    measure = profile(shape, j.center, j.vector, j.depth, through, through)
                    error = np.abs(test - measure).max()
                    minimum = measure.min() * 2
                    assert error < 0.012 and abs(d - minimum) < 0.012, (plan.code, j.name, minimum, error)
                    rows.append(
                        [
                            plan.code,
                            key,
                            j.name,
                            group + label,
                            d,
                            round(depth, 4),
                            len(measure),
                            round(minimum, 6),
                            round(error, 6),
                        ]
                    )
                print(plan.code, key, len(rows), flush=True)
    assert len(rows) == len(groups) * len(g.PILOTS) * (21 if thin else 11)
    tests = root / "Tests"
    tests.mkdir(exist_ok=True)
    for name, cols, data in [
        (
            "Apertures",
            "variant part seat coupon pilot_mm depth_mm radial_probes min_inscribed_diameter_mm max_coupon_delta_radius_mm",
            rows,
        ),
        ("Passage", "variant part z_mm front_y_mm back_y_mm gap_mm entrance_mm", fit),
    ]:
        with (tests / (name + ".csv")).open("w") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(cols.split())
            w.writerows(data)
    print(len(rows), "max radial delta", max(r[-1] for r in rows), flush=True)


if __name__ == "__main__":
    report(Path(sys.argv[1]), ["S", "L"], "--thin" in sys.argv)
