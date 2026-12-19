"""Optional. Verify the four replacement parts for the older KC-S603 D frame.
Run with the E and D output directories in this order. No D parts are re-meshed.
"""
from pathlib import Path
import sys,csv
import cadquery as cq
from kc_s603 import pose,base
root,previous=map(Path,sys.argv[1:3])
def read(p):return cq.importers.importStep(str(p)).val()
def q(n):return read(root/'STEP'/(n+'.step'))
h=read(previous/'STEP/Hatch.step')
parts={k:q(k) for k in ('Lift','Release','Keeper','Left','Right','Rotor','Clip3')}
parts.update(Cowl=q('Cowl-D'),Hatch=h)
rows=[]
for t,press in [(0.,0.),(4.,4.),(16.,0.)]:
    legacy=read(previous/('Assembly-3'+('-Open' if t==16 else '')+'.step'))
    body=max(legacy.Solids(),key=lambda g:g.Volume())
    assert body.BoundingBox().zlen>139
    parts['Frame3']=body
    assembly=pose(parts,t,push=press)
    del assembly['Clip']
    names=list(assembly)
    for i,k in enumerate(names):
        for j in names[:i]:
            if not {j,k}.intersection({'Lift','Cowl','KeeperR','KeeperL'}):continue
            vol=sum(abs(g.Volume()) for g in assembly[k].intersect(assembly[j]).Solids())
            assert vol<1e-5,(k,j,t,vol)
            rows.append([t,press,k,j,round(vol,8)])
    print('D retrofit',t,len(rows),flush=True)
with (root/'Upgrade.csv').open('w') as f:
    w=csv.writer(f);w.writerow('lift_mm button_mm part counterpart overlap_mm3'.split());w.writerows(rows)
