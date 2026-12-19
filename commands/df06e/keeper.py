"""Positive upper retention, KC-S603 E. Units mm, radians. The phone enters head first.
Two copies of one lever. Coaxial M3 pivot. Cam followers are part of the vertical rack.
"""
from math import sin,cos,pi,hypot,radians,degrees,atan2,acos,tan
import cadquery as cq
import duraforce_mk6r as base
from duraforce_mk6r import B,S,P,cyl,join,minus,mirror,pair,roundedge,bevel

PY0,PZ=-32.50,133.30
B0,A0=7.50,10.00                 # pin offset from pivot at seated stop
PIN_Y,PIN_Z=PY0+B0,PZ+A0
R_PIN,R_SLOT=2.45,2.72
R_BORE=1.71
XIN,XOUT=3.63,10.03
HALF_CENTRE,EAR,OUTER=3.25,10.41,15.45
PIN_END=13.85
FREE=3.40
REACH=.65
NOMINAL=162.
FULL=radians(20.0)
BIAS=radians(8.4)
END=(B0*cos(FULL)+(A0+16)*sin(FULL),(A0+16)*cos(FULL)-B0*sin(FULL))
U=(B0+END[0])/2-(END[1]-A0)/(2*tan(BIAS))
V=(A0+END[1])/2+(END[0]-B0)/(2*tan(BIAS))
R=hypot(U-B0,V-A0)
start=atan2(A0-V,B0-U)-1.15/R
finish=atan2(END[1]-V,END[0]-U)+.70/R

def angle(t,offset=0.,dy=0.,dz=0.):
    # A circle fixed to the lever intersects the circle on which the pin lies
    # in lever coordinates. Select the continuous branch through (B0,A0).
    b=B0+dy
    a=A0+t+dz
    d=hypot(a,b);r=hypot(U,V)
    return atan2(a,b)-atan2(V,U)+acos((d*d+r*r-(R+offset)**2)/(2*d*r))

def turn(shape,t):
    return shape.rotate((0,PY0,PZ),(1,PY0,PZ),degrees(angle(t)))

def pin(x0,x1,y,z,r):
    return cq.Solid.makeCylinder(r,x1-x0,(x0,y,z),(1,0,0))

def cam_slot(x0=XIN-1,x1=XOUT+1):
    def pt(a,r,dr=0.):
        return (PY0+U+r*cos(a)-dr*sin(a),PZ+V+r*sin(a)+dr*cos(a))
    m=(start+finish)/2
    lo,hi=R-R_SLOT,R+R_SLOT
    return (cq.Workplane('YZ',origin=(x0,0,0)).moveTo(*pt(start,lo))
            .threePointArc(pt(m,lo),pt(finish,lo))
            .threePointArc(pt(finish,R,R_SLOT),pt(finish,hi))
            .threePointArc(pt(m,hi),pt(start,hi))
            .threePointArc(pt(start,R,-R_SLOT),pt(start,lo))
            .close().extrude(x1-x0).val())

def profile(length=NOMINAL):
    h=length+FREE-PZ
    tip=REACH-PY0
    return [(-5.55,-2.25),(-2.25,-5.55),(2.25,-5.55),(12.55,1.92),
            (19.25,10.8),(21.42,16.35),(21.55,22.25),(20.44,h-2.32),
            (20.85,h),(tip-.75,h),(tip,h+.75),(tip,h+3.40),
            (tip-2.87,h+5.75),(17.55,h+5.75),(13.5,h+3.15),(8.05,h-4.40),
            (-3.87,6.10),(-5.55,2.40)]

def pawl(length=NOMINAL):
    # Same part for L/R. Full-through arc, no print support in the bearing.
    arm=S([(PY0+u,PZ+v) for u,v in profile(length)],XIN,XOUT)
    arm=roundedge(arm,.94,'|X')
    arm=cq.Workplane(obj=arm).faces('>X or <X').edges().chamfer(.43).val()
    for v in (16.4,19.6,22.8):
        # The ramp joins vertices 15 and 16 of the cam plate.
        u=-3.87+11.92*(v-6.10)/(length+FREE-PZ-4.40-6.10)
        arm=minus(arm,pin(XIN-1,XOUT+1,PY0+u-.23,PZ+v,.80))
    return minus(arm,cam_slot(),pin(XIN-1,XOUT+1,PY0,PZ,R_BORE))

def driver():
    # Channel through Release remains at the previous 6.50 x 3.70 cross-section.
    # The thickening starts above the fixed roof, including the 0.55 overtravel.
    neck=S([(-16.75,105.32),(-13.05,105.32),(-13.05,127.38),
            (-10.12,130.15),(-10.12,140.88),
            (-16.14,146.90),(-26.16,146.90),(-27.85,145.21),(-27.85,140.86),
            (-21.85,134.86),(-19.03,132.40),(-16.75,127.58)],-3.25,3.25)
    # Avoid rounding the datum that meets the original tongue.
    edges=[e for e in neck.Edges() if e.Center().z>122 and abs(e.Length()-6.5)<1e-5 and abs(e.Center().x)<1e-5]
    neck=neck.Solids()[0].fillet(1.20,edges)
    stud=pin(-PIN_END,PIN_END,PIN_Y,PIN_Z,R_PIN)
    stud=cq.Workplane(obj=stud).faces('>X or <X').edges().chamfer(.35).val()
    return join(neck,stud)

def latch_cover(old):
    # Two fixed outboard supports. Front edges of the long follower pins can
    # also bear on these at the seated position. No separate rear cover.
    outline=[(-25.02,111.20),(-28.5,111.2),(-37.92,123.80),(-37.92,135.05),
             (-31.20,144.32),(-29.10,145.62),(-27.72,144.99),(-27.72,139.62),
             (-14.94,126.95),(-14.94,122.50),(-15.52,120.55),
             (-23.07,117.4),(-25.02,117.4)]
    # Keep all new stock outside of the sliding gate and its return spring.
    outer=S(outline,EAR,OUTER)
    outer=roundedge(outer,.82,'|X')
    outer=cq.Workplane(obj=outer).faces('>X').edges().chamfer(.80).val()
    outer=minus(outer,B(8,17,-22.85,-12,98,121.95))
    inner=S([(-25.03,111.2),(-28.50,111.2),(-37.92,123.80),(-37.92,135.28),
             (-34.48,138.72),(-30.52,138.72),(-28.40,136.26),(-28.40,133.92),
             (-18.64,125.65),(-18.64,122.65),(-23.36,122.65),(-23.36,116.65),(-25.03,116.65)],-HALF_CENTRE,HALF_CENTRE)
    inner=roundedge(inner,.82,'|X')
    foot=S([(-25.0,111.20),(-28.50,111.20),(-37.92,123.8),(-37.92,126.30),
            (-22.95,126.30),(-22.95,116.80),(-25.,116.80)],-OUTER,OUTER)
    foot=cq.Workplane(obj=foot).faces('>X or <X').edges().chamfer(.80).val()
    body=join(old,foot,inner,*pair(outer))
    # Parallel flutes across the ramp. Hollow tool path never reaches a pivot bore.
    for z in [114.6,118.0,121.40]:
        y=-28.50-(z-111.2)*9.42/12.6-.22
        body=minus(body,pin(-10.6,10.6,y,z,.92))
    return minus(body,B(-3.80,3.81,-17.18,-11,121,145),
                 pin(-17,EAR+.02,PY0,PZ,1.715),pin(EAR-1,17,PY0,PZ,1.27))
