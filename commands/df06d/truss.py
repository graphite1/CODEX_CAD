"""Upper tie and stiffening ribs, head-down DuraForce EX holster.
Contact envelope in mm. The underside at 119.6 leaves 2.0 above the arm.
"""
import cadquery as cq
from duraforce_mk6r import P,S,xy,join,minus,pair,roundedge,B

LOW=119.6
HIGH=131.6
def triangle_xz(points, y0, y1, r=.95):
    return roundedge(P(points,y0,y1),r,'|Y')
def shoulder():
    # Continuous return. Angled corners keep the right-side thumb pad accessible.
    path=[(23.5,-12.75),(41.10,-12.75),(47.25,-6.60),(47.25,8.25),
          (43.,12.5),(20.,12.5),(20.,9.35),(27.,9.35),(29.,8.5),
          (41.18,8.5),(43.50,6.18),(43.50,-5.85),(40.85,-8.50),
          (29.,-8.50),(27.,-9.15),(23.5,-9.15)]
    cap=xy(path,LOW,HIGH)
    edges=[e for e in cap.Edges() if e.Center().x>38 and abs(e.Length()-(HIGH-LOW))<1e-5]
    cap=cap.Solids()[0].fillet(1.12,edges)
    # The top chord ramps into the face and clip plates, below the finger grip.
    cap=minus(cap,P([(10,125),(21,125),(28.5,HIGH),(28.5,140),(10,140)],-16,14))
    # Buttress anchored to the solid rail behind the grip, not to the moving jaw.
    web=P([(29.4,97.9),(33.95,97.9),(43.0,115.2),(43.,121.4),(29.4,121.4)],8.50,12.5)
    # Extend the outer corner into the side tie without thinned overhangs.
    web=minus(web,xy([(41.18,8.50),(43.50,6.18),(48,6.18),(48,10.5),(43.18,10.5)],94,124))
    slot=triangle_xz([(33.05,104.45),(33.05,116.55),(40.14,116.55)],7.8,13.6,1.06)
    # Port through the side chords. Long edges rounded to reduce stress concentration.
    middle=roundedge(S([(-5.0,122.30),(6.10,122.30),(.55,128.55)],42.,49.),1.34,'|X')
    return minus(join(cap,web),slot,middle)

def mount_ties(body):
    outer=join(body,*pair(shoulder()))
    # Reverse triangle over the back brace. Both plates retain > 2.6 mm chords.
    port=triangle_xz([(28.65,128.85),(40.9,128.85),(34.8,121.70)],-14,14,.92)
    return minus(outer,*pair(port))
