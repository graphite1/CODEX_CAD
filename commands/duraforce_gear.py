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
wall, floor = 2.0, 4.0
W, D = phone_w + 2*clear_x, phone_d + 2*clear_y
H = 116.0
A, B = W/2 + wall, D/2 + wall
seat = B + 0.35
rail_clearance = 0.35
headroom = 0.8
assert 78 <= W <= 85 and 18 <= D <= 22 and 156 <= phone_h <= 172
assert 0.25 <= rail_clearance <= 0.55
V = App.Vector
here = Path(globals().get("__file__",str(Path.home()/"DF03G.FCMacro"))).resolve().parent
root = here.parent / "output" if here.name == "commands" else Path.home() / "DuraForce-output"
root.mkdir(exist_ok=True)
out = Path(tempfile.mkdtemp(prefix="GEAR-", dir=str(root)))
doc = App.newDocument("DF_Gear")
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
    fine = name in ('Dial', 'Pawl', 'Lock3', 'Lock45')
    m = MeshPart.meshFromShape(Shape=p, LinearDeflection=0.003 if fine else 0.025,
                               AngularDeflection=0.045 if fine else 0.11, Relative=False)
    bbm = m.BoundBox
    m.translate(-bbm.XMin,-bbm.YMin,-bbm.ZMin)
    m.write(str(out/(name+".stl")))
    bb=s.BoundBox
    report["parts"][name] = dict(volume_mm3=s.Volume, step_ok=True,
        size_mm=[bb.XLength,bb.YLength,bb.ZLength], facets=m.CountFacets)


# -Y is the sculpted front. Solid shield faces out, rear slide faces the pouch.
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


outer=rounded(2*A,2*B,0,H,4.6)
heel=box(-A,-B-2,0,2*A,2*B+4,H+3)
heel=heel.makeFillet(5.6,[e for e in heel.Edges if e.BoundBox.ZMax<0.01 and e.BoundBox.YLength>1])
outer=outer.common(heel).removeSplitter()
outer=outer.makeFillet(1.0,[e for e in outer.Edges if e.BoundBox.ZMax<0.01 and e.BoundBox.XLength>40])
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

# Main impact face is closed. Swept rails, contrasting bevel widths and
# a recessed chevron define the front without dye or a separate trim piece.
def ribs(pts,height,r,ch):
    rail=panel(pts,-B-height,height+0.23,r,ch)
    return pair(rail)
case=case.fuse(ribs([(A-5,101),(A-5,25),(A-18,6),(A-29,6),
                      (A-12,31),(A-12,84)],1.35,2.75,1.17)).removeSplitter()
case=case.fuse(ribs([(25.5,79),(25.5,53),(4,27),(4,40),(18,57),(18,71)],
                    1.02,2.6,0.94)).removeSplitter()
for j in range(3):
    s=slot(0,-B-1,0,10.5,1.05,1.6)
    s.rotate(V(),V(0,1,0),65)
    s.translate(V((j-1)*5.6,0,57))
    case=case.cut(s)
for z in (12,20):
    s=panel([(4,z-4),(4,z),(23,z+21),(23,z+17)],-B-2,2.67,1.12)
    case=case.cut(pair(s))
for z in (31,39,47,55,63,71):
    groove=prism_yz([(-6,z-4),(6,z+3),(6,z+6),(-6,z-1)],A-0.52,1.1)
    case=case.cut(pair(groove))
# One push port, two drain slots, flush grit paths.
for x,w,d in [(0,36,13),(-30,14,9),(30,14,9)]:
    tool=rounded(w,d,-1,floor+2,d/2-0.2)
    tool.translate(V(x,0,0))
    case=case.cut(tool)
for sign in (-1,1):
    case=case.cut(box(-35,sign*3.2-1.3,floor-1.2,70,2.6,2))
# Arched, perforated stand-offs outside the slide. Strap tunnels are optional.
arc=Part.makeCylinder(185,68,V(0,B+3.6+185,0))
pad=prism_yz([(B-0.4,9),(B+10,20),(B+10,39),(B-0.4,53)],23,12)
pad=pad.cut(arc)
pad=pad.makeFillet(1.25,[e for e in pad.Edges if e.CenterOfMass.y>B+3.5])
tunnel=prism_yz([(B+1.25,23),(B+3.7,23),(B+3.7,34),
                 (B+2.48,35.23),(B+1.25,34)],22,14)
case=case.fuse(pair(pad.cut(tunnel)))
vent=panel([(21,55),(33,68),(33,99),(21,86)],B-3,5,3.7)
case=case.cut(pair(vent))
case=case.cut(pair(slot(28,B-3,107,7,2.15,5)))
# Open-top C rails. The module is pushed DOWN, not sideways.
# Clearance c per side. Datum seat is 0.35 mm off the rear skin.
c=rail_clearance
root=seat+2.8
lip=root+c
outside=lip+1.45
runner=box(12+c,B-0.25,21,2.1,lip-B+0.4,72)
runner=runner.fuse(box(8.1,lip,21,12+c+2.1-8.1,1.45,72))
runner=runner.fuse(box(8.1,B-0.25,18.6,12+c+2.1-8.1,outside-B+0.25,2.4))
runner=runner.fuse(prism_yz([(B-0.25,13),(outside,18.6),(outside,19),(B-0.25,19)],8.1,12+c+2.1-8.1))
case=case.fuse(pair(runner)).removeSplitter()
# The flex tab rises from the base. A lead-in ramp deflects it inwards
# during assembly. An undercut catches the lower edge of the spine window.
for sign in (-1,1):
    x=sign*6.8
    case=case.cut(box(x-0.8,B-3,10,1.6,5,29))
    case=case.cut(cylinder(x,B-3,10,1.3,5))
case=case.cut(box(-7.6,B-3,38,15.2,5,1.8))
tooth=prism_yz([(B-0.3,29.45),(seat+1.1,29.45),(seat+1.1,31.1),
                (B,36.5),(B-0.3,36.5)],-5.6,11.2)
case=case.fuse(tooth).removeSplitter()
check(case)
add('Shield',case,ink)
export('Shield',case)
gauge=rounded(2*A,2*B,0,9,4.6).cut(rounded(W,D,-1,11,2.6))
add('FitRing',gauge,ink,False)
export('FitRing',gauge)
# Gear edition: two M3 x 10 button head screws as pivots.
zseat=floor+phone_h+headroom
nose=1.8
cx,cy=6.64,D/2+8.0
pilot=2.5
gear_t=3.4
def post(x,y,z,r,h):
    return Part.makeCylinder(r,h,V(x,y,z))
def pin():
    return V(-cx-3.95/math.sqrt(2),cy-3.95/math.sqrt(2),zseat)

def module(gap,throat):
    a=root
    r=3.65
    t=2.7
    b=outside+gap
    u=outside+throat
    def p(y,z):return V(-12,y,z)
    last=p(seat,21)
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
    line(a,21)
    line(a,103)
    arc(a+r,103+r,a+2*r,103)
    line(b,85)
    line(b,56)
    line(u+0.55,55.5)
    arc(u,54.9,u+0.06,54.2)
    line(b+0.5,42)
    arc(b+0.5+t/2,42-t/2,b+0.5+t,42)
    line(b+t,55)
    line(b+t,85)
    line(a+2*r+t,103)
    # Tangent, reverse curvature between the two independently sized springs.
    spine=seat+2.75
    R=6
    dx=spine+R-(a+r)
    dz=math.sqrt((R+r+t)**2-dx**2)
    theta=math.atan2(dz,dx)
    def bend(angle): return (a+r+(r+t)*math.cos(angle),103+(r+t)*math.sin(angle))
    arc(*bend(theta/2),*bend(theta))
    arc(spine+R-R*math.cos(theta/2),103+dz-R*math.sin(theta/2),spine,103+dz)
    line(spine,zseat-16)
    line(cy+7.15,zseat-8.2)
    line(cy+7.15,zseat)
    line(cy-7.5,zseat)
    line(cy-7.5,zseat-8.2)
    line(seat,zseat-14)
    line(seat,21)
    o=Part.Face(Part.Wire(edges)).extrude(V(24,0,0))
    hole=panel([(-6.65,29.05),(6.65,29.05),(6.65,37.7),(-6.65,37.7)],B-0.5,5,1.1)
    o=o.cut(hole)
    # The full-width spring bears on the two outer lips; the pouch clears both.
    # Smooth release lip corners as they enter the pouch.
    end=panel([(-12,65),(12,65),(12,44),(7,39),(-7,39),(-12,44)],root+0.5,15,1.0)
    o=o.cut(box(-14,root+0.6,38,28,14,21).cut(end))
    # Blind thumb grooves near end of spring, clear of bending root
    for z in (45,48.5,52):
        g=slot(0,b+t+0.5*(55-z)/13-0.38,z,14,0.68,1.25)
        o=o.cut(g)
    # Smooth the edges of the dial base and core the web between the axes.
    o=o.makeFillet(2.0,[e for e in o.Edges if e.BoundBox.ZLength>7 and abs(e.CenterOfMass.y-(cy+7.15))<0.01 and abs(abs(e.CenterOfMass.x)-12)<0.01])
    for x in (-cx,cx):
        o=o.cut(post(x,cy,zseat-7.4,pilot/2,8))
    # Short printed stop follows the sector slot.
    xy=pin()
    o=o.fuse(post(xy.x,xy.y,zseat-0.3,0.77,2.65))
    # Short guards on both sides of the mesh.
    for y in [cy-7.35,cy+6.28]:
        guard=box(-1.7,y,zseat-0.4,3.4,1.05,3.75)
        o=o.fuse(guard)
    # Relief through the stiff spine with arched ends.
    web=panel([(-4.8,124),(0,118),(4.8,124),(4.8,145),(0,151),(-4.8,145)],
              B-1,7,2.4)
    o=o.cut(web)
    return o.removeSplitter()

# Matched involute pair. Module 0.82, 16 teeth, pressure angle 20 degrees.
# 0.16 mm extra center distance, 0.08 mm tooth thinning per wheel.
def gear(left):
    n=16
    m=0.82
    r=m*n/2
    da=2*math.pi/n
    alpha=math.radians(20)
    rb=r*math.cos(alpha)
    rf,ra=r-1.25*m,r+m
    center=-cx if left else cx
    def v(rad,angle):
        return V(center+rad*math.cos(angle),cy+rad*math.sin(angle),zseat)
    def half(rad):
        u=math.acos(rb/rad)
        return math.pi/(2*n)-0.04/r+math.tan(alpha)-alpha-math.tan(u)+u
    teeth=range(-1,6) if left else range(n)
    angles=[j*da+(0 if left else da/2) for j in teeth]
    edges=[]
    for j,a in enumerate(angles):
        b=angles[j+1] if j+1<len(angles) else angles[0]+2*math.pi
        e=half(rb)
        edges.append(Part.makeLine(v(rf,a-e),v(rb,a-e)))
        for sign in [-1,1]:
            rr=[rb+i*(ra-rb)/7 for i in range(8)]
            if sign>0:rr.reverse()
            pts=[v(k,a+sign*half(k)) for k in rr]
            curve=Part.BSplineCurve()
            curve.interpolate(pts)
            edges.append(curve.toShape())
            if sign<0:
                edges.append(Part.Arc(pts[-1],v(ra,a),v(ra,a+half(ra))).toShape())
        edges.append(Part.makeLine(v(rb,a+e),v(rf,a+e)))
        edges.append(Part.Arc(v(rf,a+e),v(rf,(a+b)/2),v(rf,b-e)).toShape())
    o=Part.Face(Part.Wire(edges)).extrude(V(0,0,gear_t))
    if left:
        tip=box(center-4,nose,zseat,8,cy-nose-2.2,gear_t)
        tip=tip.makeFillet(3.95,[e for e in tip.Edges if e.CenterOfMass.y<nose+0.01 and e.BoundBox.ZLength>3])
        tip=tip.makeFillet(0.78,[e for e in tip.Edges if abs(e.CenterOfMass.z-zseat-gear_t)<0.01 and e.CenterOfMass.y<nose+3])
        o=o.fuse(tip).removeSplitter()
        # Arc window, 90 deg of travel, rounded ends.
        a=math.radians(225)
        b=a+math.pi/2
        mid=(a+b)/2
        def end(a,k):return v(3.95,a)+V(-math.sin(a),math.cos(a),0)*k
        wire=Part.Wire([Part.Arc(v(2.93,a),v(2.93,mid),v(2.93,b)).toShape(),
            Part.Arc(v(2.93,b),end(b,1.02),v(4.97,b)).toShape(),
            Part.Arc(v(4.97,b),v(4.97,mid),v(4.97,a)).toShape(),
            Part.Arc(v(4.97,a),end(a,-1.02),v(2.93,a)).toShape()])
        o=o.cut(Part.Face(wire).extrude(V(0,0,gear_t)))
        for yy in (cy-12.5,cy-10.5):
            o=o.cut(Part.makeCylinder(0.64,5.4,V(center-2.7,yy,zseat+gear_t+0.31),V(1,0,0)))
    else:
        for j in range(6):
            pt=v(4.14,j*math.pi/3)
            o=o.cut(post(pt.x,pt.y,zseat+gear_t-0.72,0.77,1))
    return o.cut(post(center,cy,zseat-1,1.67,gear_t+2)).removeSplitter()

latch=gear(True)
dial=gear(False)
for n,s in [('Pawl',latch),('Dial',dial)]:
    check(s)
    add(n,s,ink)
    export(n,s)
sweep=box(-phone_w/2,-phone_d/2,floor+0.001,phone_w,phone_d,2*phone_h)
dummy=box(-phone_w/2,-phone_d/2,floor+0.001,phone_w,phone_d,phone_h)
assert case.common(sweep).Volume < 1e-5
for name,g,t in [('Gear3',3.45,1.25),('Gear45',5.35,2.45)]:
    s=module(g,t)
    check(s)
    assert s.common(case).Volume < 1e-5, ('case',s.common(case).Volume)
    assert s.common(dummy).Volume < 1e-5
    add(name,s,ink,name=='Gear3')
    export(name,s,True)
    report["parts"][name].update(gap=g,throat=t)
    if name=="Gear3":
        # Same pivot spacing and blind holes as the full back module.
        coupon=s.common(box(-13,cy-8.5,zseat-8.15,26,17,20))
        export('TestDrive',coupon,True)
        shoe=s.common(box(-14,B-1,21,28,5,25))
        # Include rails, tab and stop without printing a full shield.
        sample=case.common(box(-19,D/2-0.5,5,38,10,39))
        check(shoe)
        check(sample)
        export('TestSlide',shoe,True)
        export('TestRail',sample)

    pair_shape=Part.makeCompound([case,s,latch,dial])
    file=str(out/('Assembly-'+name+'.step'))
    pair_shape.exportStep(file)
    back=Part.read(file)
    assert back.isValid() and len(back.Solids)==4
    report['parts'][name]['depth']=back.optimalBoundingBox().YLength
doc.recompute()
Gui.activeDocument().activeView().viewAxonometric()
Gui.activeDocument().activeView().fitAll()
doc.saveAs(str(out/"DF03G.FCStd"))
(out/"checks.json").write_text(json.dumps(report,indent=2))
