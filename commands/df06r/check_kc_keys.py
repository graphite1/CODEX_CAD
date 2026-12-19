"""KC-S603 B. Compare key clearance over the geared stroke and check the
side cut through both frame variants. Measurements in mm, per side.
Run after check_kc.py. Symmetric key envelopes model the worse of both sides.
"""
import csv,sys
from pathlib import Path
import cadquery as cq
from kc_s603 import jaw_offset,wing,ratio,PAD,B
from kc_s603_side import beam_vertices,FACE
from duraforce_mk6r import bend

bottom,top,projection=58.,137.,1.5 # assumed extended key envelope
p=Path(sys.argv[1])
def previous(deflection):
    # Inner edge of the earlier arm (same displacement law as the original CAD).
    return [(PAD+deflection,57.5)]+[
        (PAD+(40.5-PAD)*i/16 + deflection*bend(1-i/16),61.+31.5*i/16)
        for i in range(17)]+[(40.5,100.)]
def current(deflection):
    # Extract inner edge of the same polyline used in the B solid.
    vertices=beam_vertices(deflection)
    start=next(i for i,v in enumerate(vertices) if v[1]==47. and v[0]<39.5)
    return vertices[start:]+[(FACE,87.),(FACE,100.)]
def min_x(profile,z0,z1):
    xs=[x for x,z in profile if z0<=z<=z1]
    for (x,z),(u,v) in zip(profile,profile[1:]):
        if z==v: continue
        for h in (z0,z1):
            if min(z,v)<h<max(z,v):
                xs.append(x+(u-x)*(h-z)/(v-z))
    return min(xs,default=999.)
def volume(o):
    return sum(abs(v.Volume()) for v in o.Solids())
def read(k):
    return cq.importers.importStep(str(p/'STEP'/(k+'.step'))).val()
cases=[(77,77),(77,78.5),(80,78.5),(80,80),(80,80.5)]
travel=[float(r['lift_mm']) for r in csv.DictReader((p/'Travel.csv').open())]
assert len(travel)==663
data=[]
for arm,W in cases:
    tests=[]
    for t in travel:
        dx=jaw_offset(arm)+ratio*t
        d=max(0.,W/2-PAD-dx)
        profile=current(d)
        gap=min_x(profile,bottom+t,top+t)+dx-W/2
        old=min_x(previous(d),62+t,86+t)+dx-W/2
        arrow=min_x(profile,62+t,86+t)+dx-W/2
        tests.append([arm,W,t,round(d,5),round(old,5),round(arrow,5),round(gap,5),round(gap-projection,5)])
    print(arm,W,'minimum clearance from 1.5 mm key',min(tests,key=lambda r:r[-1]),flush=True)
    assert min(r[-1] for r in tests)>0.3
    data.extend(tests)
with (p/'ButtonTravel.csv').open('w') as f:
    w=csv.writer(f);w.writerow(['arm_set','width','stroke','pad_shift','old_side_gap_at_62_86','new_side_gap_at_62_86','new_side_gap_at_58_137','gap_after_1p5_key']);w.writerows(data)
# Check the expanded 3D button band and a straight passage for a cord exiting
# sideways. The cord itself, knots, twisting or sliding phone tilt are not modeled.
checks=[]
def row(part,arm,W,t,a):
    key=B(W/2,W/2+projection,-6,6,bottom+t,top+t)
    route=B(W/2,60,-4,4,10+t,21+t)
    v=volume(a.intersect(key))
    u=volume(a.intersect(route))
    print(part,arm,W,t,v,u,flush=True)
    assert v<1e-6 and u<1e-6
    checks.append([part,arm,W,t,round(v,7),round(u,7)])
for k in ('Frame3','Frame45'):
    a=read(k)
    # All sweeps occupy these two conservative bounding prisms.
    assert volume(a.intersect(B(38.5,42,-6,6,57.45,153)))<1e-6
    assert volume(a.intersect(B(38.5,60,-4,4,9.45,37)))<1e-6
    for t in [-.55,0.,16.]:row(k,'',77,t,a)
for arm,W in cases:
    for t in [-.55,0.,16.]:
        a=wing(arm,t,W).translate((t*ratio,0,0))
        row('Right',arm,W,t,a)
        zone=a.intersect(B(36,60,-6,6,bottom+t,top+t))
        gap=zone.BoundingBox().xmin-W/2-projection
        matched=next(r[-1] for r in data if r[:3]==[arm,W,t])
        assert abs(gap-matched)<.01,(gap,matched,arm,W,t)
with (p/'ButtonSolid.csv').open('w') as f:
    w=csv.writer(f);w.writerow(['part','arm_set','width','stroke','key_overlap_mm3','cord_path_overlap_mm3']);w.writerows(checks)
