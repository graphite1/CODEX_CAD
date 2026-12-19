import csv
import sys
from pathlib import Path

import cadquery as cq

out = Path(sys.argv[1])
rows = []
for stem in ["Assembly-3", "Assembly-45", "Assembly-3-Open", "Test-Release"]:
    q = cq.importers.importStep(str(out / (stem + ".step"))).val()
    solids = q.Solids()
    assert q.isValid() and len(solids) == (8 if stem.startswith("Test") else 16)
    b = q.BoundingBox()
    row = [stem, len(solids)] + [
        round(v, 4) for v in [b.xlen, b.ylen, b.zlen, b.xmin, b.xmax, b.ymin, b.ymax, b.zmin, b.zmax]
    ]
    print(row, flush=True)
    rows.append(row)
with (out / "Envelope.csv").open("w") as f:
    w = csv.writer(f)
    w.writerow(
        ["shape", "count", "width", "depth", "height", "x_min", "x_max", "y_min", "y_max", "z_min", "z_max"]
    )
    w.writerows(rows)
