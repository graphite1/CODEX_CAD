"""FreeCAD bridge example. Dimensions in mm. Run in a new document only."""
import json
import math
import tempfile
from pathlib import Path

import MeshPart

length, width, thickness = 80.0, 50.0, 6.0
edge, diameter = 10.0, 6.6  # centre to edge, through diameter
if not (thickness > 0 and 0 < diameter < 2 * edge < min(length, width) - diameter):
    raise ValueError("Holes must be separate and entirely inside the plate")

root = Path(__file__).resolve().parents[1] / "output"
root.mkdir(exist_ok=True)
folder = Path(tempfile.mkdtemp(prefix="plate-", dir=str(root)))
doc = App.newDocument("MountingPlate")
base = doc.addObject("Part::Box", "Stock")
base.Length, base.Width, base.Height = length, width, thickness
base.addProperty("App::PropertyLength", "Inset", "Drilling")
base.addProperty("App::PropertyLength", "Bore", "Drilling")
base.Inset, base.Bore = edge, diameter
result = base
holes = []
for x in ("Stock.Inset", "Stock.Length - Stock.Inset"):
    for y in ("Stock.Inset", "Stock.Width - Stock.Inset"):
        tool = doc.addObject("Part::Cylinder", "Drill")
        tool.setExpression("Radius", "Stock.Bore / 2")
        tool.setExpression("Height", "Stock.Height + 2 mm")
        tool.setExpression("Placement.Base.x", x)
        tool.setExpression("Placement.Base.y", y)
        tool.setExpression("Placement.Base.z", "-1 mm")
        cut = doc.addObject("Part::Cut", "Cut")
        cut.Base, cut.Tool = result, tool
        result.Visibility = tool.Visibility = False
        holes.append(tool)
        result = cut


def check(shape, size):
    if shape.isNull() or not shape.isValid() or len(shape.Solids) != 1:
        raise ValueError("Expected one valid solid")
    bb = shape.BoundBox
    for actual, target in zip((bb.XLength, bb.YLength, bb.ZLength), (size, width, thickness)):
        if abs(actual - target) > 1e-5:
            raise ValueError("Unexpected bounding box")
    expected = thickness * (size * width - math.pi * diameter**2)
    if not math.isclose(shape.Volume, expected, rel_tol=1e-7):
        raise ValueError("Unexpected volume")
    for x in (edge, size - edge):
        for y in (edge, width - edge):
            for r, inside in ((diameter / 2 - 0.01, False), (diameter / 2 + 0.01, True)):
                if shape.isInside(App.Vector(x + r, y, thickness / 2), 1e-7, False) != inside:
                    raise ValueError("Unexpected hole position or radius")


for size in (length, length + 10, length):
    base.Length = size
    doc.recompute()
    check(result.Shape, size)

result.Label = "Mounting plate"
result.Visibility = True
Gui.activeDocument().activeView().viewAxonometric()
Gui.activeDocument().activeView().fitAll()
doc.saveAs(str(folder / "plate.FCStd"))
step = str(folder / "plate.step")
result.Shape.exportStep(step)
check(Part.read(step), length)
mesh = MeshPart.meshFromShape(Shape=result.Shape, LinearDeflection=0.02,
                              AngularDeflection=0.15, Relative=False)
mesh.write(str(folder / "plate.stl"))
(folder / "report.json").write_text(json.dumps(dict(
    units="mm", dimensions=[length, width, thickness], inset=edge, diameter=diameter,
    volume=result.Shape.Volume, facets=mesh.CountFacets, document=doc.Name,
    feature=result.Name, step_roundtrip=True, tested_lengths=[length, length+10, length]
), indent=2), encoding="utf-8")
