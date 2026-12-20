"""Build actual ELEGOO Slicer projects from the printable (not assembled) G5 meshes.

All dimensions are in mm. Never stream this output to a printer. See the accompanying
print guide for material, bed and coupon checks. Re-open exported projects in a fresh
slicer process before auditing the resulting machine paths.
"""

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np

# Exact placement on a 256 x 256 plate. (object, x_min, y_min, CCW quarter turn)
MAIN = [
    ("Soft", 166.8, 188.2, True),
    ("Keeper", 153.7, 6.3, True),
    ("Keeper", 153.7, 52.8, True),
    ("Rotor", 218.2, 64.8, False),
    ("Rotor", 218.2, 30.3, False),
    ("Reset", 71.1, 10.6, False),
    ("Yoke", 98.1, 6.9, False),
    ("Follower", 68.1, 93.3, False),
    ("Hatch", 176.6, 102.3, True),
    ("Release", 9.3, 12.4, False),
    ("Clip3", 203.2, 13.3, True),
    ("Left", 105.5, 19.7, False),
    ("Right", 11.3, 36.8, True),
    ("Cowl", 73.1, 166.1, True),
    ("Lift", 11.3, 90, False),
    ("Frame", 73.1, 113.9, False),
]
CHECK = [
    ("5A", 45, 102, False),
    ("5B", 45, 123, False),
    ("Depth", 57, 144, False),
    ("IndexLeft", 124, 100, False),
    ("IndexRight", 174, 100, False),
]
SOLID = {
    *(f"Keeper-{n}" for n in (160, 161, 163, 164)),
    "Soft",
    "Keeper",
    "Rotor",
    "Reset",
    "Yoke",
    "Follower",
}
MACHINE = "Elegoo Centauri Carbon 2 0.4 nozzle"
FILAMENT = "Elegoo PETG @ECC2"
PROCESS = "0.12mm Fine @Elegoo CC2 0.4 nozzle"
STANDARD = "KC-S603-G5"
TRIAL = "Check-5x5"
DT = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])


def settings(folder, name):
    (path,) = folder.rglob(name + ".json")
    d = json.loads(path.read_text(encoding="utf-8-sig"))
    if "inherits" in d:
        parent = d.pop("inherits")
        d = {**settings(folder, parent), **d}
    return d


def save(f, d):
    f.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n")


def params(part):
    h = 0.12 if part in ("Cowl", "Lift", "5B") else 0.15
    b = 0 if part in SOLID else 3 if part in ("Hatch", "Release") else 5
    skins = "7" if h == 0.12 else "5"
    return dict(
        layer_height=str(h),
        wall_loops="4",
        sparse_infill_density="100%" if part in SOLID else "30%",
        sparse_infill_pattern="rectilinear" if part in SOLID else "gyroid",
        top_shell_layers=skins,
        bottom_shell_layers=skins,
        top_shell_thickness="0",
        bottom_shell_thickness="0",
        brim_type="outer_only" if b else "no_brim",
        brim_width=str(b),
        **({"bridge_angle": "25"} if part == "Hatch" else {}),
    )


def profiles(folder, target):
    machine = settings(folder / "machine", MACHINE)
    assert machine["printer_model"] == "Elegoo Centauri Carbon 2"
    save(target / "machine.json", machine)
    filament = settings(folder / "filament", FILAMENT)
    assert filament["nozzle_temperature"] == ["250"] and filament["textured_plate_temp"] == ["70"]
    filament["default_filament_colour"] = ["#364651"]
    filament["filament_colour"] = ["#364651"]
    save(target / "filament.json", filament)
    process = settings(folder / "process", PROCESS)
    changes = dict(
        **params("Cowl"),
        initial_layer_print_height="0.2",
        enable_support="0",
        enable_prime_tower="0",
        wall_generator="arachne",
        initial_layer_speed="30",
        initial_layer_infill_speed="50",
        outer_wall_speed="60",
        inner_wall_speed="100",
        bridge_speed="25",
        top_surface_speed="60",
        brim_object_gap="0.1",
        print_sequence="by layer",
        skirt_loops="0",
        line_width="0.45",
        outer_wall_line_width="0.42",
        initial_layer_line_width="0.45",
    )
    process.update(changes)
    process.update(
        name="KC-S603 G5 PETG @ECC2",
        inherits=PROCESS,
        curr_bed_type="Textured PEI Plate",
        different_settings_to_system=[";".join(sorted(changes))],
    )
    process["from"] = "User"
    save(target / "process.json", process)


def source(root, part, a, b):
    if part == "Frame":
        folder = root / "L" / f"L{a}"
    elif part == "Cowl":
        folder = root / "L" / f"L{b}"
    elif part.startswith("Keeper"):
        folder = root / "L"
    elif part in ("5A", "5B"):
        folder = root / "ECC2" / "Trials"
    elif part in ("IndexLeft", "IndexRight"):
        folder = root / "Tools"
    elif part == "Depth":
        folder = root / "ECC2" / "Tools"
    else:
        folder = root / "Common"
    return folder / "STL" / (part + ".stl")


def staged(src, dst, turn):
    # Preserve vertex identity. Only rotate about Z, never change the build face.
    data = bytearray(src.read_bytes())
    tris = np.frombuffer(data, dtype=DT, offset=84)
    assert int.from_bytes(data[80:84], "little") == len(tris)
    if turn:
        for key in ("n", "v"):
            t = tris[key]
            t[..., :2] = t[..., [1, 0]]
            t[..., 0] *= -1
    v = tris["v"]
    v -= v.min(axis=(0, 1))
    dst.write_bytes(data)
    return v.max(axis=(0, 1))


def bed(root, target, layout, label, a=46, b=46):
    target.mkdir(parents=True, exist_ok=True)
    objects = []
    areas = []
    for i, (part, x, y, turn) in enumerate(layout, 1):
        f = target / f"{i:02}-{part}.stl"
        width, depth, z = staged(source(root, part, a, b), f, turn)
        options = params(part)
        brim = float(options["brim_width"])
        bounds = (x - brim, y - brim, x + width + brim, y + depth + brim)
        l, d, r, u = bounds
        assert min(l, d, 256 - r, 256 - u) >= 5 and z < 256 and (r < 246 or d > 20), (f, bounds)
        for x0, y0, x1, y1 in areas:
            assert max(l - x1, d - y1, x0 - r, y0 - u) > 2, (part, bounds, (x0, y0, x1, y1))
        areas.append(bounds)
        objects.append(
            {
                "path": str(f.resolve()),
                "count": 1,
                "filaments": [1],
                "pos_x": [x],
                "pos_y": [y],
                "pos_z": [0],
                "print_params": options,
            }
        )
    return {"plate_name": label, "need_arrange": False, "objects": objects}


def run(slicer, dest, args):
    dest.mkdir(parents=True, exist_ok=True)
    with (dest / "output.log").open("w") as log:
        result = subprocess.run(
            [str(slicer), "--debug", "2", "--outputdir", str(dest), *args],
            cwd=dest,
            stderr=subprocess.STDOUT,
            stdout=log,
            check=False,
        )
    if result.returncode:
        raise RuntimeError(f"ELEGOO Slicer exit {result.returncode}, see {dest}/output.log")


def project(root, folder, slicer, profiles_dir, trial=False, a=46, b=46, option=None):
    name = TRIAL if trial else STANDARD if (a, b) == (46, 46) else f"A{a}-B{b}"
    if option:
        name = option[0]
    dest = folder / name
    label = "00  5x5  TEST + TOOLS" if trial else f"01  KC-S603  A{a} B{b}"
    layout = CHECK if trial else MAIN
    if option:
        label, layout = option
    obj = bed(root, dest / "input", layout, label, a, b)
    profiles(profiles_dir, dest)
    save(dest / "plate.json", {"plates": [obj]})
    run(
        slicer,
        dest,
        [
            "--load-settings",
            "machine.json;process.json",
            "--load-filaments",
            "filament.json",
            "--load-assemble-list",
            "plate.json",
            "--export-3mf",
            name + ".3mf",
        ],
    )
    print("Project", name, flush=True)
    return dest / (name + ".3mf")


def slice_file(slicer, f, dest):
    run(slicer, dest, ["--slice", "0", "--export-3mf", f.stem + ".gcode.3mf", str(f.resolve())])
    info = json.loads((dest / "result.json").read_text())
    print(info, flush=True)
    assert info["return_code"] == 0
    for plate in info["sliced_plates"]:
        assert not plate["warning_message"]


def cli():
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("slicer", type=Path)
    p.add_argument("profiles", type=Path)
    p.add_argument("job", choices=["trial", "main", "other"])
    p.add_argument("--slice", action="store_true")
    args = p.parse_args()
    root = args.root.resolve()
    dest = root / "ECC2" / "Elegoo"
    slicer = args.slicer.resolve()
    pairs = (
        [(i, j) for i in range(44, 48) for j in range(44, 48) if (i, j) != (46, 46)]
        if args.job == "other"
        else [(46, 46)]
    )
    for a, b in pairs:
        f = project(root, dest, slicer, args.profiles.resolve(), args.job == "trial", a, b)
        if args.slice:
            slice_file(slicer, f, f.parent / "paths")


if __name__ == "__main__":
    cli()
