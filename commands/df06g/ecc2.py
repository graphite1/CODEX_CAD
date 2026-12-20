"""Dedicated 5 mm OD x 5 mm M3 edition for Centauri Carbon 2, PETG, 0.4.

Only the L family has sufficient stock. 4.6 mm is a trial setting. The
product dimensions give no vendor-recommended pilot bore. A and B can
be substituted independently after two tests with the real inserts.
"""

import csv
import sys
from dataclasses import dataclass
from pathlib import Path

import trimesh

import assembly
import hardware
import insert_model as g
import strips
from bore_check import position, profile
from build import DRIVE, export, plate, solid

PILOTS = (4.4, 4.5, 4.6, 4.7)


@dataclass(frozen=True)
class Plan(g.Plan):
    group: str = "L"
    bore: float = 4.6
    nominal_insert: float = 5.0

    def __post_init__(self):
        if self.bore not in PILOTS or self.group != "L" or self.nominal_insert != 5.0:
            raise ValueError("Dedicated M3x5x5 insert. Use one of the four validated L pilots.")

    @property
    def cap(self):
        return self.nominal_insert

    @property
    def depth(self):
        return 6.68


def coupons(root):
    folder = root / "ECC2" / "Trials"
    for d in ("STL", "STEP"):
        (folder / d).mkdir(parents=True, exist_ok=True)
    for through in (False, True):
        name = "5B" if through else "5A"
        q = strips.coupon(Plan(), through, PILOTS, "5")
        q.exportStep(str(folder / "STEP" / (name + ".step")))
        read = solid(folder / "STEP", name)
        assert abs(read.Volume() - q.Volume()) < 0.005
        stl = folder / "STL" / (name + ".stl")
        q.exportStl(str(stl), 0.012, 0.10, relative=False)
        m = trimesh.load_mesh(stl)
        assert m.is_volume and m.body_count == 1 and m.is_watertight and m.unique_faces().all()
        print(name, m.extents, flush=True)
        plate(folder, {name: stl}, {name: [(name, 0, 0)]})


def parts(root, values):
    stocks = root / "L" / "Stock"
    frame = solid(stocks, "Frame")
    cowl = solid(stocks, "Cowl")
    for d in values:
        plan = Plan(bore=d)
        folder = root / "L" / plan.code
        export(folder, "Cowl", g.cowl_pocket(cowl, plan))
        export(folder, "Frame", g.drill(frame, plan))
        out = root / "ECC2" / "Input" / plan.code
        plate(
            out,
            {
                "Cowl": folder / "STL" / "Cowl.stl",
                "Lift": root / "Common" / "STL" / "Lift.stl",
                "Frame": folder / "STL" / "Frame.stl",
            },
            {"03-Drive": DRIVE, "04-Frame": [("Frame", 0, 0)]},
        )
        print("ready", plan.code, flush=True)


def check(root):
    work = root / "ECC2"
    out = work / "Tests"
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, d in enumerate(PILOTS):
        plan = Plan(bore=d)
        folder = root / "L" / plan.code
        data = {key: position(folder / "STL", key) for key in ("Cowl", "Frame")}
        if d == max(PILOTS) or d == 4.6:
            objs = {key: solid(folder / "STEP", key) for key in data}
            hardware.inspect(plan, objs, out)
        for j in hardware.joints(plan):
            through = j.host == "Cowl"
            letter = "5B" if through else "5A"
            trial = position(work / "Trials" / "STL", letter)
            test = profile(trial, [17 + 13 * i, 0, 5.75], [0, 1, 0], j.depth, through)
            bore = profile(data[j.host], j.center, j.vector, j.depth, through, through)
            dev = max(abs(test - bore))
            assert dev < 0.012 and abs(bore.min() * 2 - d) < 0.012
            assert j.length == j.maximum == j.minimum == 5.0
            rows.append(
                [
                    plan.code,
                    j.name,
                    letter,
                    j.depth,
                    len(bore),
                    round(float(bore.min() * 2), 5),
                    round(float(dev), 6),
                ]
            )
        print(plan.code, "checked", len(rows), flush=True)
    assert len(rows) == 44
    with (out / "Bores.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "variant",
                "seat",
                "strip",
                "depth_mm",
                "radial_probes",
                "inscribed_mm",
                "max_sample_delta_radius_mm",
            ]
        )
        w.writerows(rows)


if __name__ == "__main__":
    r = Path(sys.argv[1])
    mode = sys.argv[2]
    if mode == "prepare":
        from zipfile import ZipFile

        from build import (
            ARCHIVE,
            blanks,
            group_plates,
            options,
            publish_models,
            shared_plates,
        )

        r.mkdir(parents=True, exist_ok=True)
        if any(r.iterdir()):
            raise ValueError("Use an empty build directory")
        publish_models(r, ARCHIVE)
        shared_plates(r)
        options(r, "L")
        group_plates(r, "L")
        blanks(r, "L")
        flex = r / "Tests" / "Flex"
        flex.mkdir(parents=True, exist_ok=True)
        with ZipFile(ARCHIVE) as z:
            for name in ("Grip", "ButtonForce", "Ejection"):
                (flex / ("FromF-" + name + ".csv")).write_bytes(z.read("KC-S603-F/" + name + ".csv"))
    elif mode == "trials":
        import screw_gauge

        coupons(r)
        screw_gauge.create(r / "ECC2", ("L",))
    elif mode == "parts":
        parts(r, [float(x) for x in sys.argv[3:]] or (4.6, 4.7, 4.5, 4.4))
    elif mode == "check":
        check(r)
    elif mode == "assembly":
        assembly.export(r, r / "ECC2" / "Assembly", Plan())
    elif mode == "phone":
        import handset

        handset.run(r, False, Plan())
    elif mode == "motion":
        import access
        import sweep

        out = r / "ECC2" / "Tests"
        access.check(r, "L", Plan(), out)
        sweep.run(r, "L", Plan(), r / "ECC2" / "Assembly", out)
    else:
        raise ValueError(mode)
