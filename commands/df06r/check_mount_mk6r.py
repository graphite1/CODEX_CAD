"""Check holes, head clearance, and material under screw heads in assembly."""
from duraforce_mk6r import *
import csv
p=Path(sys.argv[1])
q={k:cq.importers.importStep(str(p/'STEP'/(k+'.step'))).val() for k in ['Cowl','Hatch','Frame3','Release','Rotor','Right','Lift']}
def vol(a,b):
    return sum(abs(s.Volume()) for s in a.intersect(b).Solids())
rows=[]
for x,z in bolts:
    top=q['Cowl'] if z>58 else q['Hatch']
    shank=cyl(x,z,1.50,-25.6,-9.6)
    head=cyl(x,z,2.85,-27.25,-25.6)
    tap=cyl(x,z,1.50,-25.60,-9.60)
    seat=cyl(x,z,2.85,-25.60,-25.55)
    seating=vol(top,seat)/(.05*m.pi*(2.85**2-1.70**2))
    thread=vol(q['Frame3'],tap)/(m.pi*(1.5**2-1.27**2))
    body=sum(vol(q[n],shank)+vol(q[n],head) for n in ('Hatch','Cowl'))
    print('x z, plastic in head or shank (mm^3), seat fraction, thread length (mm)',x,z,body,seating,thread,flush=True)
    rows.append([x,z,round(body,6),round(seating,4),round(thread,4)])
with (p/'Mount.csv').open('w') as f:
    w=csv.writer(f);w.writerow(['x_mm','z_mm','housing_overlap_mm3','seat_fraction','nominal_thread_mm']);w.writerows(rows)
assert all(body<1e-6 and seat>.97 and engaged>2.8 for x,z,body,seat,engaged in rows)
