"""Sensitivity to handset weight, spring relaxation, and unknown friction.
All forces are in newtons. The result is quasi-static, not a rated load.
Inputs are Springs.csv, ArmTest.csv and Slice.csv from the corresponding revision.
"""
import csv,sys
from pathlib import Path
def study(p):
    def read(name):
        with (p/(name+'.csv')).open() as f:return list(csv.DictReader(f))
    springs=read('Springs')
    def force(name,stroke):
        return float(next(r['axial_N'] for r in springs
                          if r['part']==name and float(r['lift_or_push_mm'])==stroke))
    k=next(r for r in read('Slice') if r['name']=='Lift')
    mass=(float(k['filament_cm3'])-float(k['support_cm3']))*1.27
    rows=[];buttons=[]
    for kind in ['Soft','Power']:
        for m in (250,275,300):
            weight=(mass+m)*.00980665
            for residual in [1,.85,.70]:
                ideal=force(kind,16)*residual
                rows.append((kind,m,mass,residual,ideal,weight,ideal-weight))
            for arm in ('Soft','D'):
                for r in read('ArmTest'):
                    if r['model']!=arm:continue
                    width=int(r['width_mm'])
                    arm_load=2*float(r['force_side_N'])*8/14
                    gate=max(0,force(kind,0)+arm_load-weight)
                    for mu in [.2,.35,.5]:
                        buttons.append((kind,m,arm,width,mu,gate,force('Reset',4),
                                        force('Reset',4)+mu*gate))
    def output(name,keys,data):
        with (p/(name+'.csv')).open('w') as f:
            w=csv.writer(f);w.writerow(keys.split())
            for r in data:w.writerow([round(v,5) if isinstance(v,float) else v for v in r])
    output('Ejection','spring phone_g lift_g residual_fraction spring_N moving_weight_N open_excess_before_drag_N',rows)
    # Conservative overlap of the maximum reset spring force and static friction.
    # Real engagement ends before the button reaches 4 mm. No thumb/side drag.
    output('ButtonForce','spring phone_g arm width_mm mu_gate gate_N reset_at_4mm_N upper_estimate_for_gate_and_spring_N',buttons)

if __name__=='__main__':study(Path(sys.argv[1]))
