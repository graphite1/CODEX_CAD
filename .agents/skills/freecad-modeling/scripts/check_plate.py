"""Check the generated four-hole plate STL against report.json."""
import json
import math
from pathlib import Path
import sys

import trimesh

folder = Path(sys.argv[1])
spec = json.loads((folder / "report.json").read_text(encoding="utf-8"))
mesh = trimesh.load_mesh(folder / "plate.stl")
if not (mesh.is_volume and mesh.is_watertight and mesh.is_winding_consistent):
    raise SystemExit("Open mesh, invalid orientation or nonpositive volume")
if mesh.euler_number != -6 or mesh.body_count != 1:
    raise SystemExit("Expected one connected body with four through holes")
if any(abs(a-b) > 0.01 for a,b in zip(mesh.extents, spec["dimensions"])):
    raise SystemExit("Unexpected dimensions")
if not math.isclose(mesh.volume, spec["volume"], rel_tol=0.001):
    raise SystemExit("Volume error exceeds 0.1%")
print(f"PASS: {len(mesh.faces)} triangles, {mesh.volume:.3f} mm^3")
