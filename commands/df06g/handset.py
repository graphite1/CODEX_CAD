"""Independent clearance and contact checks for a head-first KC-S603 dummy.

The simplified side keys are deliberately present on both sides. The pad and
button geometry is symmetric, so test one loaded arm with both handset positions.
Areas are projected geometric contact, not real pressure distributions.
"""

import csv
import sys
from pathlib import Path

import cadquery as cq
import shapely as shp

import hardware
from build import solid
from insert_model import B, Plan, check, drive
from stock import kc_s603 as f


def write(folder, name, header, records):
    with (folder / (name + ".csv")).open("w") as fp:
        w = csv.writer(fp, lineterminator="\n")
        w.writerow(header.split())
        w.writerows(records)


def run(root, thin, dedicated=None):
    diagnostic = []
    pads = []

    def blocked(group, th, kind, tag, t, a, b):
        v = hardware.overlap(a, b)
        item = [group, th, kind, tag, t, round(v, 7)]
        if v >= 0.00001:
            print(item, flush=True)
        assert v < 0.00001, item
        diagnostic.append(item)

    specs = {}
    thumb = cq.Solid.makeSphere(10.0, (50.35, -17.85, 112.1), angleDegrees1=-90, angleDegrees2=90)
    plans = [dedicated] if dedicated else [Plan(n, 3.6) for n in ("S", "L")]
    for plan in plans:
        group = plan.group
        folder = root / group / plan.code / "STEP"
        blocked(group, 0, "Cowl", "thumb", 0, solid(folder, "Cowl"), thumb)
        for th in [14, 13] if thin else [14]:
            key = "Frame" if th == 14 else "Frame-13"
            frame = solid(folder, key)
            d = plan.phone
            body = B(-40.25, 40.25, d - th / 2, d + th / 2, -0.55, 280)
            keys = B(-41.5, 41.5, d - 6, d + 6, 24.45, 280)
            for tag, z in [("bumper", body), ("buttons", keys), ("thumb", thumb)]:
                blocked(group, th, key, tag, 0, frame, z)
            specs[group, th] = d, body, keys, f.dummy(76.0, th).translate((0, d, 0))
            print(group, th, "channel clear", flush=True)
    for mode in ("Firm", "Soft"):
        for t in (0.0, -0.55, 8.0, 16.0):
            dx = drive.ratio * t
            arm = check(f.wing(mode, t, 76.0).translate((dx, 0, 0)))
            blocked("both", 0, mode, "thumb", t, arm, thumb)
            for (group, th), (d, body, keys, phone) in specs.items():
                blocked(group, th, mode, "handset", t, arm, phone.translate((0, 0, t)))
                if t == 16:
                    blocked(group, th, mode, "insertion", t, arm, body.translate((0, 0, t + 0.55)))
                    blocked(group, th, mode, "keys", t, arm, keys.translate((0, 0, t + 0.55)))
                if t != 0:
                    continue
                faces = [
                    face
                    for face in arm.Faces()
                    if max(abs(p.X - 38) for p in face.Vertices()) < 0.0001
                    and abs(face.Center().z - 113) < 2.1
                    and face.geomType() == "PLANE"
                ]
                assert faces
                patches = []
                for face in faces:
                    p = shp.Polygon(
                        [(a.y, a.z) for a in face.outerWire().positions([j / 240 for j in range(240)])]
                    )
                    assert p.is_valid and abs(p.area - face.Area()) < 0.1, (p.area, face.Area())
                    patches.append(p)
                area = shp.union_all(patches)
                available = shp.box(d - th / 2, 104, d + th / 2, 119)
                fraction = area.intersection(available).area / area.area
                pads.append(
                    [
                        group,
                        th,
                        mode,
                        76,
                        round(area.area, 3),
                        round(area.area * fraction, 3),
                        round(fraction, 5),
                    ]
                )
                assert fraction > 0.9, pads[-1]
                print(pads[-1], flush=True)
            print(mode, t, len(diagnostic), flush=True)
    out = (root / "ECC2" if dedicated else root) / "Tests"
    out.mkdir(exist_ok=True, parents=True)
    write(out, "Phone", "group thickness_mm part test lift_mm collision_mm3", diagnostic)
    write(out, "ContactArea", "group thickness_mm arm grip_mm flat_mm2 projected_mm2 fraction", pads)


if __name__ == "__main__":
    run(Path(sys.argv[1]), "--thin" in sys.argv)
