"""Generate assemblies and measure the loaded position without modifying the printable profiles."""

import csv
from pathlib import Path

import cadquery as cq

import hardware
import insert_model as g
from build import solid
from insert_model import B, P, check, drive, join, minus, pair
from stock import kc_s603 as source


def supported(q, crush=drive.PRELOAD, travel=0.0):
    # Empty frame contains the printed free spring. Replace the two guide
    # leaves by the compressed profile. Keep the original support window.
    slot = P([(32.44, 27.6), (36.4, 27.6), (36.4, 53.10), (34.42, 55.43), (32.44, 53.10)], -13.20, -8.75)
    q = join(minus(q, *pair(slot)), *pair(drive.guide_bridge(crush)))
    if travel < -0.55 + drive.STOP_TRAVEL:
        q = minus(q, B(-2.60, 2.60, -10.50, 10.50, -9, -4.35), B(-2.55, 2.55, -3, 3, -8, -3.86))
        q = join(q, drive.stop_bridge(travel))
    return check(q)


def parts(root, plan):
    f = root / "F" / "STEP"
    key = root / plan.group / plan.code / "STEP"
    items = {
        name: solid(f, name) for name in ("Left", "Right", "Lift", "Rotor", "Yoke", "Follower", "Release")
    }
    for suffix in ("3", "45"):
        items["Clip" + suffix] = solid(f, "Clip" + suffix).translate((0, plan.clip, 0))
    items["Cowl"] = solid(key, "Cowl")
    items["Frame"] = solid(key, "Frame")
    items["Hatch"] = solid(root / "Common" / "STEP", "Hatch")
    items["Keeper"] = solid(root / plan.group / "STEP", "Keeper")
    items["Frame3"] = items["Frame45"] = supported(items["Frame"])
    return items


def fasteners(plan):
    s = {}
    for j in hardware.joints(plan):
        s["M3_" + j.name] = check(hardware.screw(plan, j))
        s["Core_" + j.name] = check(hardware.brass(plan, j))
    return s


def pose(q, t, press=0, key="3"):
    # At negative overtravel the entire F-only frame must be replaced.
    p = source.pose(q, t, press, key)
    if t < -0.55 + drive.STOP_TRAVEL:
        p["Frame"] = supported(q["Frame"], travel=t)
    return p


def export(root, folder, plan):
    q = parts(root, plan)
    screws = fasteners(plan)
    folder.mkdir(exist_ok=True, parents=True)
    records = []
    for name, t, suffix in [("Closed", 0.0, "3"), ("Open", 16.0, "3"), ("Wide", 0.0, "45")]:
        items = pose(q, t, key=suffix)
        assert len(items) == 16
        items.update(screws)
        filename = f"{plan.code}-{name}"
        compound = cq.Compound.makeCompound(list(items.values()))
        box = compound.BoundingBox()
        records.append(
            [
                filename,
                plan.phone,
                plan.clip,
                len(items),
                *[round(x, 4) for x in (box.xlen, box.ylen, box.zlen)],
            ]
        )
        source.save_assembly(folder, filename, list(items.values()))
        if name == "Closed":
            for tag, obj in items.items():
                obj.exportStl(str(folder / (tag + ".stl")), 0.010, 0.075, relative=False)
            for tag in ("Clip45", "Frame", "Keeper", "Cowl"):
                q[tag].exportStl(str(folder / ("Free_" + tag + ".stl")), 0.010, 0.075, relative=False)
            source.dummy().translate((0, plan.phone, 0)).exportStl(
                str(folder / "Dummy.stl"), 0.010, 0.075, relative=False
            )
        if name == "Open":
            items["Soft"].exportStl(str(folder / "Open_Soft.stl"), 0.010, 0.075, relative=False)
            items["Yoke"].exportStl(str(folder / "Open_Yoke.stl"), 0.010, 0.075, relative=False)
    with (folder / "Dimensions.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["assembly", "offset_phone", "offset_clip", "solids", "width_mm", "depth_mm", "height_mm"])
        w.writerows(records)
    print(records, flush=True)


if __name__ == "__main__":
    import sys

    root = Path(sys.argv[1])
    for group in sys.argv[2:] or ("S", "L"):
        spec = g.Plan(group, 4.0)
        export(root, root / "Assemblies" / group, spec)
