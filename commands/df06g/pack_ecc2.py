"""Package audited projects and only the two CC2-specific native slices selected by the user."""

import csv
import hashlib
import io
import json
import shutil
import sys
import zipfile
from pathlib import Path

from elegoo import MAIN, STANDARD, TRIAL, source
from release import verify

HERE = Path(__file__).resolve().parent
FILES = ("Viewer.html", "Plate.png", "Guide.pdf")
LABEL = "KC-S603-G5-ECC2"
CODE = {TRIAL: "Gcode/00-Check-5x5.gcode", STANDARD: "Gcode/01-KC-S603-G5-A46-B46.gcode"}
OTHER = {f"A{i}-B{j}" for i in range(44, 48) for j in range(44, 48) if (i, j) != (46, 46)}
OPTIONS = {"Clip45", "Arms-Soft", *(f"Keeper-{n}" for n in (160, 161, 163, 164))}


def readcsv(filepath):
    with filepath.open() as f:
        return list(csv.DictReader(f))


def write(folder, stem, items):
    target = folder / (stem + ".zip")
    temp = folder / (stem + ".zip.part")
    manifest = []
    with zipfile.ZipFile(temp, "w") as z:

        def put(name, data):
            info = zipfile.ZipInfo(stem + "/" + name, date_time=(2026, 12, 20, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            method = zipfile.ZIP_STORED if name.endswith((".3mf", ".pdf", ".png")) else zipfile.ZIP_DEFLATED
            z.writestr(info, data, compress_type=method, compresslevel=4)

        for path, src in sorted(items.items()):
            assert (
                not path.startswith("/")
                and ".." not in path
                and not path.endswith((".log", ".bak", ".tmp", ".inp", ".msh"))
            )
            data = src.read_bytes()
            assert data and b"/workspace/" not in data and b"sediment://" not in data, path
            manifest.append(hashlib.sha256(data).hexdigest() + "  " + path + "\n")
            put(path, data)
        put("SHA256SUMS.txt", "".join(manifest).encode())
    temp.replace(target)
    verify(target)
    return target


def check_variants(files):
    # Ensure that choosing B never changes the frame, and choosing A never changes the cowl.
    hashes = {}
    for name, path in files.items():
        a, b = name.split("-")
        with zipfile.ZipFile(path) as z:
            cfg = z.read("Metadata/model_settings.config")
            assert b'key="bridge_angle" value="25"' in cfg and (a + " " + b).encode() in cfg
            assert b'key="plater_id" value="1"' in cfg
            data = {
                k: hashlib.sha256(z.read(k)).hexdigest() for k in z.namelist() if k.startswith("3D/Objects/")
            }
            assert len(data) == 16
            for f, digest in data.items():
                k = (f, a if "Frame_" in f else b if "Cowl_" in f else "common")
                assert hashes.setdefault(k, digest) == digest, (name, k)
    assert len(hashes) == 22 and len(files) == 16
    for part in ("Frame_", "Cowl_"):
        assert len({v for (k, tag), v in hashes.items() if part in k}) == 4


def print_set(root, paths, dest):
    data = root / "ECC2"
    test = data / "Tests"
    for name in FILES:
        shutil.copyfile(data / name, dest / name)
    items = {f: dest / f for f in FILES}
    items["START.txt"] = HERE / "START-G5.txt"
    for job, entry in CODE.items():
        items["3MF/" + job + ".3mf"] = dest / (job + ".3mf")
        items[entry] = paths / job / "plate_1.gcode"
        stats = json.loads((paths / job / "result.json").read_text())
        assert (
            stats["return_code"] == 0
            and len(stats["sliced_plates"]) == 1
            and not stats["sliced_plates"][0]["warning_message"]
        )
    assert {k for k in items if k.endswith(".gcode")} == set(CODE.values())
    info = readcsv(test / "Toolpaths.csv")
    assert len(info) == 2
    for row in info:
        code = items[CODE[row["plate"]]].read_bytes()
        assert all(
            x in code
            for x in (
                b"CC2_START_GCODE",
                b"CC2_END_GCODE",
                b"M109 S250",
                b"M190 S70 A",
                b"; enable_support = 0",
                b"; nozzle_diameter = 0.4",
                b"; printer_settings_id = Elegoo Centauri Carbon 2 0.4 nozzle",
                b"; total filament used [g] = " + row["g"].encode(),
                b"; estimated printing time (normal mode) = " + row["time"].encode(),
            )
        )
        assert (
            row["support_moves"] == "0" and float(row["bbox_gap_mm"]) >= 3 and float(row["bed_edge_mm"]) >= 4
        )
    spans = readcsv(test / "Spans.csv")
    assert len(spans) == 21 and all(r["detached_sections_over_0.002_mm2"] == "0" for r in spans)
    assert max(float(r["longest_external_bridge_gap_mm"]) for r in spans) <= 12.0
    assert max(float(r["longest_external_bridge_gap_mm"]) for r in spans if r["object"] == "09-Hatch") < 1
    assert len(readcsv(test / "Bores.csv")) == 44 and len(readcsv(test / "PilotPaths.csv")) == 19
    assert {p.stem for p in (data / "Bores").glob("*.3mf")} == OTHER
    assert {p.stem for p in (data / "Options").glob("*.3mf")} == OPTIONS
    check_variants(
        {"A46-B46": dest / (STANDARD + ".3mf"), **{f.stem: f for f in (data / "Bores").glob("*.3mf")}}
    )
    for name in ("Options", "Bores"):
        for f in (data / name).glob("*.3mf"):
            items[name + "/" + f.name] = f
    for f in ("Placement", "Toolpaths", "Spans", "PilotPaths"):
        items["Checks/" + f + ".csv"] = test / (f + ".csv")
    f = write(dest, LABEL, items)
    # Check the nested files *after* putting them in the distribution ZIP.
    with zipfile.ZipFile(f) as z:
        for k in items:
            if k.endswith(".3mf"):
                with zipfile.ZipFile(io.BytesIO(z.read(LABEL + "/" + k))) as project:
                    assert not project.testzip()
                    settings = json.loads(project.read("Metadata/project_settings.config"))
                    assert (
                        settings["printer_model"] == "Elegoo Centauri Carbon 2"
                        and settings["enable_support"] == "0"
                    )


def design_set(root, analysis, dest):
    work = root / "ECC2"
    files = {"README.txt": HERE / "CAD-G5.txt"}
    for f in (work / "Assembly").glob("*.step"):
        files["Assembly/" + f.name] = f
    files["Assembly/Dimensions.csv"] = work / "Assembly" / "Dimensions.csv"
    for part in sorted({item[0] for item in MAIN}):
        stl = source(root, part, 46, 46)
        folder = stl.parent.parent if part in ("Keeper", "Frame", "Cowl", "Hatch") else root / "F"
        files["STL/" + part + ".stl"] = stl
        files["STEP/" + part + ".step"] = folder / "STEP" / (part + ".step")
    for n in ("160", "161", "163", "164"):
        for fmt in ("STEP", "STL"):
            filename = "Keeper-" + n + "." + fmt.lower()
            files[f"Options/{fmt}/{filename}"] = root / "L" / fmt / filename
    for opt in ("Left-Soft", "Right-Soft", "Clip45"):
        for fmt in ("STEP", "STL"):
            filename = opt + "." + fmt.lower()
            files[f"Options/{fmt}/{filename}"] = root / "F" / fmt / filename
    for n in ("44", "45", "47"):
        for part, letter in (("Frame", "A"), ("Cowl", "B")):
            for fmt in ("STEP", "STL"):
                filename = part + "." + fmt.lower()
                files[f"Bores/{letter}{n}/{filename}"] = root / "L" / ("L" + n) / fmt / filename
    for sub, path in (("Trials", work / "Trials"), ("Tools", work / "Tools"), ("Tools", root / "Tools")):
        for fmt in ("STEP", "STL"):
            for f in (path / fmt).glob("*." + fmt.lower()):
                if path == root / "Tools" and not f.stem.startswith("Index"):
                    continue
                files[sub + "/" + f.name] = f
    for ext in ("step", "stl"):
        files["TestPhone/Trial-14." + ext] = root / "TestPhone" / ("Trial-14." + ext)
    files["Tools/Depth.csv"] = work / "Tools" / "Depth.csv"
    files["Tests/Support.csv"] = work / "Support.csv"
    files["Tests/BridgeAngles.csv"] = HERE / "BridgeAngles.csv"
    for f in (work / "Tests").glob("*.csv"):
        files["Tests/" + f.name] = f
    for f in (root / "Tests" / "L").glob("Cam*.csv"):
        files["Tests/" + f.name] = f
    for f in (root / "Tests" / "Flex").glob("FromF-*.csv"):
        files["Tests/" + f.name] = f
    for case in ("L46", "L46wide", "L47", "L46_coarse"):
        files["Flex/" + case + ".csv"] = analysis / (case + ".csv")
        if not case.endswith("_coarse"):
            files["Flex/" + case + ".step"] = analysis / (case + ".step")
    for f in (HERE / "flex").iterdir():
        if f.suffix in (".py", ".sh"):
            files["Flex/Source/" + f.name] = f
    assert len(readcsv(work / "Support.csv")) == 14
    assert all(
        float(r["support_cm3"]) == 0 and int(r["support_moves"]) == 0 for r in readcsv(work / "Support.csv")
    )
    assert len(readcsv(work / "Tests" / "Phone.csv")) == 24
    assert len(readcsv(work / "Tests" / "Access.csv")) == 13
    assert sum(int(r["bbox_checks"]) for r in readcsv(work / "Tests" / "Sweep.csv")) == 2399
    assert len([n for n in files if n.startswith("STEP/")]) == 14
    assert len([n for n in files if n.startswith("Assembly/") and n.endswith(".step")]) == 3
    write(dest, STANDARD + "-CAD", files)


def sums(dest):
    paths = [f for f in dest.iterdir() if f.is_file() and f.name != "SHA256SUMS.txt"]
    assert not any(f.name.endswith(".part") for f in paths)
    (dest / "SHA256SUMS.txt").write_text(
        "".join(hashlib.sha256(f.read_bytes()).hexdigest() + "  " + f.name + "\n" for f in sorted(paths))
    )


if __name__ == "__main__":
    mode = sys.argv[1]
    root, artifacts, dest = map(Path, sys.argv[2:])
    if mode == "print":
        print_set(root, artifacts, dest)
    elif mode == "cad":
        design_set(root, artifacts, dest)
    elif mode == "hash":
        sums(dest)
    else:
        raise ValueError(mode)
