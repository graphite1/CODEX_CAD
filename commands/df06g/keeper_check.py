"""Rebuild all ten variants and compare them to the delivered curved STEP surfaces.

OCC volume quadrature can disagree on trimmed chamfers. Record that discrepancy,
but test the geometry itself at all vertices and face centroids in both directions
on independently tessellated closed surfaces, plus mass and centroids.
"""

import csv
import sys
from pathlib import Path

import numpy as np
import trimesh
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
from vtkmodules.vtkCommonCore import reference, vtkPoints
from vtkmodules.vtkCommonDataModel import (
    vtkCellArray,
    vtkPolyData,
    vtkStaticCellLocator,
)

import insert_model as g
from build import solid


def max_separation(original, target):
    points = vtkPoints()
    points.SetData(numpy_to_vtk(np.asarray(target.vertices), deep=True))
    poly = vtkPolyData()
    poly.SetPoints(points)
    cells = vtkCellArray()
    cells.SetData(3, numpy_to_vtkIdTypeArray(np.asarray(target.faces).ravel(), deep=True))
    poly.SetPolys(cells)
    tree = vtkStaticCellLocator()
    tree.SetDataSet(poly)
    tree.BuildLocator()
    found = [0.0, 0.0, 0.0]
    cell, part, d2 = reference(0), reference(0), reference(0.0)
    largest = 0.0
    for x in np.vstack([original.vertices, original.triangles_center]):
        tree.FindClosestPoint(x, found, cell, part, d2)
        assert int(cell) >= 0
        largest = max(largest, float(d2))
    return largest**0.5


def measure(solid):
    props = GProp_GProps()
    error = BRepGProp.VolumePropertiesGK_s(solid.wrapped, props, Eps=1.0e-8, IsUseSpan=True)
    assert error >= 0.0 and props.Mass() > 0.0
    positions, faces = solid.tessellate(0.0003, 0.035)
    mesh = trimesh.Trimesh([p.toTuple() for p in positions], faces, process=True)
    assert mesh.is_volume and mesh.is_watertight and mesh.body_count == 1
    return len(solid.Faces()), props.Mass(), mesh


def inspect(root):
    rows = []
    for group in ("S", "L"):
        for length in range(160, 165):
            tag = "Keeper" + ("-" + str(length) if length != 162 else "")
            write = g.pawl(g.Plan(group), length).clean()
            read = solid(root / group / "STEP", tag)
            n, a, ma = measure(write)
            m, b, mb = measure(read)
            dv = abs(b / a - 1.0)
            dm = abs(mb.volume / ma.volume - 1.0)
            db = np.abs(ma.bounds - mb.bounds).max()
            dc = np.linalg.norm(ma.center_mass - mb.center_mass)
            gap = max(max_separation(ma, mb), max_separation(mb, ma))
            values = [
                group,
                length,
                m,
                round(a, 7),
                round(b, 7),
                round(dv, 10),
                round(float(dm), 10),
                round(float(db), 8),
                round(float(dc), 8),
                round(gap, 9),
            ]
            print(*values, flush=True)
            assert n == m and gap < 0.005 and dm < 1.0e-5 and db < 0.001 and dc < 0.001, tag
            rows.append(values)
    with (root / "Tests" / "Keeper.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "group",
                "length_mm",
                "faces",
                "built_mm3",
                "step_mm3",
                "occ_quadrature_delta_fraction",
                "fine_mesh_fractional_volume_error",
                "max_bounds_error_mm",
                "mesh_centroid_distance_mm",
                "max_sampled_surface_distance_mm",
            ]
        )
        w.writerows(rows)


if __name__ == "__main__":
    inspect(Path(sys.argv[1]))
