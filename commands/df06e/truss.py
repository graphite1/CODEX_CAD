"""Upper truss. Two buttresses carry each side of the bridge from below.
Coordinates are mm. The arm tops out at Z=117.60, the first bridge is at 119.60.
"""
from duraforce_mk6r import P,S,xy,join,minus,pair,roundedge,B
LOW,HIGH=119.60,134.30
def triangle_xz(points, y0, y1, r=.95):
    return roundedge(P(points,y0,y1),r,'|Y')

def shoulder():
    # Bridge the short direction from the uprights, flare outward above.
    path=[(23.5,-12.75),(40.75,-12.75),(46.24,-9.81),(46.24,9.56),
          (43.3,12.5),(20.,12.5),(20.,9.35),(27.,9.35),(29.,8.5),
          (41.55,8.5),(42.38,7.67),(42.38,-7.67),(41.55,-8.50),
          (29.,-8.50),(27.,-9.15),(23.5,-9.15)]
    cap=xy(path,LOW,HIGH)
    edges=[e for e in cap.Edges() if e.Center().x>38 and abs(e.Length()-(HIGH-LOW))<1e-5]
    cap=cap.Solids()[0].fillet(.87,edges)
    cap=minus(cap,P([(10,125),(21,125),(30.8,HIGH),(30.8,140),(10,140)],-16,14))
    # Front strut rises clear of the button and does not enter the moving jaw.
    front=P([(29.0,100.75),(37.70,100.75),(40.28,104.08),(40.28,113.34),
              (46.24,119.55),(46.24,121.30),(29.0,121.30)],-12.75,-8.50)
    back=P([(29.0,97.9),(33.95,97.9),(46.24,117.80),(46.24,121.30),(29.0,121.30)],8.5,12.50)
    bevel1=xy([(40.75,-12.75),(46.24,-9.81),(49,-9.81),(49,-15),(40.75,-15)],112,135)
    bevel2=xy([(43.3,12.5),(46.24,9.56),(49,9.56),(49,15),(43.3,15)],112,135)
    slot=triangle_xz([(33.05,104.35),(33.05,116.55),(40.56,116.55)],7.8,13.6,1.06)
    # Leave a short 0.88 mm bridge at the crown. Both rising chords start on the rails.
    arch=S([(-9.92,118.32),(-.44,127.70),(.44,127.70),
            (9.92,118.32)],40.0,49.)
    arch=roundedge(arch,.74,'|X')
    middle=roundedge(S([(8.12,124.14),(8.12,130.65),(1.92,130.65)],41.,49.),1.06,'|X')
    middle=middle.fuse(middle.mirror('XZ'))
    # Small ridge stiffens the existing rear rail, outside the 28 mm clip.
    ridge=S([(12.1,79.50),(14.57,84.05),(14.57,115.40),(12.10,119.35)],28.9,32.91)
    ridge=roundedge(ridge,.78,'|X')
    return minus(join(cap,back,front,ridge),slot,middle,arch,bevel1,bevel2)
def mount_ties(body):
    cap=join(body,*pair(shoulder()))
    port=triangle_xz([(29.15,130.10),(40.45,130.10),(34.8,123.00)],-14,14,.92)
    return minus(cap,*pair(port))
