"""Build the G heat-set kit from the released, checked F stock. No printer is operated."""

import argparse
import hashlib
import shutil
import zipfile
from pathlib import Path

import cadquery as cq
import trimesh

import insert_model as g
import strips
from stock import kc_s603 as source
from stock import plates

ARCHIVE = Path(__file__).resolve().parents[2] / "models" / "KC-S603-F" / "KC-S603-F.zip"
UNCHANGED = ("Left", "Right", "Release", "Clip3", "Lift", "Yoke", "Follower", "Soft", "Reset", "Rotor")
OPTIONS = ("Left-Soft", "Right-Soft", "Clip45", "Fit-Key", "Power")
FLAT = plates.layout["02-Flat"]
DRIVE = plates.layout["03-Drive"]
SOLID = [(k, 73 if k == "Keeper" else x, y) for k, x, y in plates.layout["01-Solid"]]
LABELS = ["01-Solid", "02-Flat", "03-Drive", "04-Frame"]


def stock(root, archive=ARCHIVE):
    """Use only models, mesh files and print profiles from the known repository."""
    with zipfile.ZipFile(archive) as f:
        checksum = f.read("KC-S603-F/SHA256SUMS.txt").decode().splitlines()
        for entry in checksum:
            digest, name = entry.split("  ", 1)
            if not name.startswith(("STEP/", "STL/", "Settings/", "Tools/", "TestPhone/", "Checks/")):
                continue
            if name.startswith("Checks/") and not name.endswith(("Inserts.3mf", "Sockets.3mf")):
                continue
            if name.startswith("Tools/") and not name.endswith((".3mf", ".stl", ".step")):
                continue
            if ".." in Path(name).parts or Path(name).is_absolute():
                raise ValueError(name)
            dest = root / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            data = f.read("KC-S603-F/" + name)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("Changed F input: " + name)
            dest.write_bytes(data)


def solid(folder, name):
    return g.check(cq.importers.importStep(str(folder / (name + ".step"))).val())


def export(dest, name, q):
    for d in ("STL", "STEP"):
        (dest / d).mkdir(exist_ok=True, parents=True)
    v = source.save_part(dest, name, q)
    mesh = trimesh.load_mesh(dest / "STL" / (name + ".stl"))
    assert mesh.is_volume and mesh.is_watertight and mesh.unique_faces().all()
    assert mesh.body_count == 1 and abs(mesh.volume / v - 1.0) < 1.0e-3, name


def publish_models(path, archive):
    stock(path / "F", archive)
    (path / "Common" / "STL").mkdir(parents=True, exist_ok=True)
    base = path / "F"
    for name in UNCHANGED + OPTIONS:
        shutil.copyfile(base / "STL" / (name + ".stl"), path / "Common" / "STL" / (name + ".stl"))
    for folder in ("Settings", "Checks", "TestPhone", "Tools"):
        shutil.copytree(base / folder, path / folder, dirs_exist_ok=True)
    for preset in (path / "Settings").glob("*.ini"):
        preset.write_text(preset.read_text().replace("KC-S603 F", "KC-S603 G"))
    export(path / "Common", "Hatch", g.hatch(solid(base / "STEP", "Hatch")))
    strips.make(path / "Strips")
    for file in (path / "Strips").glob("*.3mf"):
        title(file)


def title(file):
    """Replace the stock metadata only, and verify the compressed package."""
    with zipfile.ZipFile(file, "r") as z:
        data = [(i, z.read(i)) for i in z.namelist()]
    with zipfile.ZipFile(file, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for n, buf in data:
            z.writestr(n, buf.replace(b"KC-S603 F ", b"KC-S603 G "))
    with zipfile.ZipFile(file) as z:
        assert z.testzip() is None and b"KC-S603 G " in z.read("3D/3dmodel.model")


def plate(dest, source_meshes, layout):
    temp = dest / "Input"
    (temp / "STL").mkdir(exist_ok=True, parents=True)
    for name, file in source_meshes.items():
        shutil.copyfile(file, temp / "STL" / (name + ".stl"))
    plates.build(temp, layout, destination=dest)
    for k in layout:
        title(dest / (k + ".3mf"))
    for name in source_meshes:
        (temp / "STL" / (name + ".stl")).unlink()
    (temp / "STL").rmdir()
    temp.rmdir()


def shared_plates(root):
    standard = root / "Plates"
    plate(standard, {k: root / "Common" / "STL" / (k + ".stl") for k, x, y in FLAT}, {"02-Flat": FLAT})


def options(root, group):
    for length in (162, 160, 161, 163, 164):
        name = "Keeper" if length == 162 else "Keeper-" + str(length)
        export(root / group, name, g.pawl(g.Plan(group), length))


def group_plates(root, group):
    common = root / "Common" / "STL"
    keeper = root / group / "STL" / "Keeper.stl"
    layout = SOLID
    if group == "L":
        # The hooks are longer in +Y. Spread the second copy and follower.
        layout = [
            (k, x, y + (2 if k == "Keeper" and y > 0 else 4 if k == "Follower" else 0)) for k, x, y in SOLID
        ]
    plate(
        root / "Plates" / group,
        {k: keeper if k == "Keeper" else common / (k + ".stl") for k, x, y in layout},
        {"01-Solid": layout},
    )


def blanks(root, group, thickness=14):
    plan = g.Plan(group)
    path = root / group / "Stock"
    path.mkdir(exist_ok=True, parents=True)
    folder = root / "F" / "STEP"
    key = "Frame" if thickness == 14 else "Frame-13"
    if thickness == 14:
        g.blank_cowl(solid(folder, "Cowl"), plan).exportStep(str(path / "Cowl.step"))
    g.blank_frame(solid(folder, key), plan, thickness).exportStep(str(path / (key + ".step")))


def cut(root, group, diameter, keys):
    spec = g.Plan(group, diameter)
    source_dir = root / group / "Stock"
    for name in keys:
        body = solid(source_dir, name)
        q = g.cowl_pocket(body, spec) if name == "Cowl" else g.drill(body, spec)
        export(root / group / spec.code, name, q)


def layout_for_pilot(root, group, diameter):
    spec = g.Plan(group, diameter)
    files = root / group / spec.code / "STL"
    plate(
        root / "Plates" / group / spec.code,
        {
            "Cowl": files / "Cowl.stl",
            "Lift": root / "Common" / "STL" / "Lift.stl",
            "Frame": files / "Frame.stl",
        },
        {"03-Drive": DRIVE, "04-Frame": [("Frame", 0, 0)]},
    )


def thin_plate(root, plan):
    mesh = root / plan.group / plan.code / "STL" / "Frame-13.stl"
    plate(
        root / "Plates" / "Thin" / plan.group / plan.code,
        {"Frame-13": mesh},
        {"04-Frame": [("Frame-13", 0, 0)]},
    )


def parse():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--stock", type=Path, default=ARCHIVE)
    p.add_argument("--groups", nargs="+", choices=("S", "L"), default=["S", "L"])
    p.add_argument("--diameters", nargs="+", type=float, choices=g.PILOTS, default=list(g.PILOTS))
    p.add_argument("--thin", action="store_true", help="Add the optional thinner frame")
    return p.parse_args()


def main():
    args = parse()
    root = args.output
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise ValueError("Use a new output directory.")
    publish_models(root, args.stock)
    shared_plates(root)
    for group in args.groups:
        options(root, group)
        group_plates(root, group)
        blanks(root, group)
        keys = ["Frame", "Cowl"]
        if args.thin:
            keys.append("Frame-13")
            blanks(root, group, 13)
        for diameter in args.diameters:
            cut(root, group, diameter, keys)
            layout_for_pilot(root, group, diameter)
            if args.thin:
                thin_plate(root, g.Plan(group, diameter))


if __name__ == "__main__":
    main()
