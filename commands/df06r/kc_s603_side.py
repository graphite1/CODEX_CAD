"""Side key relief for KC-S603 rev B. Datum z=0 at the seated phone bottom.
All x values here precede the arm's width offset and the rack translation.
"""
import cadquery as cq
from duraforce_mk6r import PAD,B,S,P,join,minus,bevel,roundedge,bend

CONTACT_LOW=47.0
CONTACT_HIGH=51.0
ROOT=87.
FACE=41.30
SIDE=44.5

def flex_fraction(z):
    return bend((ROOT-z)/(ROOT-CONTACT_HIGH))

def beam_vertices(loaded=0.):
    # Constant contact land with a sloping run-out. The neck backs away
    # before the nearest volume key. Sample the deformed edges for clearance.
    p=[(FACE,ROOT),(SIDE,ROOT),(43.02,57.5),(40.32,50.5),
       (40.32,47.),(41.15,44.5),(38.88,44.5),
       (PAD,CONTACT_LOW),(PAD,CONTACT_HIGH),(40.,58.)]
    if not loaded:return p
    def samples(a,b):
        n=max(1,int(abs(a[1]-b[1])/.95)) if a[1]>CONTACT_HIGH or b[1]>CONTACT_HIGH else 1
        for i in range(n):
            x=a[0]+(b[0]-a[0])*i/n
            z=a[1]+(b[1]-a[1])*i/n
            yield x+loaded*flex_fraction(z),z
    return [v for a,b in zip(p,p[1:]+p[:1]) for v in samples(a,b)]

def phone_side(loaded):
    # Bottom bridge ties front to rear. Rounded ends prevent sharp slit tips.
    shell=S([(-21,55),(-12,42.5),(-8,38.5),(7.5,38.5),(11.8,47.5),
             (11.8,89),(5,100),(-17,100),(-21,96)],40.5,SIDE)
    shell=bevel(shell,1.25,'>X')
    window=roundedge(B(38.5,46,-8.35,8.35,42.2,ROOT),1.2,'|X and <Z')
    shell=minus(shell,window,B(38.5,FACE,-8.35,8.35,ROOT-.25,103))
    beam=roundedge(P(beam_vertices(loaded),-6.65,6.65),.78,'|Y and <Z')
    # Continuous radius at both ends of the slots in the flexure root.
    cuts=[cq.Solid.makeCylinder(.85,8,(38,sign*7.50,ROOT),(1,0,0)) for sign in (-1,1)]
    return minus(shell,*cuts),minus(beam,*cuts)

def cord_cut():
    # Open entry for a cord attached near the phone bottom. A 5 mm radius
    # ties the two cheeks together. The central opening flares at the top.
    return (cq.Workplane('YZ',origin=(38,0,0)).moveTo(-7.2,40).lineTo(-7.2,32)
            .lineTo(-5,25).lineTo(-5,10).threePointArc((0,5),(5,10))
            .lineTo(5,25).lineTo(7.2,32).lineTo(7.2,40).close().extrude(9).val())
