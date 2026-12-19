"""Kinematics, clearance and an isolated beam estimate (see ArmTest.csv for the flexible shell). Requires check_kc.py.
The handset enters top end first. Side buttons are conservative bounds."""
import sys,csv,math
from pathlib import Path
import numpy as np
import cadquery as cq
from kc_s603 import B,base,ratio,wing,dummy,PAD
from kc_s603_side import beam_vertices,ROOTS,FACE
p=Path(sys.argv[1])
travel=[float(r['lift_mm']) for r in csv.DictReader((p/'Travel.csv').open())]
assert len(travel)==663
def out(name,cols,rows):
    with (p/name).open('w') as f:
        w=csv.writer(f);w.writerow(cols.split());w.writerows(rows)
def at(pts,h):
    return [x+(q-x)*(h-z)/(r-z) for (x,z),(q,r) in zip(pts,pts[1:]+pts[:1]) if min(z,r)<=h<=max(z,r) and z!=r]
def minx(pts,lo,hi):
    return min([FACE]+[x for x,z in pts if lo<=z<=hi]+at(pts,lo)+at(pts,hi))
def stiffness(mode):
    # Castigliano compliance: tapered rectangular cantilever from the
    # nominal root, 1.7 GPa. Bending only, no shell or phone compliance.
    p0=beam_vertices(0.,mode)
    h=np.linspace(ROOTS[mode],113.,401)
    moments=[]
    for z in h:
        v=at(p0,z);thickness=max(v)-min(v)
        b=13.3-2*min(1.,max(0.,(z-99)/7))
        moments.append(b*thickness**3/12)
    return 1/np.trapezoid((113-h)**2/(1700*np.array(moments)),h)
rows=[];grip=[]
for mode in ('Soft','Firm'):
    k=stiffness(mode)
    for width in (75.,76.,77.):
        m=[]
        for t in travel:
            shift=1.5+t*ratio
            delta=max(0.,width/2-PAD-shift)
            pts=beam_vertices(delta,mode)
            blue=minx(pts,25+t,56+t)+shift-41.50
            side=minx(pts,62+t,103+t)+shift-width/2-1.50
            m.append(min(blue,side))
            rows.append([mode,width,t,round(delta,5),round(blue,5),round(side,5)])
        d=round(width/2-PAD-1.5,6)
        r=[mode,width,round(k,4),d,round(k*d,4),round(2*k*d*ratio,4),round(d/ratio,4),round(min(m),4)]
        print(r,flush=True);grip.append(r)
        assert min(m)>.3
out('Grip-Beam.csv','jaw waist_mm stiffness_N_per_mm deflection_mm normal_N_per_side ideal_assistance_N lift_to_clear_mm min_arm_to_key_mm',grip)
out('ButtonTravel.csv','jaw waist_mm lift_mm deflection_mm gap_blue_mm gap_buttons_mm',rows)
def vol(a,b):return sum(abs(v.Volume()) for v in a.intersect(b).Solids())
def read(name):return cq.importers.importStep(str(p/'STEP'/(name+'.step'))).val()
# Independent solid checks of the fixed bridges, including passage of the
# largest bumper while inserting, and the blue keys at full opening.
checks=[]
def check(part,a,test,b):
    v=vol(a,b)
    print(part,test,round(v,5),flush=True)
    checks.append([part,test,round(v,7)])
    assert v<1e-5
for k in ('Frame3','Frame45','Frame3-13','Frame45-13'):
    q=read(k)
    thick=13. if k.endswith('13') else 14.
    check(k,q,'insertion_bumpers',B(-40.25,40.25,-thick/2,thick/2,-.55,280))
    check(k,q,'insertion_keys',B(-41.5,41.5,-6.,6.,24.45,280.))
    check(k,q,'seated',dummy(77.,thick))
# Approximate a 20 mm diameter thumb at the centre of the button, with
# the button held in its most inward position over the entire travel.
thumb=cq.Solid.makeSphere(10.,(50.35,-17.85,112.1),angleDegrees1=-90,angleDegrees2=90)
for k in ('Frame3','Cowl'):check(k,read(k),'thumb',thumb)
for mode in ('Firm','Soft'):
    for t in (0.,8.,16.):
        a=wing(mode,t,76).translate((ratio*t,0,0))
        check(mode,a,'thumb_'+str(t),thumb)
        if t==16.:
            check(mode,a,'insertion',B(-40.25,40.25,-7,7,16,280))
            check(mode,a,'all_keys',B(-41.5,41.5,-6,6,41,280))
out('ButtonSolid.csv','part test intersection_mm3',checks)
