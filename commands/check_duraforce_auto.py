"""Run after duraforce_auto.py. Usage: python check_duraforce_auto.py DF04-build
Requires numpy, trimesh and shapely 2.x. Measured on delivered STL coordinates.
"""
import math,csv,json,sys
from pathlib import Path
import numpy as np,trimesh,shapely as s
from shapely.affinity import translate,rotate
p=Path(sys.argv[1]) if len(sys.argv)>1 else Path('DF04-build')
vol=json.loads((p/'volume_mm3.json').read_text())
parts={}
report={}
for k,v in vol.items():
    m=trimesh.load_mesh(p/'STL'/(k+'.stl'))
    err=m.volume/v-1
    assert m.is_volume and m.is_watertight and m.is_winding_consistent and m.body_count==1 and m.unique_faces().all() and abs(err)<.001,k
    report[k]=dict(volume_mm3=v,faces=len(m.faces),relative_volume_error=err,watertight=True,single_body=True)
    if k in ['Gear','Lift','JawR']:
        m.apply_transform(trimesh.transformations.rotation_matrix(-math.pi/2,[1,0,0]))
        # Restore original design datums for section analysis.
        if k=='Lift':m.apply_translation([-27.5,-22.15,-3.8]-m.bounds[0])
        if k=='Gear':m.apply_translation([20,-15.15,60]-m.bounds.mean(axis=0))
        if k=='JawR':m.apply_translation([6,-18.9,47]-m.bounds[0])
        sections=trimesh.intersections.mesh_plane(m,(0,1,0),(0,-14.26,0))[:,:,[0,2]].round(5)
        parts[k]=max(s.get_parts(s.polygonize(s.linestrings(sections))),key=lambda g:g.area)
        assert parts[k].area>270
        print(k,parts[k].bounds)
out=[]
for t in np.linspace(0,8,321):
    g=rotate(parts['Gear'],-t/12,origin=(20,60),use_radians=True)
    l=translate(parts['Lift'],yoff=t)
    j=translate(parts['JawR'],xoff=t)
    out.append([t,g.distance(l),g.distance(j),j.distance(l),g.intersection(l).area,g.intersection(j).area])
assert np.max(out,0)[4:].max()==0 and np.min(out,0)[1:4].min()>.1
with (p/'Travel.csv').open('w') as f:
    w=csv.writer(f)
    w.writerow(['lift_mm','gear_lift_gap_mm','gear_jaw_gap_mm','jaw_lift_gap_mm','gear_lift_intersection_mm2','gear_jaw_intersection_mm2'])
    w.writerows(out)
print(np.min(out,0),np.max(out,0))
(p/'Parts.json').write_text(json.dumps(report,indent=2))
