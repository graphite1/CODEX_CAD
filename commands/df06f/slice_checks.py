"""Re-slice exported geometry with and without automatic supports. Never run a printer.
Usage: python slice_checks.py BUILD WORK [--slicer prusa-slicer] [--threads 2]
The checks depend on PrusaSlicer 2.9.2, absolute E, 1.75 mm filament, and these profiles.
Use a fresh working directory. Raw G-code is for path inspection only.
"""

import argparse
import csv
import hashlib
import math
import shlex
import subprocess
from collections import Counter
from pathlib import Path


def scan(p):
    x = y = e = 0.0
    kind = ""
    material = Counter()
    settings = {}
    layers = supports = 0
    for line in p.open():
        if line.startswith(";TYPE:"):
            kind = line[6:].strip()
        elif line.startswith(";LAYER_CHANGE"):
            layers += 1
        elif line.startswith("; ") and " = " in line:
            k, v = line[2:].rstrip("\n").split(" = ", 1)
            settings[k] = v
        elif line.startswith("G92 E0"):
            e = 0.0
        elif line.startswith("G1 "):
            a, b, c = x, y, e
            for token in line[3:].split():
                if token.startswith(";"):
                    break
                if token.startswith("E"):
                    e = float(token[1:])
                elif token.startswith("X"):
                    x = float(token[1:])
                elif token.startswith("Y"):
                    y = float(token[1:])
            if e > c and (a != x or b != y):
                material[kind] += (e - c) * math.pi * 0.875**2 * 0.001
                if kind.startswith("Support"):
                    supports += 1
    volume = sum(material.values())
    assert layers > 0 and volume > 0 and abs(float(settings["filament used [cm3]"]) - volume) < 0.02
    assert all(
        settings[k] == v
        for k, v in {
            "use_relative_e_distances": "0",
            "filament_diameter": "1.75",
            "nozzle_diameter": "0.4",
            "support_material_auto": "1",
            "support_material_threshold": "0",
            "support_material_buildplate_only": "0",
            "dont_support_bridges": "1",
        }.items()
    )
    return settings, [
        layers,
        round(volume, 5),
        round(sum(v for k, v in material.items() if k.startswith("Support")), 7),
        settings["estimated printing time (normal mode)"],
        supports,
        round(material["Bridge infill"], 6),
    ]


def profile(part):
    if part.startswith("Keeper") or part in ("Rotor", "Reset", "Soft", "Power", "Yoke", "Follower"):
        return "01-Solid"
    if part in ("Lift", "Cowl", "TestHead", "TestKey", "TestUpper", "TestLower"):
        return "03-Drive"
    if part.startswith("Frame") or part in ("TestTrack", "TestStop", "TestTruss"):
        return "04-Frame"
    return "02-Flat"


def audit(root, work, slicer, threads):
    work.mkdir(exist_ok=True, parents=True)
    jobs = []
    for file in sorted((root / "Plates").glob("*.3mf")):
        for mode in ("auto", "off"):
            jobs.append((mode, file, file.stem))
    for file in sorted((root / "Checks").glob("*.3mf")):
        jobs.append(
            ("checks", file, {"Bridge": "04-Frame", "Sockets": "03-Drive", "Inserts": "01-Solid"}[file.stem])
        )
    jobs.append(("from_E", root / "FromE" / "02-Flat.3mf", "02-Flat"))
    for folder in ("STL", "TestPhone", "Checks/STL"):
        for file in sorted((root / folder).glob("*.stl")):
            if folder == "Checks/STL" and file.stem in ("Follower", "Yoke"):
                continue
            jobs.append(("individual", file, profile(file.stem)))
    rows = []
    plates = []
    for mode, file, which in jobs:
        out = work / mode
        out.mkdir(exist_ok=True)
        gpath = out / (file.stem + ".gcode")
        preset = root / "Settings" / (which + ".ini")
        options = shlex.split(slicer) + [
            "--threads",
            str(threads),
            "--load",
            str(preset),
            "--gcode-flavor",
            "marlin",
            "--filament-diameter",
            "1.75",
            "--nozzle-diameter",
            ".4",
            "--filament-type",
            "PETG",
            "--dont-arrange",
            "--center",
            "110,110",
            "--bed-shape",
            "0x0,220x0,220x220,0x220",
        ]
        if mode != "off":
            options += ["--support-material", "--support-material-auto"]
        if mode == "individual":
            options += ["--brim-width", "0"]
        options += ["--export-gcode", "--output", str(gpath), str(file)]
        digest = hashlib.sha256(preset.read_bytes() + file.read_bytes() + str(options).encode()).hexdigest()
        stamp = gpath.with_suffix(".sha256")
        if not (stamp.exists() and gpath.exists() and stamp.read_text() == digest):
            with gpath.with_suffix(".log").open("w") as log:
                subprocess.run(options, stdout=log, stderr=subprocess.STDOUT, check=True)
        conf, data = scan(gpath)
        assert int(conf["support_material"]) == int(mode != "off")
        stamp.write_text(digest)
        rec = [
            file.stem,
            conf["filament_type"],
            conf["nozzle_diameter"],
            conf["layer_height"],
            conf["first_layer_height"],
            conf["perimeters"],
            conf["fill_density"],
            conf["fill_pattern"],
            conf["support_material"],
            conf["support_material_style"],
            conf["support_material_xy_spacing"],
            conf["support_material_contact_distance"],
            *data,
            conf["brim_width"],
        ]
        print(mode, *rec, flush=True)
        if mode == "individual":
            rows.append(rec)
        else:
            plates.append([mode, *rec])

    def dump(name, table, cols):
        with (root / (name + ".csv")).open("w") as f:
            w = csv.writer(f)
            w.writerow(
                (
                    cols
                    + "name filament nozzle_mm layer_height_mm first_layer_mm perimeters infill pattern support_auto style xy_gap contact_distance_mm layers filament_cm3 support_cm3 time_estimate support_moves bridge_cm3 brim_mm"
                ).split()
            )
            w.writerows(table)

    dump("Slice", rows, "")
    dump("AutoCheck", plates, "mode ")
    assert len(plates) == 12 and len(rows) >= 36
    failed = [a[0:2] for a in (rows + plates) if a[-3] != 0]
    assert not failed, failed


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("root", type=Path)
    args.add_argument("work", type=Path)
    args.add_argument("--slicer", default="prusa-slicer")
    args.add_argument("--threads", type=int, default=2)
    audit(**vars(args.parse_args()))
