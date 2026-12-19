"""FreeCAD 26.3. Edit the envelope below and run again. All dimensions in mm."""
from pathlib import Path
import json
import tempfile
import math
import FreeCAD as App
import FreeCADGui as Gui
import Part
import MeshPart

# Provisional maximum bounding box, including buttons and camera. Measure first.
phone_w, phone_d, phone_h = 77.0, 16.5, 163.0
clear_x, clear_y = 1.5, 1.25  # each side
wall, floor = 2.8, 5.5
W, D = phone_w + 2*clear_x, phone_d + 2*clear_y
H = phone_h - 35.0
A, B = W/2 + wall, D/2 + wall
seat = B + 6.5
pilot_d = 4.1  # check against insert manufacturer's specified bore
assert W >= 72 and D >= 16 and H >= 121
V = App.Vector
here = Path(__file__).resolve().parent
root = here.parent / "output" if here.name == "commands" else Path.home() / "DuraForce-output"
root.mkdir(exist_ok=True)
out = Path(tempfile.mkdtemp(prefix="DF-", dir=str(root)))
doc = App.newDocument("DuraForce")
report = {"FreeCAD": App.Version()[:3], "inner_mm": [W, D, H-floor], "parts": {}}


def box(x, y, z, w, d, h):
    return Part.makeBox(w, d, h, V(x, y, z))


def rounded(w, d, bottom, top, radius):
    b = box(-w/2, -d/2, bottom, w, d, top-bottom)
    return b.makeFillet(radius, [e for e in b.Edges if e.BoundBox.ZLength > top-bottom-0.01])


def prism_yz(points, x, width):
    p = [V(x,y,z) for y,z in points]
    return Part.Face(Part.makePolygon(p + [p[0]])).extrude(V(width,0,0))


def cylinder(x,y,z,r,h):
    return Part.makeCylinder(r,h,V(x,y,z),V(0,1,0))


def slot(x,y,z,span,rad,depth):
    return box(x-span/2,y,z-rad,span,depth,2*rad).fuse(
        [cylinder(x+sign*span/2,y,z,rad,depth) for sign in (-1,1)]).removeSplitter()


def check(s):
    if s.isNull() or not s.isValid() or len(s.Solids)!=1 or s.Volume <= 0:
        raise ValueError("Not a valid single solid")


def add(name, s, color, visible=True):
    o = doc.addObject("Part::Feature", name)
    o.Shape = s
    o.ViewObject.ShapeColor = color
    o.ViewObject.DisplayMode = "Flat Lines"
    o.Visibility = visible
    return o


def export(name,s,print_on_side=False):
    check(s)
    step = str(out/(name+".step"))
    s.exportStep(step)
    t = Part.read(step)
    check(t)
    if not math.isclose(s.Volume,t.Volume,rel_tol=1e-6):
        raise ValueError(name+" STEP mismatch")
    p = s.copy()
    if print_on_side:
        p.rotate(V(),V(0,1,0),90)
    b = p.BoundBox
    p.translate(V(-b.XMin,-b.YMin,-b.ZMin))
    m = MeshPart.meshFromShape(Shape=p, LinearDeflection=0.025, AngularDeflection=0.10, Relative=False)
    bbm = m.BoundBox
    m.translate(-bbm.XMin,-bbm.YMin,-bbm.ZMin)
    m.write(str(out/(name+".stl")))
    bb=s.BoundBox
    report["parts"][name] = dict(volume_mm3=s.Volume, step_ok=True,
        size_mm=[bb.XLength,bb.YLength,bb.ZLength], facets=m.CountFacets)


# Front is -Y. The back side faces the tool pouch.
outer = rounded(2*A,2*B,0,H,5.3)
# Curved heel. A second profile sets the front silhouette.
heel=box(-A,-B-2,0,2*A,2*B+4,H+3)
heel=heel.makeFillet(8,[e for e in heel.Edges if e.BoundBox.ZMax<0.01 and e.BoundBox.YLength>1])
outer=outer.common(heel).removeSplitter()
outer=outer.makeFillet(1.5,[e for e in outer.Edges if e.BoundBox.ZMax<0.01 and e.BoundBox.XLength>40])
inner = rounded(W,D,floor,H+10,2.5)
case = outer.cut(inner)
# Lower the mouth towards the front and leave a radiused thumb opening.
front = H-18
slope = prism_yz([(-B-3,front),(-D/2,front),(D/2,H),(B+3,H),
                  (B+3,H+12),(-B-3,H+12)],-A-2,2*A+4)
case = case.cut(slope)
def q(x,z):
    return V(x,-B-2,front+z)
k=6/math.sqrt(2)
rim = [Part.Arc(q(-27,0),q(-27+k,-6+k),q(-21,-6)).toShape(),
       Part.Arc(q(-21,-6),q(0,-27),q(21,-6)).toShape(),
       Part.Arc(q(21,-6),q(27-k,-6+k),q(27,0)).toShape(),
       Part.makeLine(q(27,0),q(27,10)), Part.makeLine(q(27,10),q(-27,10)),
       Part.makeLine(q(-27,10),q(-27,0))]
case = case.cut(Part.Face(Part.Wire(rim)).extrude(V(0,wall+4,0))).removeSplitter()
# Tapered perimeter rails rise out of the face. Chamfered edges catch light.
def cheek(points,y,depth,rounding,bevel):
    pts=[V(x,y,z) for x,z in points]
    obj=Part.Face(Part.makePolygon(pts+[pts[0]])).extrude(V(0,depth,0))
    obj=obj.makeFillet(rounding,[e for e in obj.Edges if e.BoundBox.YLength>depth-0.01])
    return obj.makeChamfer(bevel,[e for e in obj.Edges if abs(e.CenterOfMass.y-y)<0.01])
side=cheek([(A-5.6,front-4),(A-5.6,17),(A-16,6),(A-27,6),
            (A-14,23),(A-14,68),(A-22,79),(A-13,89)],-B-1.8,2.15,3.0,1.45)
case=case.fuse([side,side.mirror(V(),V(1,0,0))]).removeSplitter()
# Three broad thumb facets on the centre panel.
for j in range(3):
    width=11+3*j
    z=14+j*9
    pts=[V(-width,-B-1,z+4),V(0,-B-1,z),V(width,-B-1,z+4),
         V(width,-B-1,z+8),V(0,-B-1,z+4),V(-width,-B-1,z+8)]
    groove=Part.Face(Part.makePolygon(pts+[pts[0]])).extrude(V(0,1.9,0))
    groove=groove.makeFillet(1,[e for e in groove.Edges if e.BoundBox.YLength>1])
    case=case.cut(groove)
# Bottom finger port and drainage.
for x, w, d in [(0,31,11),(-29,10,6),(29,10,6)]:
    hole=rounded(w,d,-1,floor+2,d/2-0.1)
    hole.translate(V(x,0,0))
    case=case.cut(hole)
# Two outside rails, chamfered feet and four blind insert pockets.
for x in (-11.5,11.5):
    rail=prism_yz([(B-0.5,43),(seat,50),(seat,101),(B-0.5,101)],x-6.5,13)
    case=case.fuse(rail)
    for z in (60,88):
        case=case.cut(cylinder(x,seat-5.9,z,pilot_d/2,7))
case=case.removeSplitter()
check(case)
body = add("Holster",case,(0.15,0.23,0.29))
export("Holster",case)
gauge = rounded(2*A,2*B,0,10,5.3).cut(rounded(W,D,-1,11,2.5))
add("FitRing",gauge,(0.37,0.65,0.69),False)
export("FitRing",gauge)
# Clearance against a square-cornered prism swept along the insertion path.
sweep = box(-phone_w/2,-phone_d/2,floor+0.001,phone_w,phone_d,2*phone_h)
assert case.common(sweep).Volume < 1e-5
report["ideal_insertion_interference_mm3"] = case.common(sweep).Volume
# Replaceable U-springs. Constant cross-section along X for side printing.
def spring(gap,throat):
    a=5.5
    b=a+gap
    r=gap/2
    c=a+r
    t=3.4
    u=a+throat
    def p(y,z):
        return V(-20,seat+y,z)
    edges=[]
    def line(y,z):
        nonlocal last
        q=p(y,z)
        edges.append(Part.makeLine(last,q))
        last=q
    def arc(y,z,ey,ez):
        nonlocal last
        q=p(ey,ez)
        edges.append(Part.Arc(last,p(y,z),q).toShape())
        last=q
    last=p(0,44)
    line(a,44)
    line(a,110)
    arc(c,110+r,b,110)
    line(b,79)
    line(u,51)
    line(u,47)
    line(u+3.6,37)
    arc(u+3.6+t/2,37-t/2,u+3.6+t,37)
    line(u+t,47)
    line(u+t,51)
    line(b+t,79)
    line(b+t,110)
    arc(c,110+r+t,c-r-t,110)
    line(0,110)
    line(0,44)
    part=Part.Face(Part.Wire(edges)).extrude(V(40,0,0))
    foot=[e for e in part.Edges if abs(e.CenterOfMass.z-44)<0.01 and abs(abs(e.CenterOfMass.x)-20)<0.01]
    part=part.makeFillet(4,foot)
    # A rounded taper narrows the spring tip.
    outline=[(-20,125),(20,125),(20,59),(13,34),(-13,34),(-20,59)]
    pts=[V(x,seat-2,z) for x,z in outline]
    trim=Part.Face(Part.makePolygon(pts+[pts[0]])).extrude(V(0,24,0))
    trim=trim.makeFillet(10,[e for e in trim.Edges if e.BoundBox.YLength>23 and abs(e.CenterOfMass.z-59)<0.01])
    part=part.common(trim).removeSplitter()
    # Driver and screw clearance.
    for x in (-11.5,11.5):
        for z in (60,88):
            part=part.cut(cylinder(x,seat-1,z,1.75,a+2))
            part=part.cut(Part.makeCone(1.75,3.35,1.6,V(x,seat+3.7,z),V(0,1,0)))
            part=part.cut(cylinder(x,seat+5.3,z,3.35,1))
            part=part.cut(cylinder(x,seat+a+1,z,4,14))
    return part.removeSplitter()


for name,g,t in [("Clip3",3.6,2.0),("Clip45",5.6,3.5)]:
    s=spring(g,t)
    check(s)
    assert abs(s.common(case).Volume)<1e-5
    add(name,s,(0.98,0.40,0.09),name=="Clip3")
    export(name,s,True)
    report["parts"][name].update(gap=g,throat=t)
doc.recompute()
Gui.activeDocument().activeView().viewAxonometric()
Gui.activeDocument().activeView().fitAll()
doc.saveAs(str(out/"DuraForce.FCStd"))
(out/"checks.json").write_text(json.dumps(report,indent=2))
