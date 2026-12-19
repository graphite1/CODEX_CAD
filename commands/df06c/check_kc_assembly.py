"""Verify staged assembly access on a common approach axis, plus hatch seating."""
from duraforce_mk6r import *
from kc_s603 import frame
from pathlib import Path
import csv
p=Path(sys.argv[1])
q={k:cq.importers.importStep(str(p/'STEP'/(k+'.step'))).val() for k in ['Cowl','Hatch','Left','Right','Rotor','Frame3','Lift','Release']}
q['Frame3']=frame(3.45)
stroke=RI*m.pi/3
parts=get_pose(q,stroke,0,spring_shape(MAIN,stroke),spring_shape(RESET))
def may(a,b):
 b1,b2=a.BoundingBox(),b.BoundingBox()
 return all(getattr(b1,k+'max')>getattr(b2,k+'min') and getattr(b2,k+'max')>getattr(b1,k+'min') for k in 'xyz')
done=['Cowl']
rows=[]
def place(k,others,offsets):
    for dy in offsets:
        a=parts[k].translate((0,dy,0))
        for j in others:
            b=parts[j]
            if not may(a,b):continue
            vol=sum(abs(x.Volume()) for x in a.intersect(b).Solids())
            if vol>1e-5:print('overlap',k,j,dy,vol,flush=True)
            rows.append([k,j,dy,round(vol,7)])
    print('done',k,flush=True)
for k in ['Release','Reset','Right','Left','R','L','Lift','Frame']:
    ds=[38,30,24,20,16,12,10,8,6,4,3,2,1.5,1,.5,0] if k=='Frame' else [14,10,8,6,4,2,1,.5,0]
    place(k,done,ds)
    done.append(k)
# Power spring seats and the cover closes from the other side.
place('Power',done,[-10,-5,-3,-2,-1,-.5,0])
place('Hatch',done+['Power'],[-8,-4,-2,-1,-.5,0])
with (p/'AssemblyPath.csv').open('w') as fp:
    w=csv.writer(fp)
    w.writerow(['added','stationary','remaining_offset_Y_mm','intersection_mm3'])
    w.writerows(rows)
assert all(v<1e-5 for a,b,x,v in rows)
