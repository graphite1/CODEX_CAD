"""Selected sections through print meshes. Not an estimate of ultimate strength.
Usage: python CAD/check_wall_mk6r.py rebuild
The optional second directory argument points to the original DF06 folder.
"""
from pathlib import Path
import numpy as np,trimesh,sys,csv
p=Path(sys.argv[1])
def spans(mesh,point,axis):
    # Barycentric ray intersection on each triangle after projection along one axis.
    xyz=mesh.triangles
    axis='XYZ'.index(axis)
    uv=[i for i in range(3) if i!=axis]
    a,b,c=np.transpose(xyz[:,: ,uv],(1,0,2))
    det=lambda x,y:x[:,0]*y[:,1]-x[:,1]*y[:,0]
    v,w,t=b-a,c-a,np.array(point)[uv]-a
    f=det(v,w)
    good=abs(f)>1e-11
    f[~good]=1
    u=det(t,w)/f
    v1=det(v,t)/f
    good&=(u>=-1e-8)&(v1>=-1e-8)&(u+v1<=1.00000001)
    x=xyz[:,:,axis]
    hits=np.unique(np.round(((1-u-v1)*x[:,0]+u*x[:,1]+v1*x[:,2])[good],5))
    assert len(hits)%2==0, (hits,point)
    return hits.reshape(-1,2)
def inspect(root,old=False):
    frame=[-43.5,-17,-8]
    mins={'Frame3':frame,'Frame45':frame,'Cowl':[-37.7,-26.65,-8],'Hatch':[-37.7,-26.77,-8],
          'Rotor':[5.7,-22.55,58.25],'Lift':[-27.5,-22.55,-4.1 if old else -3.8],
          'Right':[4.6 if old else 7.30,-24.9,34.35 if old else 33.75],
          'Left':[-44.5,-24.9,34.35 if old else 33.75],'Release':[-11.45,-22.55,105.45]}
    out={}
    for name,minimum in mins.items():
        g=trimesh.load_mesh(root/'STL'/(name+'.stl'))
        if name.startswith('Frame'):a,vec=-1,[0,1,0]
        else:a,vec=(1 if name in ('Hatch','Rotor','Release') else -1),[1,0,0]
        g.apply_transform(trimesh.transformations.rotation_matrix(a*np.pi/2,vec))
        g.apply_translation(np.asarray(minimum)-g.bounds[0])
        out[name]=g
    rows=[]
    def pick(name,feature,axis,point,target):
        h=spans(out[name],point,axis)
        i='XYZ'.index(axis)
        a,b=next((a,b) for a,b in h if a<point[i]<b)
        rows.append([root.name,name,feature,axis,*point,a,b,round(b-a,4)])
        assert abs(b-a-target)<.04,(name,feature,h,target)
    for name,sgn in [('Right',1),('Left',-1)]:
        pick(name,'cam floor','Z',(22.1*sgn,-13.32,35.31),1.51 if old else 2.11)
        pick(name,'wall at rail window','Y',(30.2*sgn,-14.7,38.22),1.30 if old else 3.60)
        if old:
            pick(name,'lower lip','Z',(30.2*sgn,-12.25,35.45),.15)
            pick(name,'upper lip','Z',(30.2*sgn,-12.25,41.65),.28)
        pick(name,'back of upper guide','Y',(27.2*sgn,-18.6,95.1),2.47)
    for k in ('Frame3','Frame45'):
        pick(k,'clip shank','Y',(1.31,17.1 if k=='Frame3' else 18.2,87.4),3.15)
        if not old:
            pick(k,'rail flexure','Y',(34.37,-10.8,36.41),1.32)
            pick(k,'stop flexure','Z',(.31,5.21,-5.13),1.36)
    pick('Lift','central shoe','Z',(.21,1.02,-.84),1.54 if old else 3.8)
    pick('Lift','upper buffer','Z',(11.15,-20.44,40.0),1.39)
    pick('Cowl','annular post','X',(23.72,-18.5,74.003),1.30)
    pick('Hatch','upper screw edge','Z',(26.4,-24.2,57.68),.98 if old else 2.23)
    pick('Hatch','spring slot floor','Y',(.15,-25.24,36.01),1.29 if old else 2.05)
    pick('Release','latch bridge','Y',(.11,-21.5,112.11),5.37)
    if not old:pick('Rotor','index recess floor','Y',(32.0,-15.83,74.02),2.85)
    return rows
rows=(inspect(Path(sys.argv[2]),True) if len(sys.argv)>2 else [])+inspect(p)
with (p/'Sections.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['version','part','feature','direction','x','y','z','from_mm','to_mm','wall_mm']);w.writerows(rows)
print('Sampled sections',len(rows))
