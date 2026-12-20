import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

case = sys.argv[1]
phone, clip, bolt_x, radius = {
    "F": (0, 0, 26.4, 1.27),
    "S": (0.75, 1.3, 27.8, 2.1),
    "L": (2.75, 5.3, 27.8, 2.1),
}[case[0]]
if case[:3] in ("L44", "L45", "L46", "L47"):
    radius = int(case[1:3]) / 20.0
tip_y = (14.70 if "wide" in case else 13.60) + clip
s = Path(case + ".msh").read_text().splitlines()
i = s.index("$Nodes") + 2
nodes = {int(line.split()[0]): [float(x) for x in line.split()[1:]] for line in s[i : i + int(s[i - 1])]}
xyz = np.zeros((max(nodes) + 1, 3))
for k, v in nodes.items():
    xyz[k] = v
i = s.index("$Elements") + 2
tet = []
tri = []
for line in s[i : i + int(s[i - 1])]:
    cols = list(map(int, line.split()))
    if cols[1] == 11:
        tet.append(cols[-10:])
    if cols[1] == 9:
        tri.append(cols[-6:])
tri = np.array(tri)
tet = np.array(tet)[:, [0, 1, 2, 3, 4, 5, 6, 7, 9, 8]]
for j, (a, b) in enumerate([(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)], 4):
    error = np.linalg.norm((xyz[tet[:, a]] + xyz[tet[:, b]]) / 2 - xyz[tet[:, j]], axis=1).max()
    assert error < 1e-6, (j, error)
idx = np.unique(tet)
sym = idx[abs(xyz[idx, 0]) < 1e-5]
fixed = []
for x, z in [(34.5, 7), (bolt_x, 54.0), (21.45, 74), (20.6, 124.1)]:
    d = np.hypot(xyz[idx, 0] - x, xyz[idx, 2] - z)
    hole = idx[(np.abs(d - radius) < 0.01) & (xyz[idx, 1] < -9.0)]
    print(x, len(hole))
    assert len(hole) >= 12
    fixed.extend(hole)
co = xyz[tri[:, :3]]
area = np.linalg.norm(np.cross(co[:, 1] - co[:, 0], co[:, 2] - co[:, 0]), axis=1) * 0.5
x0, y0, z0 = co.mean(axis=1).T


def weights(y, criterion):
    inside = (abs(co[:, :, 0 if y > 40 else 1] - y) < 1e-5).all(axis=1) & criterion
    ww = defaultdict(float)
    total = area[inside].sum()
    print("face", y, "area", total, flush=True)
    assert total > 5
    for ids, a in zip(tri[inside, 3:], area[inside]):
        for k in ids:
            ww[int(k)] += a / (3 * total)
    return ww


W = {
    "Rail": weights(7.45 + phone, (z0 > 92) & (z0 <= 104)),
    "Tip": weights(tip_y, (z0 >= 54) & (z0 <= 56)),
    "Back": weights(12.5 + clip, (z0 > 53) & (z0 < 57) & (x0 < 12)),
}
W["End"] = weights(12.5 + phone, (z0 > 120) & (z0 < 124.6) & (x0 > 34) & (x0 < 42))
W["Side"] = weights(46.24, (z0 > 129.1) & (z0 < 131.55) & (y0 > -5) & (y0 < 5))
# Do not let fusing a patch change the applied total force.
odd = sys.argv[2] == "odd"
case += "-odd" if odd else "-even"
Path(case + ".weights").write_text(json.dumps(W))
groups = {"Fixed": fixed, "Symmetry": sym, "Readout": sorted({k for g in W.values() for k in g})}
with open(case + ".inp", "w") as f:

    def out(line):
        print(line, file=f)

    out("*NODE")
    for k in idx:
        out(f"{k},{xyz[k, 0]:.8f},{xyz[k, 1]:.8f},{xyz[k, 2]:.8f}")
    out("*ELEMENT, TYPE=C3D10, ELSET=Part")
    for k, row in enumerate(tet, 1):
        out(str(k) + "," + ",".join(map(str, row)))
    for g, arr in groups.items():
        out("*NSET, NSET=" + g)
        for ii in range(0, len(arr), 12):
            out(",".join(map(str, arr[ii : ii + 12])))
    out(
        "*MATERIAL,NAME=Polymer\n*ELASTIC\n1700.,0.38\n*SOLID SECTION,ELSET=Part,MATERIAL=Polymer\n*BOUNDARY\nFixed,1,3\nSymmetry,"
        + ("2,3" if odd else "1,1")
    )
    for force, loads in [(2, [("Rail", 0.5)]), (2, [("End", 0.5)]), (1, [("Side", 0.5)])] + (
        [] if odd else [(2, [("Tip", 0.5), ("Back", -0.5)])]
    ):
        out("*STEP\n*STATIC\n*CLOAD,OP=NEW")
        for g, val in loads:
            for k, w in W[g].items():
                out(f"{k},{force},{val * w:.12f}")
        if not odd:
            out("*EL PRINT,ELSET=Part\nS")
        out("*NODE PRINT,NSET=Fixed,TOTALS=ONLY\nRF\n*NODE PRINT,NSET=Readout\nU\n*END STEP")
