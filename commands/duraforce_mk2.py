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
wall, floor = 2.4, 4.6
W, D = phone_w + 2*clear_x, phone_d + 2*clear_y
H = 128.0
A, B = W/2 + wall, D/2 + wall
seat = B + 1.6
pilot_d = 4.1  # check against insert manufacturer's specified bore
assert 78 <= W <= 87 and 18 <= D <= 23 and phone_h >= 150
V = App.Vector
here = Path(globals().get("__file__",str(Path.home()/"DF2.FCMacro"))).resolve().parent
root = here.parent / "output" if here.name == "commands" else Path.home() / "DuraForce-output"
root.mkdir(exist_ok=True)
out = Path(tempfile.mkdtemp(prefix="MK2-", dir=str(root)))
doc = App.newDocument("DF_Mk2")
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
    m = MeshPart.meshFromShape(Shape=p, LinearDeflection=0.025, AngularDeflection=0.11, Relative=False)
    bbm = m.BoundBox
    m.translate(-bbm.XMin,-bbm.YMin,-bbm.ZMin)
    m.write(str(out/(name+".stl")))
    bb=s.BoundBox
    report["parts"][name] = dict(volume_mm3=s.Volume, step_ok=True,
        size_mm=[bb.XLength,bb.YLength,bb.ZLength], facets=m.CountFacets)


# -Y is the sculpted front. Mount screws are installed through the windows.
ink=(0.20,0.24,0.27)
def pair(shape):
    return [shape,shape.mirror(V(),V(1,0,0))]

def panel(points,y,dy,r=0,bevel=0):
    pts=[V(x,y,z) for x,z in points]
    o=Part.Face(Part.makePolygon(pts+[pts[0]])).extrude(V(0,dy,0))
    if r:
        o=o.makeFillet(r,[e for e in o.Edges if e.BoundBox.YLength>dy-0.01])
    if bevel:
        o=o.makeChamfer(bevel,[e for e in o.Edges if abs(e.CenterOfMass.y-y)<0.01])
    return o


outer=rounded(2*A,2*B,0,H,5.0)
heel=box(-A,-B-2,0,2*A,2*B+4,H+3)
heel=heel.makeFillet(6.5,[e for e in heel.Edges if e.BoundBox.ZMax<0.01 and e.BoundBox.YLength>1])
outer=outer.common(heel).removeSplitter()
outer=outer.makeFillet(1.3,[e for e in outer.Edges if e.BoundBox.ZMax<0.01 and e.BoundBox.XLength>40])
case=outer.cut(rounded(W,D,floor,H+8,2.6))
# Low front with tangent transitions at the rim.
front=104
slope=prism_yz([(-B-4,front),(-D/2,front),(D/2,H),(B+2,H),(B+2,H+9),(-B-4,H+9)],-A-2,2*A+4)
case=case.cut(slope)
def q(x,z): return V(x,-B-2,z)
k=8/math.sqrt(2)
rim=[Part.Arc(q(-33,104),q(-33+k,96+k),q(-25,96)).toShape(),
     Part.Arc(q(-25,96),q(0,71),q(25,96)).toShape(),
     Part.Arc(q(25,96),q(33-k,96+k),q(33,104)).toShape(),
     Part.makeLine(q(33,104),q(33,116)),Part.makeLine(q(33,116),q(-33,116)),
     Part.makeLine(q(-33,116),q(-33,104))]
case=case.cut(Part.Face(Part.Wire(rim)).extrude(V(0,wall+4,0))).removeSplitter()

# Pair of swept openings and a faceted frame, rising towards the shoulders.
window=panel([(5,37),(5,61),(16,69),(29,83),(29,64),(17,46)],-B-4,7.5,3.1)
case=case.cut(pair(window))
rail=panel([(A-5.6,101),(A-5.6,24),(A-20,5),(A-34,5),
            (A-12,33),(A-12,88)],-B-1.65,2.05,2.7,1.36)
case=case.fuse(pair(rail)).removeSplitter()
# Lower gills with diagonal roofs, mirroring the two shoulder arcs.
for z in (12,23):
    port=panel([(4,z-3),(4,z+3.4),(20,z+18),(20,z+11.6)],-B-2,6,1.8)
    case=case.cut(pair(port))
# Two debossed parallel marks on the central spine.
for x in (-2.0,2.0):
    mark=slot(0,-B-1,0,11,1.08,1.65)
    mark.rotate(V(),V(0,1,0),77)
    mark.translate(V(x,0,54))
    case=case.cut(mark)
# Shallow diagonal side ribs flare outward toward the mouth.
for z in (64,72,80,88):
    knurl=prism_yz([(-6,z-4),(6,z+3),(6,z+6),(-6,z-1)],A-0.62,2)
    case=case.cut(pair(knurl))
# Inside seats for two compressible adhesive strips (not printed).
for sign in (-1,1):
    recess=box(W/2-1,-4.6,19,1.25,9.2,30)
    case=case.cut(recess if sign==1 else recess.mirror(V(),V(1,0,0)))
# Finger port + two drain slots and two shallow internal gutters.
for x,w,d in [(0,34,13),(-29,15,9),(29,15,9)]:
    tool=rounded(w,d,-1,floor+2,d/2-0.2)
    tool.translate(V(x,0,0))
    case=case.cut(tool)
for sign in (-1,1):
    case=case.cut(box(-34,sign*3-1.25,floor-1,68,2.5,2))
# Rear plate: 4 mm total. Countersink for M3 90 deg flat head, 6 mm OD.
for x in (-11.5,11.5):
    for z in (60,88):
        boss=prism_yz([(B-0.35,z-9),(seat,z-7),(seat,z+7),(B-0.35,z+9)],x-6,12)
        case=case.fuse(boss)
        case=case.cut(cylinder(x,D/2-1,z,1.75,6))
        case=case.cut(cylinder(x,D/2-1,z,3.4,1.17))
        case=case.cut(Part.makeCone(3.4,1.75,1.65,V(x,D/2+0.17,z),V(0,1,0)))

# Pouch stabilizers follow a concave 170 mm radius. A 10 mm strap can be
# passed horizontally through each foot for a second attachment point.
arc=Part.makeCylinder(170,68,V(0,seat+6.6+170,0))
pad=prism_yz([(B-0.4,8),(B+13,22),(B+13,40),(B-0.4,51)],23,12)
pad=pad.cut(arc)
# Ease the four outer pad edges where the pouch fabric rests.
pad=pad.makeFillet(1.65,[e for e in pad.Edges if e.CenterOfMass.y>seat+6.5])
tunnel=prism_yz([(B+2.0,24),(B+6.2,24),(B+6.2,35),(B+4.1,37.1),(B+2,35)],22,14)
pad=pad.cut(tunnel)
case=case.fuse(pair(pad))
# Slanted back vents, away from contact pads.
vent=panel([(22,54),(33,66),(33,102),(22,91)],B-3.2,5,3.4)
case=case.cut(pair(vent))
# Upper rear lashing slots for optional cord. Never use as PPE.
case=case.cut(pair(slot(29,B-3.2,116,7,2.35,5)))
case=case.removeSplitter()
check(case)
add('Shell',case,ink)
export('Shell',case)
gauge=rounded(2*A,2*B,0,9,5).cut(rounded(W,D,-1,11,2.6))
add('FitRing',gauge,ink,False)
export('FitRing',gauge)

# Unperforated flex arm. A wider crown above the narrow pouch gap,
# a positive return shoulder and a flared release lip. Side print.
def spring(gap,throat):
    a=6.6
    t=3.2
    b=a+gap
    u=a+throat
    r=3.6
    c=a+r
    def p(y,z): return V(-18,seat+y,z)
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
    last=p(0,45)
    line(a,45)
    line(a,110)
    arc(c,110+r,c+r,110)
    line(b,90)
    line(b,57)
    line(u+0.55,56.4)
    arc(u,55.6,u+0.08,54.9)
    line(b+3.6,39)
    arc(b+3.6+t/2,39-t/2,b+3.6+t,39)
    line(b+t,55)
    line(b+t,90)
    line(c+r+t,110)
    arc(c,110+r+t,c-r-t,110)
    line(0,110)
    line(0,45)
    o=Part.Face(Part.Wire(edges)).extrude(V(36,0,0))
    for x in (-11.5,11.5):
        for z in (60,88):
            o=o.cut(cylinder(x,seat-1,z,pilot_d/2,6.6))
    # The arch over the tongue is full width. Lighten between insert columns.
    o=o.cut(panel([(-5.8,52),(-5.8,86),(0,92),(5.8,86),(5.8,52),(0,46)],
                  seat-1,a+2,2.5))
    # Truncated corner, 1:1 slope to keep the initial layers supported.
    taper=panel([(-18,125),(18,125),(18,45),(7,34),(-7,34),(-18,45)],seat-1,24,1.6)
    o=o.common(taper).removeSplitter()
    # Raised ribs for the thumb, aligned with the inclined tip.
    for z,length in ((43,15),(47,19),(51,23)):
        y=seat+b+t+3.6*(55-z)/16
        bead=Part.makeCylinder(1.14,length,V(-length/2,y-0.46,z),V(1,0,0))
        for sign in (-1,1):
            bead=bead.fuse(Part.makeSphere(1.14,V(sign*length/2,y-0.46,z)))
        o=o.fuse(bead)
    return o.removeSplitter()

sweep=box(-phone_w/2,-phone_d/2,floor+0.001,phone_w,phone_d,2*phone_h)
assert case.common(sweep).Volume<1e-5
report['phone_sweep_hard_parts_mm3']=0
report['nominal_pad_compression_mm_per_side']=2.0-(clear_x+0.25)
for name,g,t in [('Hook3',3.6,1.35),('Hook45',5.6,2.65)]:
    s=spring(g,t)
    check(s)
    assert s.common(case).Volume<1e-5
    for x in (-11.5,11.5):
        for z in (60,88):
            assert cylinder(x,-B-6,z,3.65,B+6+D/2-0.1).common(case).Volume<1e-5
            assert cylinder(x,D/2-0.5,z,1.65,5).common(case).Volume<1e-5
            assert cylinder(x,seat,z,2.04,5.58).common(s).Volume<1e-5
    add(name,s,ink,name=='Hook3')
    export(name,s,True)
    report["parts"][name].update(gap=g,throat=t)
# Optional foam cut patterns. These are purchased, not hard printed.
for sign,name in ((1,'PadRight'),(-1,'PadLeft')):
    pp=prism_yz([(-4,21),(4,21),(4,47),(-4,47)],W/2-1.75,2)
    pp=pp.makeFillet(1.4,[e for e in pp.Edges if e.BoundBox.XLength>1.9])
    if sign<0: pp=pp.mirror(V(),V(1,0,0))
    assert pp.common(case).Volume < 1e-6
    add(name,pp,(0.08,0.08,0.08),False)
doc.recompute()
Gui.activeDocument().activeView().viewAxonometric()
Gui.activeDocument().activeView().fitAll()
doc.saveAs(str(out/"DF02.FCStd"))
(out/"checks.json").write_text(json.dumps(report,indent=2))
