"""Read the Slic3r-style absolute E extrusion of the four specified 220 mm plates.
Use only with the matching 3MF transforms and exported PrusaSlicer profiles.
This script does not send anything to a printer.
"""
from pathlib import Path
import sys, math, csv, re
import numpy as np

def segments(path):
    x=y=z=e=0.;tag=''
    out=[]
    for l in path.open():
        if l.startswith(';TYPE:'):tag=l[6:].strip()
        if l.startswith(';Z:'):z=float(l[3:])
        if l.startswith('G92 E0'):e=0.
        if not l.startswith('G1 '):continue
        a,b,c=x,y,e
        for code in l[3:].split():
            if code.startswith(';'):break
            if code.startswith('X'):x=float(code[1:])
            elif code.startswith('Y'):y=float(code[1:])
            elif code.startswith('E'):e=float(code[1:])
        if e>c and (x!=a or y!=b):
            k=0 if tag=='Skirt/Brim' else (2 if tag.startswith('Support') else 1)
            out.append([z,a,b,x,y,k,e-c])
    return np.asarray(out)

def probe(arr,z,axis,pos,lo,hi):
    r=arr[np.abs(arr[:,0]-z)<.075]
    i=axis+1;j=2-axis
    s=r[(r[:,i]<pos)!=(r[:,i+2]<pos)]
    levels=s[:,j]+(pos-s[:,i])/(s[:,i+2]-s[:,i])*(s[:,j+2]-s[:,j])
    sub=s[(levels>=lo)&(levels<=hi)]
    return int(sum(sub[:,5]==1)),int(sum(sub[:,5]==2))

probes={
'01-Solid':[
 ('Reset','return strip',3.35,1,153.02,169.24,170.80),
 ('Soft','long spring',3.35,0,71.80,66.48,69.85),
 ('Keeper','tip',3.35,1,92.0,103.20,109.25)],
'02-Flat':[('Clip3','clip shank',12.8,0,155.2,129.49,133.21)],
'03-Drive':[
 ('Lift','upper limit strip',9.20,0,139.27,139.28,140.82),
 ('Cowl','pinion bearing wall',6.2,0,70.8,110.94,112.41)],
'04-Frame':[
 ('Frame','guide crown',47.15,0,144.25,99.21,101.23),
 ('Frame','guide strip',50.75,0,144.25,99.75,101.23),
 ('Frame','stop strip first bridge',2.45,1,111.15,108.0,112.0),
 ('Frame','stop strip',3.05,1,114.15,108.,112.),
 ('Frame','side chord',140.15,1,111.21,152.,158.),
 ('Frame','front chord',140.15,0,144.81,98.2,102.81),
 ('Frame','back chord',140.15,0,144.81,119.,123.80)]}

def save(root,name,cols,rows):
    with (root/(name+'.csv')).open('w') as f:
        w=csv.writer(f);w.writerow(cols.split());w.writerows(rows)

def inspect(root,source):
    rows=[];stats=[]
    for name,tests in probes.items():
        f=source/(name+'.gcode')
        text=f.read_text()
        def value(k):return re.search('^; '+re.escape(k)+' = (.*)$',text,re.M).group(1)
        assert value('filament_diameter')=='1.75' and value('use_relative_e_distances')=='0'
        a=segments(f)
        vol=[sum(a[a[:,5]==n,6])*math.pi*.875**2*.001 for n in range(3)]
        pts=a[:,1:5].reshape(-1,2);lo=pts.min(0);hi=pts.max(0)
        assert min(lo)>1 and max(hi)<219 and abs(float(value('filament used [cm3]'))-sum(vol))<.02
        stats.append([name,vol[2]>0,value('brim_width'),*np.round(vol,4),round(sum(vol),4),round(1.27*sum(vol),2),*np.round([*lo,*hi],4),value('estimated printing time (normal mode)')])
        for part,feature,z,i,p,b,c in tests:
            n,s=probe(a,z,i,p,b,c)
            print(name,part,feature,n,s,flush=True)
            assert n>=3 and s==0
            rows.append([name,part,feature,z,'XY'[i],p,b,c,n,s])
        if name=='04-Frame':
            # Restrict the test to the gap under the free span of the central stop leaf.
            sub=a[(a[:,0]>1.36)&(a[:,0]<2.29)&(a[:,5]==2)]
            assert not np.any((sub[:,[1,3]].min(1)<111.70)&(sub[:,[1,3]].max(1)>108.30)&(sub[:,[2,4]].min(1)<120.19)&(sub[:,[2,4]].max(1)>102.19))
    save(root,'PlateSlice','plate supports brim_width_mm brim_cm3 part_cm3 support_cm3 total_cm3 filament_g_at_1p27 xmin ymin xmax ymax duration',stats)
    save(root,'Paths','plate part feature layer_z plane at_xy from_mm to_mm model_paths support_paths',rows)

if __name__=='__main__':inspect(Path(sys.argv[1]),Path(sys.argv[2]))
