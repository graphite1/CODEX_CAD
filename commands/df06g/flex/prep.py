"""Export the half-model in a separate analysis directory. Use the largest bore."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import insert_model as g
from build import solid


def write(root, group):
    f = root / "F" / "STEP"
    frame = f if group == "F" else root / group[0] / (group[0] + "42") / "STEP"
    if group[:3] in ("L44", "L45", "L46", "L47"):
        frame = root / "L" / group[:3] / "STEP"
    offset = 0 if group == "F" else g.Plan(group[0]).clip
    clip = solid(f, "Clip45" if "wide" in group else "Clip3").translate((0, offset, 0))
    body = g.join(solid(frame, "Frame"), clip)
    q = g.check(body.intersect(g.B(0, 55, -25, 35, -12, 150)).clean())
    print(group, q.Volume(), flush=True)
    q.exportStep(group + ".step")


if __name__ == "__main__":
    for tag in sys.argv[2:] or ["S", "L", "F", "Lwide", "Swide"]:
        write(Path(sys.argv[1]), tag)
