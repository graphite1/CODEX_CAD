"""Audit two specific lost-motion paths used in the DF05 review. Not tolerance bounds.
python check_play_mk6r.py DF06R-build
"""
from duraforce_mk6r import *
import csv
p=Path(sys.argv[1])
def overlap(a,b):
    aa=a.BoundingBox()
    bb=b.BoundingBox()
    for k in 'xyz':
        if getattr(aa,k+'max')<=getattr(bb,k+'min') or getattr(bb,k+'max')<=getattr(aa,k+'min'):return 0
    return sum(abs(s.Volume()) for s in a.intersect(b).Solids())
def csvfile(name,fields,rows):
    with (p/name).open('w',newline='') as f:
        w=csv.writer(f);w.writerow(fields);w.writerows(rows)
def screws():
    return [o for x,z in bolts for o in (cyl(x,z,2.85,-27.25,-25.6),cyl(x,z,1.5,-25.6,-9.6))]
def detect(obj,stat):
    for code,b in stat.items():
        v=overlap(obj,b)
        if v>1e-6:return code,v
    return 'clear',0
# Omit the small elastic preload leaf on purpose to test hard stops only.
# Use the same lower edge point as DF05, even though the arm now extends lower.
def chassis(opened):
    k='-Open' if opened else ''
    solids=cq.importers.importStep(str(p/('Assembly-3'+k+'.step'))).val().Solids()
    assert len(solids)==11 and abs(solids[6].Center().x)>20 and abs(solids[4].Volume()-3323.0)<4
    return dict(zip(['Frame','Cowl','Hatch','Lift','Pinion','OtherGear','Right','Left','Release','Power','Reset'],solids))
def fore_aft():
    stat=chassis(True)
    stat.pop('Right')
    stat['Frame']=frame(3.45,None)
    stat.update({'screw'+str(i):s for i,s in enumerate(screws())})
    a=wing().translate((ratio*16,0,0))
    assert a.distance(cq.Vertex.makeVertex(42.5+ratio*16,-6,42.5))<1e-6
    rows=[]
    def dy(t,y,z):return (y+20)*(m.cos(m.radians(t))-1)-(z-94)*m.sin(m.radians(t))
    for j in sorted(set(list(range(-130,201,10))+[-2,2,35,37,38,39,41,42,43,45])):
        ang=j/100
        arm=a.rotate((0,-20,94),(1,-20,94),ang)
        code,volume=detect(arm,stat)
        rows.append([ang,dy(ang,-6,42.5),dy(ang,0,59),code,volume])
        print('pitch',*rows[-1],flush=True)
    csvfile('Pitch.csv',['angle_deg','edge_dY_mm','contact_dY_mm','solid','volume_mm3'],rows)
    ok=[r[1] for r in rows if not r[-1]]
    print('sampled travel',max(ok)-min(ok),flush=True)
def grip():
    stat=chassis(False)
    stat.update({'screw'+str(i):s for i,s in enumerate(screws())})
    stat['Frame']=frame(3.45,None)
    rotor=stat.pop('Pinion')
    for k in ('Right','Left','OtherGear'):stat.pop(k)
    arm=wing()
    rows=[]
    for t in [0,.10,.15,.19,.20,.21,.22,.23,.24,.25,.5,.75,1]:
        a=arm.rotate((21.45,0,82.6),(21.45,1,82.6),-.88*t).translate((.52*t,0,0))
        g=rotor.rotate((21.45,0,74),(21.45,1,74),1.2*t).translate((.20*t,0,-.11*t))
        code,v=detect(a,{'Lift':stat['Lift'],**stat,'Gear':g})
        if not v:
            moving=[g,mirror(a),mirror(g)]
            for i,o in enumerate(moving):
                code,v=detect(o,{'arm':a,**stat,**{'other'+str(j):u for j,u in enumerate(moving[:i])}})
                if v:break
        x=a.intersect(B(23,61,-8,8,55,65)).BoundingBox().xmin
        rows.append([t,.20*t,-.11*t,1.2*t,.52*t,-.88*t,x,38.5-x if not v else '',code,v])
        print('grip',*rows[-1],flush=True)
    csvfile('Grip.csv',['fraction','gear_x','gear_z','gear_deg','arm_x','arm_deg','pad_x','pad_compression_mm','solid','overlap_mm3'],rows)
if __name__=='__main__':
    op=sys.argv[2] if len(sys.argv)>2 else 'all'
    if op!='pitch':grip()
    if op!='grip':fore_aft()
