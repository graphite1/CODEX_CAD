"""DF-06R / KC-S603 B, button clearance. Estimated 162 x 80 x 13-14 mm. Dimensions in mm.
Run: python kc_s603.py OUTPUT. Uses the earlier DF06R drive and cover parts.
"""
from pathlib import Path
import json,sys
import cadquery as cq
import duraforce_mk6r as base
from duraforce_mk6r import (B,S,join,minus,pair,mirror,check,for_print,spring_shape,
                           PRELOAD,MAIN,RESET,ratio,PAD,RI)

from kc_s603_side import phone_side,cord_cut

WIDTH=80.
HEIGHT=162.
DEPTH=14.0
PASS=15.50
LOWER=82.4
SETS={'80':80.,'77':77.}

def jaw_offset(w):
    # Narrow alternative has 1.00 mm nominal interference per side at 77 mm.
    return .34 if w==77 else (w-77.)/2

def wing(w=WIDTH,travel=0.,loaded_width=None):
    shift=jaw_offset(w)
    flex=0. if loaded_width is None else max(0.,loaded_width/2-PAD-shift-travel*ratio)
    return base.wing(shift,flex,phone_side)

def frame(gap,crush=PRELOAD,travel=0.):
    q=base.frame(gap,crush,travel,(LOWER-81.)/2,cord_cut())
    # The front pads straddle the opening of the recessed guide bridge.
    # The rear runners stop below the camera region. Gliding lead-ins at both ends.
    def runner(x0,x1,lo,hi,front):
        flat=(-1 if front else 1)*PASS/2
        root=-9.42 if front else 9.62
        s=S([(root,lo),(flat,lo+3.5),(flat,hi-4.0),(root,hi)],x0,x1)
        edges=[e for e in s.Edges() if abs(e.Center().y-flat)<1e-5]
        return s.Solids()[0].fillet(.65,edges)
    rails=[runner(32.5,36.62,-1.2,25.5,True),runner(32.5,36.62,57.4,111.8,True),
           runner(29.35,33.6,-1.2,107.8,False)]
    return join(q,*[r for bar in rails for r in pair(bar)])

def pose(parts,t,push=0.,key='3',w=WIDTH,loaded_width=None):
    q=base.get_pose(parts,t,push,spring_shape(MAIN,t),spring_shape(RESET,push),key,frame)
    if loaded_width is not None or w!=WIDTH:
        arm=wing(w,t,loaded_width).translate((ratio*t,0,0))
        q.update(Right=arm,Left=mirror(arm))
    return q

def gauge():
    # Opposite fork openings 80.5 and 78.5, 15.0 at the right end. Smooth contact edges.
    plate=B(-44.8,44.8,-23,23,0,3.4)
    q=minus(plate,B(-40.25,40.25,4.5,24,-1,5),B(-39.25,39.25,-24,-4.5,-1,5))
    q=join(q,B(44.2,62.8,-11.8,-7.50,0,3.4),B(44.2,62.8,7.50,11.8,0,3.4))
    edges=[e for e in q.Edges() if abs(e.Length()-3.4)<1e-5 and
           (abs(e.Center().y)>22.9 or e.Center().x>61)]
    q=q.Solids()[0].fillet(.80,edges)
    q=cq.Workplane(obj=q).edges('>Z or <Z').chamfer(.32).val()
    def label(text,x,y,angle=0):
        t=cq.Workplane('XY').text(text,4.25,1.,font='DejaVu Sans',kind='bold',combine=True).val()
        return t.rotate((0,0,0),(0,0,1),angle).translate((x,y,2.70))
    top=cq.Workplane('XY',origin=(0,0,2.7)).polyline([(-23.,.4),(-19.,.4),(-21.,3.)]).close().extrude(1.).val()
    marks=[label('80.5',-12.,0),label('78.5',12.,0),label('15',42.,0,90),top,top.rotate((0,0,0),(0,0,1),180)]
    return minus(q,*marks)

def save_part(out,k,part):
    s=check(k,part.clean())
    step=str(out/'STEP'/(k+'.step'))
    s.exportStep(step)
    t=cq.importers.importStep(step).val()
    assert t.isValid() and len(t.Solids())==1 and abs(t.Volume()/s.Volume()-1)<.0001
    mesh=s if k=='Fit-Key' else for_print(k,s)
    if k=='Fit-Key':
        b=mesh.BoundingBox()
        mesh=mesh.translate((-b.xmin,-b.ymin,-b.zmin))
    mesh.exportStl(str(out/'STL'/(k+'.stl')),.012,.075,relative=False)
    return s.Volume()

def build(out):
    out=Path(out)
    for folder in ['STL','STEP']:(out/folder).mkdir(parents=True,exist_ok=True)
    if not (out/'volume_mm3.json').exists():base.build(out)
    dims=json.loads((out/'volume_mm3.json').read_text())
    for w in (80.,77.):
        arm=wing(w)
        ext='' if w==80. else '-77'
        for k,o in [('Right',arm),('Left',mirror(arm))]:
            dims[k+ext]=save_part(out,k+ext,o)
    for k,g in [('Frame3',3.45),('Frame45',5.35)]:dims[k]=save_part(out,k,frame(g,0))
    dims['Fit-Key']=save_part(out,'Fit-Key',gauge())
    (out/'volume_mm3.json').write_text(json.dumps(dims,indent=2))
    solids={k:cq.importers.importStep(str(out/'STEP'/(k+'.step'))).val() for k in
           ['Cowl','Hatch','Lift','Right','Left','Rotor','Release']}
    solids.update(Frame3=frame(3.45),Frame45=frame(5.35))
    for t,key in [(0,'3'),(0,'45'),(16,'3')]:
        o=pose(solids,t,key=key)
        path=out/('Assembly-'+key+('-Open' if t else '')+'.step')
        cq.Compound.makeCompound(list(o.values())).exportStep(str(path))
        test=cq.importers.importStep(str(path)).val()
        assert len(test.Solids())==11 and test.isValid()
        print('Verified',path.name,flush=True)
if __name__=='__main__':build(sys.argv[1])
