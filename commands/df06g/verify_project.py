"""Validate the native ECC2 3MF, including production-extension builds, against staged solids."""

import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import trimesh

from elegoo import CHECK, DT, FILAMENT, MACHINE, MAIN, STANDARD, TRIAL, params

CACHE = {}
P = "{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}"
PNG = ("plate_1.png", "plate_1_small.png")


def finish(f, target, thumbdir):
    target.parent.mkdir(exist_ok=True, parents=True)
    with (
        zipfile.ZipFile(f) as src,
        zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z,
    ):
        for path in src.namelist():
            if path in ("Metadata/" + n for n in PNG):
                continue
            data = src.read(path)
            if path == "3D/3dmodel.model":
                data = data.replace(
                    b'<metadata name="Title"></metadata>',
                    f'<metadata name="Title">{target.stem}</metadata>'.encode(),
                )
            z.writestr(path, data)
        for n in PNG:
            z.writestr("Metadata/" + n, (thumbdir / n).read_bytes())


def check_mesh(data, source, off, objectid):
    orig = source.read_bytes()
    key = hashlib.sha256(data).digest(), hashlib.sha256(orig).digest()
    assert f'<object id="{objectid}"'.encode() in data
    if key not in CACHE:
        v = np.array(re.findall(rb'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', data), float)
        f = np.array(re.findall(rb'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', data), int)
        mesh = trimesh.Trimesh(v, f, process=False)
        assert mesh.is_watertight and mesh.is_volume and mesh.body_count == 1 and mesh.unique_faces().all(), (
            source
        )
        ref = np.frombuffer(orig, dtype=DT, offset=84)["v"]
        assert len(ref) == len(f) and np.isfinite(v).all()
        # Slicer recentres the local coordinates but preserves indexed faces in input order.
        assert np.abs(v[f] - mesh.bounds[0] - ref).max() < 0.0001, source
        CACHE[key] = (mesh.bounds, len(f))
    bounds, count = CACHE[key]
    assert np.abs(bounds[0] + off).max() < 0.0001, (source, bounds, off)
    return count


def translate(e):
    t = np.array(e.attrib["transform"].split(), float)
    assert len(t) == 12 and np.allclose(t[:9], np.eye(3).ravel())
    return t[9:]


def verify(path, work, layout):
    objs = json.loads((work / "plate.json").read_text())["plates"][0]["objects"]
    assert len(objs) == len(layout)
    with zipfile.ZipFile(path) as z:
        assert not z.testzip() and len(z.namelist()) == len(set(z.namelist()))
        for f in z.namelist():
            assert ".." not in f and not f.endswith("gcode")
            if not f.endswith((".model", ".png")):
                assert b"/workspace/" not in z.read(f)
        for n in PNG:
            assert z.read("Metadata/" + n).startswith(b"\x89PNG")
        settings = json.loads(z.read("Metadata/project_settings.config"))
        assert settings["printer_settings_id"] == MACHINE and settings["filament_settings_id"] == [FILAMENT]
        for k, val in {
            "enable_support": "0",
            "enable_prime_tower": "0",
            "print_sequence": "by layer",
            "curr_bed_type": "Textured PEI Plate",
            "nozzle_diameter": ["0.4"],
            "filament_type": ["PETG"],
            "filament_diameter": ["1.75"],
            "nozzle_temperature": ["250"],
            "nozzle_temperature_initial_layer": ["250"],
            "textured_plate_temp": ["70"],
            "textured_plate_temp_initial_layer": ["70"],
            "initial_layer_print_height": "0.2",
            "printable_area": ["0x0", "256x0", "256x256", "0x256"],
            "bed_exclude_area": ["246x0", "256x0", "256x20", "246x20"],
        }.items():
            assert settings[k] == val, (k, settings[k])
        model = ET.fromstring(z.read("3D/3dmodel.model"))
        assert model.attrib["unit"] == "millimeter"
        items = model.findall("{*}build/{*}item")
        defs = {x.get("id"): x for x in model.findall("{*}resources/{*}object")}
        cfg = ET.fromstring(z.read("Metadata/model_settings.config"))
        meta = {x.get("id"): x for x in cfg.findall("object")}
        assert len(cfg.findall("plate")) == 1 and len(cfg.findall("plate/model_instance")) == len(layout)
        assert len(items) == len(meta) == len(defs) == len(layout)
        total = 0
        for i, (item, (name, x, y, _), obj) in enumerate(zip(items, layout, objs), 1):
            assert item.get("printable") == "1"
            oid = item.get("objectid")
            source = Path(obj["path"])
            assert source.stem == f"{i:02}-{name}"
            (component,) = defs[oid].findall("{*}components/{*}component")
            props = {m.get("key"): m.get("value") for m in meta[oid].findall("metadata")}
            assert props["name"] == source.stem + "_1" and props["extruder"] == "1"
            assert not any(map(int, meta[oid].find("part/mesh_stat").attrib.values()))
            for key, val in params(name).items():
                assert props[key] == val, (source, key, props[key], val)
            off = translate(item) + translate(component) - np.array([x, y, 0.0])
            data = z.read(component.get(P + "path").lstrip("/"))
            total += check_mesh(data, source, off, component.get("objectid"))
        print("3MF", path.name, len(items), total, flush=True)
        return total


def make(job, dest, name):
    folder = job / name
    target = dest / (name + ".3mf")
    trial = name == TRIAL
    finish(folder / target.name, target, job / (TRIAL if trial else STANDARD))
    verify(target, folder, CHECK if trial else MAIN)


if __name__ == "__main__":
    root, dest = map(Path, sys.argv[1:3])
    for s in sys.argv[3:]:
        make(root, dest, s)
