"""Two short PETG print tests extracted from the actual upright frame STEP.
The entire test plate uses the same print settings as 04-Frame. No rescaling.
"""
from pathlib import Path
import csv,sys
import cadquery as cq
from kc_s603 import B
import trimesh
from plates import build

def make(root):
    d=root/'Checks'
    for name in ['STEP','STL']:(d/name).mkdir(parents=True,exist_ok=True)
    frame=cq.importers.importStep(str(root/'STEP'/'Frame.step')).val()
    rows=[]
    for name,window in [
        ('TestStop',B(-7,7,-18,17,-9,1.45)),
        ('TestTruss',B(29.65,49,-18,17,106.60,137.))]:
        q=frame.intersect(window).clean()
        assert q.isValid() and len(q.Solids())==1
        # Upright like the original Frame. Align the seat with the zero plane.
        q.exportStep(str(d/'STEP'/(name+'.step')))
        bb=q.BoundingBox()
        origin=(bb.xmin,bb.ymin,bb.zmin)
        s=q.translate(tuple(-u for u in origin))
        file=d/'STL'/(name+'.stl')
        s.exportStl(str(file),.012,.075,relative=False)
        m=trimesh.load_mesh(file)
        assert m.is_volume and m.body_count==1 and m.unique_faces().all()
        assert abs(m.volume/s.Volume()-1)<.001
        rows.append([name,*[round(v,4) for v in origin],*m.extents,round(m.volume,4)])
        print(rows[-1],flush=True)
    with (d/'Extraction.csv').open('w') as f:
        w=csv.writer(f);w.writerow('name origin_x origin_y origin_z width depth height stl_volume_mm3'.split())
        w.writerows(rows)
    build(d,{'Bridge':[('TestStop',0,0),('TestTruss',33,0)]},destination=d)

if __name__=='__main__':make(Path(sys.argv[1]))
