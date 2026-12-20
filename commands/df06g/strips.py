"""Four labelled trial holes with matching print direction and pocket depth."""

import sys
from pathlib import Path

import cadquery as cq
import trimesh

from insert_model import PILOTS, B, Plan, check, keeper, minus, pocket
from stock import plates


def labels(tag, x, y, z):
    word = cq.Workplane("XY").text(tag, 3.57, 0.98, font="DejaVu Sans", kind="bold", combine=True).val()
    return word.translate((x, y, z - 0.52))


def coupon(plan, through, pilots=PILOTS, prefix=None):
    thickness = plan.ear - keeper.EAR if through else 5.75 + plan.extra
    depth = thickness + 0.30 if through else plan.depth
    h = 12.25
    g = B(0, 63, 0, thickness, 0, h)
    g = cq.Workplane(obj=g).edges("|Z").chamfer(0.8).val()
    name = (prefix or plan.group) + ("B" if through else "A")
    cuts = [labels(name, 5.1, thickness / 2, h)]
    for i, d in enumerate(pilots):
        x = 17 + 13 * i
        cuts.append(labels(f"{d:.1f}", x, thickness / 2, h))
        cuts.append(pocket(x, 0, 5.75, 1, d / 2, depth, 1.32 if through else 1.16))
    return check(minus(g, *cuts))


def make(root):
    root = Path(root)
    for d in ("STL", "STEP"):
        (root / d).mkdir(exist_ok=True, parents=True)
    layout = {}
    for tag in ("S", "L"):
        for through in (False, True):
            plan = Plan(tag)
            q = coupon(plan, through)
            code = tag + ("B" if through else "A")
            path = root / "STEP" / (code + ".step")
            q.exportStep(str(path))
            again = check(cq.importers.importStep(str(path)).val())
            assert abs(again.Volume() / q.Volume() - 1) < 0.0001
            stl = root / "STL" / (code + ".stl")
            q.exportStl(str(stl), 0.012, 0.10, relative=False)
            m = trimesh.load_mesh(stl)
            assert m.is_volume and m.body_count == 1 and m.unique_faces().all()
            assert abs(m.volume / q.Volume() - 1) < 0.001
            layout[code] = [(code, 0, 0)]
            print(code, round(q.Volume(), 2), flush=True)
    plates.build(root, layout, destination=root)


if __name__ == "__main__":
    from build import title

    folder = Path(sys.argv[1])
    make(folder)
    for file in folder.glob("*.3mf"):
        title(file)
