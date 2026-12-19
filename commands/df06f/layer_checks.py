"""Independent Z-slice screen of actual printer-oriented meshes.
Isolated island = positive-area disconnected polygon with no touch on the prior section.
Flagged overhang = footprint outside the prior polygon dilated 0.207 mm (about 1/2 bead).
Both-sided bridges are included. This is a geometry test, not a prediction of strand sag.
"""

import csv
import sys
from pathlib import Path

import numpy as np
import shapely as shp
import trimesh as tm

from slice_checks import profile


def sections(mesh, step, first=0.20):
    t = mesh.triangles
    lo, hi = t[:, :, 2].min(1), t[:, :, 2].max(1)
    for z in np.r_[first * 0.5, np.arange(first + step * 0.5, hi.max(), step)] + 0.0000017:
        a = t[(lo < z) & (hi > z)]
        if not len(a):
            continue
        b = np.roll(a, -1, axis=1)
        edge = (a[:, :, 2] < z) != (b[:, :, 2] < z)
        u, v = a[edge], b[edge]
        cut = u[:, :2] + (v[:, :2] - u[:, :2]) * ((z - u[:, 2]) / (v[:, 2] - u[:, 2]))[:, None]
        segments = cut.round(6).reshape(-1, 2, 2)
        segments = segments[np.any(segments[:, 0] != segments[:, 1], axis=1)]
        q = shp.build_area(shp.multilinestrings(segments))
        if not q.is_valid:
            q = shp.make_valid(q)
        yield z, q


def inspect(file, threshold=0.207):
    mesh = tm.load_mesh(file)
    assert mesh.is_volume and mesh.is_watertight and mesh.body_count == 1
    step = 0.12 if profile(file.stem) == "03-Drive" else 0.15
    prev = None
    islands = 0
    area = 0.0
    warnings = []
    for n, (z, q) in enumerate(sections(mesh, step), 1):
        assert q.area > 0, (file, z)
        area += q.area * (0.20 if n == 1 else step)
        if prev is None:
            bed = q.area
        else:
            for part in shp.get_parts(q):
                if part.area > 0.002 and shp.disjoint(part, prev):
                    print("Unattached", file.stem, z, part.centroid, part.area, flush=True)
                    islands += 1
            extra = q.difference(prev.buffer(threshold, quad_segs=4))
            for part in shp.get_parts(extra):
                if part.area > 0.003:
                    a, b, c, d = part.bounds
                    warnings.append([file.stem, n, *np.round([z, part.area, a, b, c, d, c - a, d - b], 5)])
        prev = q
    error = 100.0 * (area / mesh.volume - 1)
    assert abs(error) < 2.0, (file, error)
    return [
        file.stem,
        step,
        n,
        round(bed, 4),
        islands,
        len(warnings),
        round(sum(x[3] for x in warnings), 5),
        round(error, 4),
    ], warnings


def audit(root):
    table = []
    alerts = []
    for folder in ("STL", "TestPhone", "Checks/STL"):
        for file in sorted((root / folder).glob("*.stl")):
            if folder == "Checks/STL" and file.stem in ("Yoke", "Follower"):
                continue
            row, log = inspect(file)
            print(*row, flush=True)
            table.append(row)
            alerts.extend(log)
    for file, cols, rows in [
        (
            "LayerAudit",
            "part layer_mm slices first_section_mm2 islands overhang_regions overhang_sum_mm2 volume_error_percent",
            table,
        ),
        ("LocalSpans", "part layer sample_z_mm area_mm2 x_min y_min x_max y_max bbox_w_mm bbox_h_mm", alerts),
    ]:
        with (root / (file + ".csv")).open("w") as f:
            w = csv.writer(f)
            w.writerow(cols.split())
            w.writerows(rows)
    assert len(table) >= 36 and not any(r[4] for r in table)


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
