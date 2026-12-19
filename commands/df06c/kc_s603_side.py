"""Rev C. Phone goes head first. Z is measured up from its camera end."""
import cadquery as cq
from duraforce_mk6r import B,S,P,join,minus,bevel,roundedge,bend,xy

CONTACT_LOW,CONTACT_HIGH=111.,115.
PAD=35.16   # local x before the common 1.5 mm rack offset
ROOTS={'Firm':77.5,'Soft':74.}
FACE=41.30
SIDE=44.5
def beam_vertices(loaded=0.,kind='Firm'):
    root=ROOTS[kind]
    p=[(FACE,root),(SIDE,root),(43.00,105.6),(39.38,111.45),
       (39.38,114.45),(40.1,117.6),(37.60,117.6),
       (PAD,CONTACT_HIGH),(PAD,CONTACT_LOW),(39.98,105.0)]
    if not loaded:return p
    def move(x,z):
        return x+loaded*bend((z-root)/(CONTACT_LOW-root)),z
    def edge(a,b):
        n=max(1,round(abs(a[1]-b[1])/.95)) if min(a[1],b[1])<CONTACT_LOW else 1
        for i in range(n):
            yield move(a[0]+(b[0]-a[0])*i/n,a[1]+(b[1]-a[1])*i/n)
    return [v for a,b in zip(p,p[1:]+p[:1]) for v in edge(a,b)]

def phone_side(loaded,kind='Firm'):
    root=ROOTS[kind]
    shell=S([(-21,55),(-12,42.5),(0,42.5),(11.8,54),(11.8,89),(5,100),
             (-17,100),(-21,96)],FACE,SIDE)
    shell=bevel(shell,1.1,'>X')
    shell=minus(shell,B(38,47,-8.35,8.35,root,103))
    beam=P(beam_vertices(loaded,kind),-6.65,6.65)
    beam=roundedge(beam,.78,'|Y and >Z')
    taper=S([(-6.65,root-1),(6.65,root-1),(6.65,99),(5.65,106),
             (5.65,120),(-5.65,120),(-5.65,106),(-6.65,99)],32,48)
    beam=beam.intersect(taper).clean()
    cuts=[cq.Solid.makeCylinder(.85,9,(38,sign*7.50,root),(1,0,0)) for sign in (-1,1)]
    return minus(shell,*cuts),minus(beam,*cuts)

def shoulder():
    # A fixed return at the upper rim, outside the travel of both moving arms.
    path=[(24.,-12.75),(41.1,-12.75),(47.25,-6.60),(47.25,8.25),(43.,12.5),
          (21.,12.5),(21.,9.35),(41.10,9.35),(43.50,6.95),(43.50,-6.15),
          (40.50,-9.15),(24.,-9.15)]
    b=xy(path,119.6,124.8)
    edges=[e for e in b.Edges() if e.Center().x>37 and abs(e.Length()-5.2)<1e-6]
    b=b.Solids()[0].fillet(1.35,edges)
    return b
