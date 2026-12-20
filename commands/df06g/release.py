"""Distribute only finished parts. Exclude temporary stock, printer code and stale F assemblies."""

import argparse
import csv
import hashlib
import shutil
import zipfile
from pathlib import Path

KIT = "KC-S603-G"
HERE = Path(__file__).resolve().parent
COMMON = (
    "Clip3",
    "Clip45",
    "Left",
    "Right",
    "Left-Soft",
    "Right-Soft",
    "Follower",
    "Lift",
    "Yoke",
    "Release",
    "Reset",
    "Soft",
    "Rotor",
    "Hatch",
)
PRACTICE = ("SA", "SB", "LA", "LB")
MANUAL = "Guide.pdf", "Placement.pdf", "Bench.pdf"
DOCS = (*MANUAL, "Review.pdf", "Viewer.html", "Support.csv")


def verify(path):
    with zipfile.ZipFile(path) as z:
        assert not z.testzip()
        names = z.namelist()
        assert len(names) == len(set(names))
        prefix = path.stem + "/"
        inventory = z.read(prefix + "SHA256SUMS.txt").decode().splitlines()
        assert len(names) == len(inventory) + 1
        seen = set()
        for line in inventory:
            digest, name = line.split("  ", 1)
            assert not Path(name).is_absolute() and ".." not in Path(name).parts
            assert digest == hashlib.sha256(z.read(prefix + name)).hexdigest(), name
            assert name not in seen
            seen.add(name)
    print(path.name, len(seen), path.stat().st_size, flush=True)


def archive(dest, label, files):
    target = dest / f"{KIT}-{label}.zip"
    sums = []
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:

        def add(name, data):
            info = zipfile.ZipInfo(target.stem + "/" + name)
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)

        for key, path in sorted(files.items()):
            assert not key.endswith((".gcode", ".log", ".msh", ".inp"))
            data = path.read_bytes()
            sums.append(hashlib.sha256(data).hexdigest() + "  " + key + "\n")
            add(key, data)
        add("SHA256SUMS.txt", "".join(sums).encode())
    verify(target)


def selected(root, *patterns):
    for pattern in patterns:
        for f in sorted(root.glob(pattern)):
            assert f.is_file()
            yield f.relative_to(root).as_posix(), f


def trial(root, dest):
    out = dest / "Check"
    out.mkdir(exist_ok=True, parents=True)
    trialfiles = {s + ".3mf": root / "Strips" / (s + ".3mf") for s in PRACTICE}
    trialfiles["README.md"] = root / "Check.md"
    trialfiles["Depth.3mf"] = root / "Tools" / "Depth.3mf"
    for name, file in trialfiles.items():
        shutil.copyfile(file, out / name)
    trialfiles.update(dict(selected(root, "Settings/0[234]-*.ini")))
    trialfiles.update({name: root / name for name in MANUAL})
    archive(dest, "Check", trialfiles)


def parts(root, kind):
    ext = "." + kind.lower()
    for name in COMMON:
        base = "F" if kind == "STEP" and name != "Hatch" else "Common"
        yield f"{kind}/Common/{name}{ext}", root / base / kind / (name + ext)
    for group in ("S", "L"):
        for k in (160, 161, 162, 163, 164):
            name = ("Keeper" if k == 162 else f"Keeper-{k}") + ext
            yield f"{kind}/{group}/{name}", root / group / kind / name
        for pilot in (36, 38, 40, 42):
            tag = group + str(pilot)
            for name in ("Cowl", "Frame", "Frame-13"):
                yield f"{kind}/{group}/{tag}/{name}{ext}", root / group / tag / kind / (name + ext)
    for folder in ("Strips", "Tools"):
        for f in sorted((root / folder / kind).glob("*" + ext)):
            yield f"{kind}/{folder}/" + f.name, f


def pack(root, dest):
    with (root / "Support.csv").open() as f:
        results = [r for r in csv.DictReader(f) if r["mode"] == "auto"]
    assert len(results) == 56 and all(
        float(r["support_cm3"]) == 0 and int(r["support_moves"]) == 0 for r in results
    )
    printset = dict(
        selected(
            root,
            "Plates/**/*.3mf",
            "Options/**/*.3mf",
            "Tools/*.3mf",
            "Checks/*.3mf",
            "Strips/*.3mf",
            "Settings/*.ini",
            "TestPhone/*.stl",
        )
    )
    assert {k for k in printset if k.endswith(".3mf")} == {r["path"] for r in results}
    printset.update({name: root / name for name in DOCS})
    printset["README.txt"] = HERE / "PRINT.txt"
    printset.update(dict(parts(root, "STL")))
    # Depth is already under Tools. The local reference in Strips links to it there.
    printset["Strips/README.md"] = root / "Strips" / "README.md"
    archive(dest, "PETG", printset)
    cad = dict(
        selected(
            root,
            "Assemblies/*/*.step",
            "Assemblies/*/Dimensions.csv",
            "TestPhone/*.step",
            "Tests/**/*.csv",
            "Tests/Flex/*.step",
            "Tools/Depth.csv",
        )
    )
    cad.update(dict(parts(root, "STEP")))
    cad.update({name: root / name for name in DOCS})
    cad["README.txt"] = HERE / "CAD.txt"
    assert len([k for k in cad if k.startswith("Assemblies/") and k.endswith(".step")]) == 6
    for name, path in selected(HERE, "flex/*.py", "flex/*.sh"):
        cad["Analysis/" + name] = path
    archive(dest, "CAD", cad)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--trial", action="store_true")
    args = p.parse_args()
    root, dest = args.root, args.dest
    dest.mkdir(parents=True, exist_ok=True)
    for name in MANUAL if args.trial else (*DOCS, "Select.html", "Placement.png"):
        shutil.copyfile(root / name, dest / name)
    trial(root, dest)
    if args.trial:
        return
    (root / "Strips" / "README.md").write_text(
        (root / "Check.md").read_text().replace("(Depth.3mf)", "(../Tools/Depth.3mf)")
    )
    pack(root, dest)
    paths = [p for p in dest.rglob("*") if p.is_file() and p.name != "SHA256SUMS.txt"]
    hashes = [
        hashlib.sha256(f.read_bytes()).hexdigest() + "  " + f.relative_to(dest).as_posix() + "\n"
        for f in sorted(paths)
    ]
    (dest / "SHA256SUMS.txt").write_text("".join(hashes))


if __name__ == "__main__":
    main()
