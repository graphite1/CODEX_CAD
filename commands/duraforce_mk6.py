"""DF06 | push release holster prototype. CadQuery 2.7.0.
X right as viewed from the front, +Y towards pouch, Z up, mm.
Usage: python duraforce_mk6.py <destination>. Supplied model is a 77 x 16.5 x 163 assumption.
"""
import cadquery as cq
from cadquery import exporters
from pathlib import Path
import math as m,json,sys
import numpy as np
from df06_spring import trace, MAIN, LIGHT, RESET
def B(x,X,y,Y,z,Z):return cq.Solid.makeBox(X-x,Y-y,Z-z,(x,y,z))
def P(pts,y,Y):return cq.Workplane('XZ',origin=(0,Y,0)).polyline(pts).close().extrude(Y-y).val()
def S(pts,x,X):return cq.Workplane('YZ',origin=(x,0,0)).polyline(pts).close().extrude(X-x).val()
def cyl(x,z,r,y,Y):return cq.Solid.makeCylinder(r,Y-y,(x,y,z),(0,1,0))
def mirror(q):return q.mirror('YZ')
def pair(q):return [q,mirror(q)]
def join(*p):return p[0].fuse(*p[1:]).clean()
def minus(s,*cuts):return s.cut(*cuts).clean()
def hull(half):return half+[(-x,z) for x,z in reversed(half)]
def bevel(q,size,sel):
    return cq.Workplane(obj=q).edges(sel).chamfer(size).val()
def roundedge(q,size,sel):
    return cq.Workplane(obj=q).edges(sel).fillet(size).val()
def cutslot(x,z,x1,z1,r,y,Y):
    return cq.Workplane('XZ',origin=((x+x1)/2,Y,(z+z1)/2)).slot2D(m.hypot(x1-x,z1-z)+2*r,2*r,m.degrees(m.atan2(z1-z,x1-x))).extrude(Y-y).val()
GX,GZ=21.45,74.0
M=1.05
RI,RO=14.7,8.4
ratio=RO/RI
pitch=m.pi*M
alpha=m.radians(20)
root=1.36
th=pitch/4-.05
# Drive layer, output layer. 0.3 side gaps against the fixed cheeks.
I,J=-16.75,-13.05
F,H=-22.55,-17.23
A,D=-25.6,-22.85
bolts=[(x*s,z) for x,z in [(34.8,7),(26.4,55.25),(GX,GZ),(20.6,124.1)] for s in [1,-1]]
outline=hull([(30,-8),(37.7,-.3),(37.7,119),(29,127.7),(13,127.7),(8,125.8)])
def outer(y,Y):return P(outline,y,Y)
def sector(N,y0,y1):
    R=M*N/2
    rb=R*m.cos(alpha)
    def half(r):
        b=m.acos(min(1,rb/r))
        return th/R+m.tan(alpha)-alpha-m.tan(b)+b
    def pt(r,a):return (GX+r*m.cos(a),GZ+r*m.sin(a))
    wire=cq.Workplane('XZ',origin=(0,y1,0)).moveTo(*pt(R-root,-half(rb)))
    step=2*m.pi/N
    for i in range(N):
        a=i*step
        wire=wire.lineTo(*pt(rb,a-half(rb)))
        for sign in [-1,1]:
            rs=[rb+(R+M-rb)*(j/10)**1.5 for j in range(11)]
            if sign==1:rs.reverse()
            wire=wire.spline([pt(r,a+sign*half(r)) for r in rs[1:]],includeCurrent=True)
            if sign<0:wire=wire.threePointArc(pt(R+M,a),pt(R+M,a+half(R+M)))
        wire=wire.lineTo(*pt(R-root,a+half(rb))).threePointArc(pt(R-root,a+step/2),pt(R-root,a+step-half(rb)))
    return wire.close().extrude(y1-y0).val()
def rack(low,high,origin,k0,k1):
    # U along motion, V positive toward gear. Valley at origin.
    pts=[(low,-root)]
    for k in range(k0,k1+1):
        center=origin+(k+.5)*pitch
        for a,b in [(-1,-root),(-1,M),(1,M),(1,-root)]:
            pts.append((center+a*(th-b*m.tan(alpha)),b))
    pts.append((high,-root))
    assert all(p[0]<q[0] for p,q in zip(pts,pts[1:])),pts
    return pts
# The lower rail is part of the jaw. Positive Y faces the frame.
PIN_X,PIN_Z,PIN_R=21.45,38.32,1.60
CAM_GAP=.265 # horizontal distance to the tangent at nominal engagement
LO,HI=35.4,41.8
GUIDE=0.20   # vertical running clearance per side
DEPTH=.40    # total lower running clearance without the leaf
PRELOAD=.18
PAD=37.16
BUMPER=.30
def xy(pts,z,Z):
    return cq.Workplane('XY',origin=(0,0,z)).polyline(pts).close().extrude(Z-z).val()

def gear(bore=6.30):
    # Two separate lands. The middle relief avoids three-point bore binding.
    solid=join(sector(28,I,J),sector(16,F,I+.15))
    return minus(solid,cyl(GX,GZ,bore/2,-24,-12),cyl(GX,GZ,3.38,-20.48,-15.12),
                 *[cyl(GX+10.72*m.cos(i*m.pi/3),GZ+10.72*m.sin(i*m.pi/3),1.49,-18,-12) for i in range(6)])

def bend(u):
    # End-loaded cantilever, unit tip displacement, tangent 0 at the root.
    u=min(1,max(0,u))
    return .5*u*u*(3-u)
def strip(x0,x1,fn,thick,steps=13):
    high=[(float(x),fn(x)) for x in np.linspace(x0,x1,steps+1)]
    return high+[(x,z-thick) for x,z in reversed(high)]

def lower_tab(crush=PRELOAD):
    # Arm rack has a unilateral cam. The flared side only restrains outward lost motion.
    def edge(z):return PIN_X-PIN_R*m.hypot(1,ratio)-CAM_GAP-(z-PIN_Z)*ratio
    web=P([(13.15,LO),(42.55,LO),(42.55,HI),(23.86,HI),
           (23.86,35.86),(edge(35.86),35.86),(edge(HI),HI),(13.15,HI)],-15.35,-11.75)
    # Leave extra stock under the notch to keep the inner web strong.
    web=join(web,B(13.15,27,-15.35,-11.75,34.35,LO+.35))
    web=minus(web,B(24.25,39.1,-14.05,-10,35.55,41.52))
    if crush is None:return web
    def surf(x):return -11.75-crush*bend((39.1-x)/12.85)
    leaf=xy(strip(24.98,39.42,surf,1.23),36.22,40.85)
    # Shallow contact crown. Under preload the crest rides flush with the rail wall.
    x0=26.25
    peak=surf(x0)+DEPTH+PRELOAD
    nub=xy([(25.09,surf(25.09)-.4),(25.09,surf(25.09)),(x0,peak),
            (27.87,surf(27.87)),(27.87,surf(27.87)-.4)],36.22,40.85)
    return join(web,leaf,nub)

def registered(x,z,radius,top,length):
    cone=cq.Solid.makeCone(radius,radius-.30,.36,(x,top+length-.36,z),(0,1,0))
    return join(cyl(x,z,radius,top-.2,top+length-.35),cone)

def shuttle(travel=0.):
    side=[(9.8,-3.8),(9.8,40.6),(7.0,40.6),(5.19,42.6)]
    side+=[(GX-RI-.2+v,u) for u,v in rack(50.4,78.2,GZ,-7,0)]
    side+=[(5.19,79.2),(3.25,81.5),(3.25,107.8)]
    a=P(hull(side),I,J)
    tooth=P([(-3.0,101.2),(-3.25,101.2),(-6.7,106.6),(-6.7,107.8),(-3.0,107.8)],I,J)
    shoe=roundedge(B(-27.5,27.5,-12.35,7.65,-3.8,0),2.6,'|Z')
    vents=cq.Workplane('XY',origin=(17,-2,-5)).slot2D(14,5,90).extrude(7).val()
    shoe=minus(shoe,*pair(vents))
    # Two compliant lips decelerate the carriage just before the upper shoulders touch.
    bar=join(B(-23.38,23.38,F,-17.08,36.12,40.6),B(-9.8,9.8,-18,-16.1,36.12,40.6))
    bar=minus(bar,cyl(0,34.2,3.15,-24,-15),*pair(B(5.30,19.53,-23,-16.93,38.43,41.5)))
    compression=max(0.,travel-(16.-BUMPER))
    def limit(x):return 40.6-compression*bend((x-5.30)/12.05)
    flex=P(strip(4.98,18.78,limit,1.39),F,-17.80)
    flex=join(flex,P([(16.18,40.02),(16.18,limit(16.18)),(17.35,40.6+BUMPER-compression),
                       (18.55,limit(18.55)),(18.55,40.02)],F,-17.80))
    bar=join(bar,*pair(flex),*pair(cyl(PIN_X,PIN_Z,PIN_R,-18.60,-12.26)))
    # Low stop: one leaf in the underside of the shoe. Hard stop remains at -0.55.
    shoe=minus(shoe,B(-3.80,3.80,-9.4,8,-5,-1.54))
    def low(y):return -3.8+max(0.,-travel-.55+BUMPER)*bend((y+9.4)/14.0)
    tab=S(strip(-9.72,6.35,lambda y:low(y)+1.42,1.42),-3,3)
    tip=S([(3.1,low(3.1)+.4),(3.1,low(3.1)),(4.6,low(4.6)-BUMPER),
           (6.07,low(6.07)),(6.07,low(6.07)+.4)],-3,3)
    return join(a,tooth,shoe,bar,tab,tip,B(-9.8,9.8,-15,-9,-3.8,0))
def button():
    # Captive stepped gate, assembly inserts from the rear of the cowl.
    s=join(B(-11.45,44.35,F,J,107.8,116.4),B(15,28,F,J,105.45,118.75),
           B(-11.45,-7.5,F,J,105.6,118.6))
    s=minus(s,B(-3.8,8.15,-17.18,-12,106,118),cyl(-12.6,112.1,1.78,-23,-12))
    # Front-edge knurling is also tactile on the side of the thumb pad.
    s=bevel(s,.83,'>X')
    for h in [109.9,112.1,114.3]:
        s=minus(s,cq.Solid.makeCylinder(.64,6,(44.48,-20.8,h),(0,1,0)))
    return s
def wing(crush=PRELOAD):
    low=[(u,GZ+RO+.20-v) for u,v in rack(4.6,41.0,GX,-4,3)]
    bar=P(low+[(41.,100),(4.6,100)],F,H)
    bar=minus(bar,B(3.9,41.5,-24,-19.7,90.25,97.7))
    # High outside cheeks, a recessed independent side contact for the phone.
    cheek=S([(-21,55),(-12,42.5),(0,42.5),(11.8,54),(11.8,89),(5,100),(-17,100),(-21,96)],40.5,44.5)
    cheek=bevel(cheek,1.25,'>X')
    cheek=minus(cheek,B(39.5,46,-8.35,8.35,49.9,92.6))
    beam=P([(40.5,95),(43.3,95),(43.3,92.5),(39.60,58),(41.35,53),(39.1,53),(PAD,57.5),(PAD,61),(40.5,92.5)],-6.65,6.65)
    beam=roundedge(beam,.78,'|Y and <Z')
    bezel=P([(38.55,54),(41,48),(44.25,54),(44.25,96),(41.2,100),(38.55,97.3)],-24.9,-10.8)
    bezel=bevel(bezel,.88,'<Y')
    for z in [60,64.5,69]:
        bezel=minus(bezel,cutslot(40.3,z,42.6,z+2.3,.73,-26,-23.85))
    rear=P([(35.3,55.5),(41.7,50),(43.5,56),(43.5,90),(40.5,96),(35.3,92.5)],9.75,12.3)
    spine=P([(38.55,LO),(42.55,LO),(44.32,39.25),(44.32,53.5),
             (40.8,57.5),(38.55,54.2)],-15.35,-10.65)
    # Faceted skirt hides the arm socket from the front.
    shield=P([(38.55,54.9),(38.55,40.5),(41.38,36.35),(44.25,41.2),(44.25,64.2)],-23.1,-13.9)
    shield=bevel(shield,.65,'<Y')
    return join(cheek,beam,bezel,rear,bar,spine,shield,lower_tab(crush))
def frame(gap):
    back=P(hull([(33,-8),(43.5,1),(43.5,24),(34,38),(34,108),(30,119),(23,125)]),9.35,12.5)
    back=minus(back,*pair(cutslot(20,36,24.8,95,4.1,8,14)),*pair(cutslot(18,112,26,112,2,8,14)))
    slab=B(-33,33,-12.75,12.5,-8,-4.35)
    foot=P([(32,-8),(37,-8),(43.5,-1.5),(43.5,-1.1),(32,-1.1)],-12.75,12.5)
    side=S([(-12.75,-1.6),(-12.75,24),(-7,31),(5,35),(12.5,24),(12.5,-1.6)],40.5,43.5)
    side=minus(side,cq.Workplane('YZ',origin=(39,-.4,15)).slot2D(15.5,5.5,24).extrude(6).val())
    plate=outer(-12.75,-9.15)
    skid=P([(29,-8),(37,-8),(43.5,-1.5),(43.5,24),(37.7,34),(29,34)],-12.75,-9.15)
    # Support the springs from the back without closing off the shelf's assembly passage.
    support=join(B(10.05,32.15,-16.75,-12.65,16.68,52.30),
                 B(30.85,37.6,-16.75,-12.5,32.42,44.2))
    topguide=B(8.1,37.55,-17.0,-12.42,90.18,100)
    body=join(plate,slab,back,*pair(foot),*pair(skid),*pair(side),*pair(support),*pair(topguide))
    body=minus(body,B(-28.1,28.1,-16,-8,-4.35,16.4),*pair(B(13,23,-6,6,-10,-2)))
    # The track opens towards -Y. Its front bearing face is on the removable cowl.
    groove=B(12.47,39,-18.0,-11.75+DEPTH,34.35-GUIDE,HI+GUIDE)
    channel=B(PIN_X-1.98,PIN_X+1.98,-18,-11.95,35.67,56.6)
    body=minus(body,*pair(groove),*pair(channel))
    # Bore shoulders and positive case datums; one elongated socket per pair.
    body=join(body,*pair(cyl(GX,GZ,4.62,-12.87,-12.56)))
    body=minus(body,cyl(12.35,122.55,1.60,-14,-11.13),
               cutslot(-34.92,23.7,-34.92,24.3,1.60,-14,-11.13))
    # Clip spring. The nose bears against solid back, between the lightening slots.
    yi=12.5+gap
    tip=12.5+(1.35 if gap<4 else 2.5)
    spring=S([(11.9,125),(yi+.65,125),(yi+3.15,122.5),(yi+3.15,57),(yi+4.0,47),(yi+1.5,47),(tip,54),(tip,56),(yi,60),(yi,116.8),(12.5,116.8),(11.9,117)],-12,12)
    for h in [50.5,53.5,56.5]:
        spring=minus(spring,cutslot(-7,h,7,h,.72,yi+3.15+(57-h)*.085-.48,yi+5))
    body=join(body,spring)
    # Rounded transition at inside of spring.
    es=[e for e in body.Edges() if abs(e.Center().y-yi)<.01 and abs(e.Center().z-116.8)<.01]
    if es:body=body.Solids()[0].fillet(1.45,es)
    return minus(body,*[cyl(x,z,1.27,-18,-9) for x,z in bolts])
def bores(o,lower=False):
    return minus(o,*[cyl(x,z,1.7,-30,-12) for x,z in bolts if (not lower or z<58)])
def cowl():
    # Head houses the spring-loaded release slider. Two shoulders form the travel stops.
    head=outer(D-.1,-12.75).intersect(B(-40,40,-24,-12,100.38,130))
    guard=P([(34.6,101.25),(37.5,101.25),(40.85,104.6),(40.85,107.43),(34.6,107.43)],D-.1,-12.75)
    brow=P([(34.5,116.77),(40.85,116.77),(40.85,118.55),(36.5,120.2),(34.5,120.2)],D-.1,-12.75)
    head=join(head,guard,brow)
    # Rear keyway for the rack catch; narrower slot in front constrains the trigger.
    head=minus(head,B(-33.15,-7.02,D,-12,102.6,121.60),cyl(-32,112.1,1.78,D,-12),
               B(-10,43,D,-12,107.45,116.75),B(11,28,D,-12,105.1,119.1),
               B(-7.22,3.81,-17.18,-12,99,124.44))
    face=outer(A,D).intersect(B(-40,40,-26,-22,58.23,130))
    face=bevel(face,1.26,'<Y')
    post=cyl(GX,GZ,3,D-.18,-12.87)
    # Tongue on the cowl for the two horizontal racks.
    rib=B(3.25,37.4,D-.1,-19.98,90.53,97.42)
    # Long side runners, bearing wall and two stops immediately below the gear pair.
    foot=outer(D,-12.75).intersect(B(-40,40,-23,-12,-9,-4.18))
    foot=minus(foot,cyl(0,-2.20,3.15,-24,-16.92),B(-11,11,-17,-12,-4.46,0))
    sides=outer(D,-12.75).intersect(B(32.45,39,-23,-12,-7,58.8))
    stop=join(B(8.08,37.7,D,-12.75,56.6,58.75),B(23.91,37.7,D,-12.75,52.68,58.6))
    stop=minus(stop,B(7.9,38,-17.08,-12,57.77,59))
    # Thin front tie. It remains ahead of the drive rack and above the bar.
    tie=B(-10,10,D,-17.1,56.6,58.8)
    shell=join(face,head,*pair(post),*pair(rib),foot,*pair(sides),*pair(stop),tie)
    shell=minus(shell,*pair(B(31.95,39,-17.04,-12,32.12,44.47)),
                cyl(34.98,24,1.55,-24,-21.23),cutslot(-35.24,24,-34.72,24,1.55,-24,-21.23))
    # Inward flange closes each runner after the mechanism is laid into the cowl.
    flange=join(B(23.90,37.66,-16.80,-15.35,34.4,41.75),
                B(32.45,37.66,-17.4,-15.35,34.4,41.75))
    shell=join(shell,*pair(flange),*pair(cyl(GX,GZ,4.62,D-.3,D+.12)),
               registered(12.35,122.55,1.42,-12.75,1.29),
               registered(-34.92,24,1.42,-12.75,1.29))
    # Recessed parallel lines in a tapered field at each gear axis.
    cheek=P([(5,80.3),(16.5,67),(27.6,65),(34.5,69.1),(34.5,81),(15,94.4),(5,90.6)],-26.65,-25.3)
    cheek=minus(cheek,cyl(GX,GZ,4.65,-28,-24))
    cheek=bevel(cheek,.73,'<Y')
    shell=join(shell,*pair(cheek))
    for u,v,w,h in [(11,83,16.8,79),(11,87.4,26.6,76.6),(15,89,29.8,78.8)]:
        shell=minus(shell,*pair(cutslot(u,v,w,h,.85,-28,-25.88)))
    # V-channel and a physical arrow at the release side.
    shell=minus(shell,*pair(cutslot(3.2,104.5,31,86,1.16,-27,-24.64)),
                *pair(cutslot(3.2,110.7,28,94.3,.83,-27,-24.72)))
    arrow=P([(32.1,107.7),(32.1,110.3),(29.5,112.1),(32.1,113.9),(32.1,116.5),(25.8,112.1)],-28,-24.60)
    shell=minus(shell,arrow,arrow.translate((-4.85,0,0)))
    return bores(shell)
def door():
    p=outer(A,D).intersect(B(-40,40,-26,-22,-9,57.93))
    p=bevel(p,1.2,'<Y')
    # Broad clean facets, shallow flutes. No opening over the spring.
    raised=P([(3.4,1.5),(8.5,1.5),(31.6,19.1),(31.6,47.5),(28.8,49.7),(3.4,30.1)],-26.77,-25.3)
    raised=bevel(raised,.94,'<Y')
    p=join(p,*pair(raised))
    for u,v,w,h,rad in [(8,11.8,26.8,26.2,1.22),(8,19,26.8,33.4,1.16),(8,26.2,18.4,34.2,1.05)]:
        p=minus(p,*pair(cutslot(u,v,w,h,rad,-27.3,-25.80)))
    p=minus(p,*pair(cutslot(3.7,36.4,19,48.2,.98,-27,-24.6)))
    # Pair of shallow stamped chevrons at the hatch joint, clear of the spring track.
    stamp=P([(-9.2,47.1),(0,42),(9.2,47.1),(9.2,50.25),(0,45.15),(-9.2,50.25)],-26.56,-25.41)
    p=join(p,stamp,stamp.translate((0,0,5.35)))
    # Moving and fixed spring end pins are trapped under the hatch.
    p=join(p,*pair(registered(34.98,24,1.37,D,1.29)))
    p=minus(p,cyl(0,-2,1.59,-24.31,-22),cutslot(0,33.35,0,50.15,1.59,-24.31,-22))
    return bores(p,True)

def spring_shape(pars,stroke=0,free=False):
    # Offsets of a neutral curve with circular feet at the two axes.
    # Use arc segments with a tight chord tolerance for the hairpins.
    pts,_=trace(pars,stroke,free,.34)
    depth=pars[5]; pad=pars[6]; w=pars[4]/2
    y=-17.8-depth/2 if pars==RESET else -19.825-depth/2
    d=np.gradient(pts,axis=0); normal=np.column_stack([-d[:,1],d[:,0]])/np.linalg.norm(d,axis=1)[:,None]
    # Cubic interpolants evaluated piecewise to avoid highly oscillatory spans.
    def spl(x):
        return cq.Edge.makeSpline([cq.Vector(float(u),y,float(z)) for u,z in x],tol=1e-6)
    l=pts+w*normal
    r=pts-w*normal
    def V(p):return cq.Vector(float(p[0]),y,float(p[1]))
    edges=[]
    # Split by index along the curve, sharing end points.
    for side in (l,r[::-1]):
        if edges:edges.append(cq.Edge.makeLine(V(l[-1]),V(r[-1])))
        for a in range(0,len(side)-1,14):
            v=side[a:a+15]
            edges.append(spl(v) if len(v)>2 else cq.Edge.makeLine(*[V(x) for x in v]))
    edges.append(cq.Edge.makeLine(V(r[0]),V(l[0])))
    strip=cq.Solid.extrudeLinear(cq.Wire.assembleEdges(edges),[],(0,depth,0))
    spring=join(strip,*[cyl(x,z,pad,y,y+depth) for x,z in pts[[0,-1]]])
    if pars!=RESET:
        spring=join(spring,*[cyl(x,z,1.28,-23.95,-22.28) for x,z in pts[[0,-1]]])
    return spring

def get_pose(q,travel,push,power,reset,key='3'):
    p=q['Rotor'].rotate((GX,0,GZ),(GX,1,GZ),m.degrees(travel/RI))
    return {'Frame':q['Frame'+key],'Cowl':q['Cowl'],'Hatch':q['Hatch'],
      'Lift':(q['Lift'] if -.25<=travel<=15.70 else shuttle(travel)).translate((0,0,travel)),'R':p,'L':mirror(p),
      'Right':q['Right'].translate((ratio*travel,0,0)),'Left':q['Left'].translate((-ratio*travel,0,0)),
      'Release':q['Release'].translate((-push,0,0)),'Power':power,'Reset':reset}
def check(name,q):
    print(name,len(q.Solids()),round(q.Volume(),3),q.isValid(),flush=True)
    assert len(q.Solids())==1 and q.isValid() and q.Volume()>0,name
    return q.Solids()[0]
def for_print(name,q):
    if name.startswith("Frame") or name=="TestTrack":pr=q.rotate((0,0,0),(0,1,0),90)
    elif name in ('Rotor','Hatch','Release','TestBack','Power','Soft'):pr=q.rotate((0,0,0),(1,0,0),-90)
    else:pr=q.rotate((0,0,0),(1,0,0),90)
    b=pr.BoundingBox()
    return pr.translate((-b.xmin,-b.ymin,-b.zmin))
def build(out):
    out=Path(out)
    for s in ['STEP','STL']: (out/s).mkdir(exist_ok=True,parents=True)
    parts={}
    def put(n,s):
        q=check(n,s.clean())
        path=str(out/'STEP'/(n+'.step'))
        q.exportStep(path)
        r=cq.importers.importStep(path).val()
        assert r.isValid() and len(r.Solids())==1 and abs(r.Volume()/q.Volume()-1)<.0001,n
        parts[n]=q
        # STL includes free flexures. Assembly and jaw STEP use installed position.
        pr=for_print(n,wing(0) if n=='Right' else mirror(wing(0)) if n=='Left' else q)
        fine=n in ['Rotor','Power','Reset','Soft']
        pr.exportStl(str(out/'STL'/(n+'.stl')),.004 if fine else .014,.055 if fine else .09,relative=False)
    put('Cowl',cowl())
    put('Hatch',door())
    put('Power',spring_shape(MAIN,free=True))
    put('Reset',spring_shape(RESET,free=True))
    put('Soft',spring_shape(LIGHT,free=True))
    put('Release',button())
    put('Right',wing())
    put('Left',mirror(parts['Right']))
    put('Lift',shuttle())
    put('Rotor',gear())
    put('Frame3',frame(3.45))
    put('Frame45',frame(5.35))
    # Short test pieces are machined from the production profiles.
    race=parts["Frame3"].intersect(B(12,38,-17,-8,32.6,43.6))
    # One-piece calibration race recreates the clamped guide gap.
    race=join(race,B(23.90,37.58,-16.75,-15.35,33.88,42.30))
    put("TestTrack",race)
    put("TestRunner",join(lower_tab(0),B(39.3,45.3,-15.35,-10.6,34.8,42.4)))
    spindle=join(cyl(0,0,8.5,A,D+.12),cyl(0,0,3,D,-12.87))
    put("TestPost",minus(spindle,cyl(0,0,1.7,-30,-12)))
    # Optional bench mockup for the short latch cycle before printing the frame.
    # Reuses production Release and Reset. No power spring in this fixture.
    crown=parts['Cowl'].intersect(B(-40,44,-28,-12,100.38,130))
    put('TestHead',crown)
    rail=B(3.62,7.65,-17.55,-12.52,92.65,99.85)
    guard=join(outer(-12.75,-9.15).intersect(B(-40,40,-14,-9,92.5,130)),*pair(rail))
    guard=minus(guard,cyl(12.35,122.55,1.60,-14,-11.13))
    put('TestBack',minus(guard,*[cyl(x,z,1.27,-14,-8) for x,z in bolts[-2:]]))
    key=join(parts['Lift'].intersect(B(-8,8,-18,-12,84,109)),B(-3.25,3.25,I,J,73,86),B(-10,10,I,J,67,74))
    put('TestKey',key)
    case=cq.Compound.makeCompound([parts[n] for n in ('TestBack','TestHead','TestKey','Release')]+[spring_shape(RESET)])
    case.exportStep(str(out/'Test-Release.step'))
    assert len(cq.importers.importStep(str(out/'Test-Release.step')).val().Solids())==5
    (out/'volume_mm3.json').write_text(json.dumps({k:v.Volume() for k,v in parts.items()},indent=2))
    for t in (0,16):
        power=check('Power assembled',spring_shape(MAIN,t))
        reset=check('Reset assembled',spring_shape(RESET))
        for key in (['3','45'] if t==0 else ['3']):
            pose=get_pose(parts,t,0,power,reset,key)
            case=cq.Compound.makeCompound(list(pose.values()))
            name='Assembly-'+key+('-Open' if t else '')
            path=str(out/(name+'.step'))
            case.exportStep(path)
            test=cq.importers.importStep(path).val()
            assert test.isValid() and len(test.Solids())==len(pose),name
            print(name,'OK',flush=True)
if __name__=='__main__':build(sys.argv[1] if len(sys.argv)>1 else 'DF06-build')
