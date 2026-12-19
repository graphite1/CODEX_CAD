"""DF04 | symmetric cradle. CadQuery 2.7.0. All measurements in mm.
Run from source with python duraforce_auto.py <new-output-directory>.
Axes: X right, Y towards pouch, Z up. Assembled coordinates at closed stop.
"""
import cadquery as cq
from cadquery import exporters
from pathlib import Path
import math as m,json,sys
out=Path(sys.argv[1]) if len(sys.argv)>1 else Path('DF04-build')
out.mkdir(exist_ok=True,parents=True)
for s in ['STEP','STL']: (out/s).mkdir(exist_ok=True)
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
def frame(gap):
    # Rigid lower cradle, broad back, side-print flex clip.
    back=P(hull([(33,-7),(43.5,1),(43.5,26),(34,38),(34,107),(30,119),(23,125)]),9.35,12.5)
    back=minus(back,*pair(cutslot(20,36,24.8,95,4.1,8,14)),*pair(cutslot(18,112,26,112,2,8,14)))
    slab=B(-33,33,-12.95,12.5,-7,-3.8)
    foot=P([(32,-7),(38,-7),(43.5,-1.5),(43.5,0),(32,0)],-12.95,12.5)
    side=S([(-12.95,-1.6),(-12.95,24),(-7,31),(5,35),(12.5,28),(12.5,-1.6)],40.5,43.5)
    side=minus(side,cutSide())
    plate=P(hull([(29,-7),(33.5,-2.5),(33.5,99),(25,108),(11,108),(5,104)]),-12.95,-9.15)
    skid=P([(29,-7),(38,-7),(43.5,-1.5),(43.5,24),(33.5,34),(29,34)],-12.95,-9.15)
    body=join(plate,slab,back,*pair(foot),*pair(skid),*pair(side))
    body=minus(body,B(-28,28,-14,-8,-3.8,8.35),*pair(B(13,23,-6,6,-9,-2)))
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
    return minus(body,*[cyl(x,z,1.27,-14,-9) for x,z in bolts])
def cutSide():
    return cq.Workplane('YZ',origin=(39,-.4,15)).slot2D(15.5,5.5,24).extrude(6).val()
bolts=[(x*sign,z) for x,z in [(24,14),(20,60),(24,99)] for sign in [1,-1]]
M=1.2; N=20; R=M*N/2; pitch=M*m.pi; alpha=m.radians(20)
root=1.55; th=pitch/4-.055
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
Y0,Y1=-17.10,-13.20
def pinion():
    # Genuine sampled involute. 20° pressure angle, 0.11 mm tooth thinning.
    rb=R*m.cos(alpha)
    def half(r):
        b=m.acos(min(1,rb/r))
        return th/R+m.tan(alpha)-alpha-m.tan(b)+b
    def pt(r,a):return (20+r*m.cos(a),60+r*m.sin(a))
    wire=cq.Workplane('XZ',origin=(0,Y1,0)).moveTo(*pt(R-root,-half(rb)))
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
    return minus(wire.close().extrude(Y1-Y0).val(),cyl(20,60,3.23,-18,-12))
def shuttle():
    # Dual outward-facing racks, two independent click beams. Stem offers direct manual return.
    teeth=[(7.80+v,u) for u,v in rack(42,65,60,-4,0)]
    outline=[(11.45,-3.8),(11.45,27.4),(12.65,28.55),(12.65,29.4),(11.45,30.55),(11.45,32),(8.8,32),(8.8,6.8),(7.0,6.8),(7.0,35),(10.95,35),(11.45,35.5),(11.45,38),(6.25,41)]+teeth
    drive=P(hull(outline),Y0,Y1)
    drive=minus(drive,*pair(cyl(7.9,6.8,.90,-18,-12)))
    shoe=B(-27.5,27.5,-12.5,7.5,-3.8,0)
    shoe=roundedge(shoe,2.4,'|Z')
    shoe=minus(shoe,*pair(cut_floor()))
    drive=join(drive,shoe,B(-11.45,11.45,-15,-9,-3.8,0))
    pad=P(hull([(4.7,10),(6.4,11.7),(6.4,23.3),(4.7,25)]),-22.15,-16.5)
    pad=bevel(pad,.65,'<Y')
    for z in [14,17,20]:pad=minus(pad,cutslot(-4,z,4,z,.69,-23,-21.41))
    return join(drive,pad)
def cut_floor():
    return cq.Workplane('XY',origin=(17,-2,-5)).slot2D(14,5,90).extrude(7).val()
def wing():
    # Slider teeth face down. A longitudinal groove keeps the jaw level throughout travel.
    lower=[(u,72.2-v) for u,v in rack(6,42,20,-3,2)]
    bar=P(lower+[(42,94),(6,94)],Y0,Y1)
    bar=minus(bar,B(4,43,-18,-15.25,79,86))
    # Canted wraparound cheek, soft entry ramp, two stepped faces.
    cheek=S([(-17.1,53),(-12.4,47),(2.5,47),(11.8,56),(11.8,104),(4.3,114),(-9,114),(-17.1,104)],40.45,44.25)
    cheek=bevel(cheek,.95,'>X')
    cheek=minus(cheek,B(39,46,-8.35,8.35,54,102))
    # inward bowed tongue, free lower end. Deflects laterally against the telephone.
    beam=P([(40.45,104),(43.25,104),(43.25,101.5),(40.1,64),(41.6,58),(39.15,58),(37.45,63),(37.45,67),(40.45,101.5)],-7.45,7.45)
    beam=roundedge(beam,.77,'|Y and <Z')
    trim=P([(34.3,56),(39.0,47),(42.0,47),(43.1,53),(43.1,103),(39.6,111),(34.3,103)],-18.9,-10.0)
    trim=bevel(trim,.9,'<Y')
    for h in [58,65,96]:
        trim=minus(trim,cutslot(36.8,h,40.7,h+4,1.05,-20,-17.7))
    # Keep the slide groove continuous up to the root of the cheek.
    cap=P([(36,56),(41.5,52),(43,58),(43,102),(40.5,110),(36,104)],9.7,12.3)
    wing=join(cheek,beam,trim,cap,bar)
    return minus(wing,B(4,38,-17.2,-15.25,79,86))
def fascia():
    face=P(hull([(29,-7),(33.5,-2.5),(33.5,99),(25,108),(11,108),(5,104)]),-19.95,-17.35)
    face=bevel(face,1.18,'<Y')
    # Lower rails with paired, ramped spring seats. Enclose the lower mechanism.
    guide=P([(11.8,-4),(31,-4),(33.5,-1.5),(33.5,40),(11.8,40),(11.8,38.95),(12.98,37.6),(12.98,36.35),(11.8,35.0),(11.8,30.95),(12.98,29.6),(12.98,28.35),(11.8,27.0)],-17.55,-12.95)
    base=B(-29,29,-17.55,-12.95,-7,-3.8)
    upper=P(hull([(33.5,94.3),(33.5,99),(25,108),(11,108),(5,104)]),-17.55,-12.95)
    rib=B(4.9,33.5,-17.55,-15.52,79.30,85.70)
    post=cyl(20,60,3,-17.55,-12.95)
    panel=join(face,base,upper,*pair(guide),*pair(rib),*pair(post))
    panel=minus(panel,B(-6.85,6.85,-23,-16,9.6,33))
    for x,z in bolts:panel=minus(panel,cyl(x,z,1.71,-22,-12))
    # Raised, tapered facets and matching recessed air lines, in one material.
    facet=P([(8.55,40),(18,48.6),(28.65,52),(28.65,67),(22.8,71.5),(15.4,69.0),(8.55,61.4)],-21.18,-19.65)
    facet=minus(facet,cyl(20,60,4.8,-22,-19))
    facet=bevel(facet,.72,'<Y')
    panel=join(panel,*pair(facet))
    for x,z,u,v,r in [(4.6,72,24,83,1.25),(4.6,78.1,24,89.1,1.25),(4.6,84.2,15,90.1,1.25),(11,19,26.8,30,1.3),(11,26.4,26.8,37.4,1.3),(11,33.8,26.8,44.8,1.3),(12.5,2,17,5.3,1.1)]:
        panel=minus(panel,*pair(cutslot(x,z,u,v,r,-22,-19.03)))
    return panel
parts={}
def put(name,obj):
    obj=obj.clean()
    print(name,len(obj.Solids()),round(obj.Volume()),obj.isValid(),flush=True)
    assert len(obj.Solids())==1 and obj.isValid(),name
    obj=obj.Solids()[0]
    parts[name]=obj
    exporters.export(obj,str(out/'STEP'/(name+'.step')))
    assert cq.importers.importStep(str(out/'STEP'/(name+'.step'))).val().isValid()
    # Rotate for printing. Keep gear teeth and sliding edges in the XY plane.
    if name.startswith("Cradle"):pr=obj.rotate((0,0,0),(0,1,0),90)
    else:pr=obj.rotate((0,0,0),(1,0,0),-90 if name=='TestRack' else 90)
    bb=pr.BoundingBox()
    pr=pr.translate((-bb.xmin,-bb.ymin,-bb.zmin))
    exporters.export(pr,str(out/'STL'/(name+'.stl')),tolerance=.003 if name=="Gear" else .015,angularTolerance=.04 if name=="Gear" else .09,opt={'relative':False})
if __name__=='__main__':
    put('Gear',pinion())
    put('Lift',shuttle())
    put('JawR',wing())
    put('JawL',mirror(parts['JawR']))
    put('Cover',fascia())
    put('Cradle3',frame(3.45))
    put('Cradle45',frame(5.35))
    # Open jig uses the actual snap profile and one gear with the working centre spacing.
    seat=parts['Cover'].intersect(B(-15.5,15.5,-20.5,-12,-7,40))
    seat=join(seat,B(-10,15.5,-19.95,-17.35,39.5,69),B(9,34,-19.95,-17.35,46,74),cyl(20,60,3,-17.55,-12.95))
    put('TestSeat',minus(seat,cyl(20,60,1.71,-21,-12)))
    put('TestRack',parts['Lift'].intersect(B(-13,13,-23,-13,-4,68)))
    for key,travel in [('3',0),('45',0),('3',8)]:
        rr=parts['Gear'].rotate((20,0,60),(20,1,60),m.degrees(travel/R))
        shapes=[parts['Cradle'+key],parts['Cover'],rr,mirror(rr),parts['Lift'].translate((0,0,travel)),parts['JawR'].translate((travel,0,0)),parts['JawL'].translate((-travel,0,0))]
        path=str(out/('Assembly-'+key+('-Open' if travel else '')+'.step'))
        cq.Compound.makeCompound(shapes).exportStep(path)
        test=cq.importers.importStep(path).val()
        assert test.isValid() and len(test.Solids())==7
    for name in parts:
        assert parts[name].isValid()
    (out/'volume_mm3.json').write_text(json.dumps({k:q.Volume() for k,q in parts.items()},indent=2))
