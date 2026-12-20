"""Sample diagnostic PrusaSlicer 2.9.2 toolpaths, not physical bore sizes.

Run after print_check.py. Use the actual 3MF transforms and center layer nearest
each axis. Check material paths across the blind floor and sample the free span at
three points along each bore. Only valid with unrotated plates and the supplied
absolute-E Marlin settings (no arc fitting). No machine code is distributed.
"""

import csv
import math
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import trimesh

import hardware
import insert_model as g


def plate_shift(path, name):
    with ZipFile(path) as f:
        model = ET.fromstring(f.read("3D/3dmodel.model"))
    obj = model.find(f".//{{*}}object[@name='{name}']")
    assert obj is not None, (path, name)
    obj_id = obj.get("id")
    item = model.find(f".//{{*}}item[@objectid='{obj_id}']")
    a = np.fromstring(item.get("transform"), sep=" ").reshape(4, 3)
    assert np.allclose(a[:3], np.eye(3)) and a[3, 2] == 0
    return a[3]


def slices(file):
    data = file.read_bytes()
    assert b"PrusaSlicer 2.9.2" in data[:150] and b"\nM82" in data and b"\nM83" not in data
    offsets = {}
    for m in re.finditer(rb"\n;Z:([.\d]+)\n;HEIGHT:([.\d]+)", data):
        ztop, h = map(float, m.groups())
        offsets[ztop - h / 2] = m.end()
    return data, offsets


def layer(data, offset):
    # XY and E begin at the first travel/retraction of each layer. WIDTH is
    # modal and is not always repeated at a layer change.
    def number(i):
        return float(data[i : data.index(b"\n", i)])

    width = number(data.rindex(b";WIDTH:", 0, offset) + 7)
    end = data.find(b";LAYER_CHANGE", offset)
    x = y = e = None
    lines = []
    for line in data[offset:end].splitlines():
        if line.startswith(b";WIDTH:"):
            width = float(line[7:])
        elif line.startswith(b"G92 E0"):
            e = 0.0
        elif line.startswith(b"G1 "):
            a, b, c = x, y, e
            for field in line[3:].split():
                if field.startswith(b";"):
                    break
                if field.startswith(b"X"):
                    x = float(field[1:])
                elif field.startswith(b"Y"):
                    y = float(field[1:])
                elif field.startswith(b"E"):
                    e = float(field[1:])
            if None not in (a, b, c) and (a != x or b != y) and e > c:
                lines.append([a, b, x, y, width])
    assert lines
    return np.array(lines)


def spans(paths, k, d):
    # Intersect deposited XY line segments with a line normal to axis k.
    a, b = paths[:, k], paths[:, k + 2]
    keep = (a > d) != (b > d)
    f = (d - a[keep]) / (b[keep] - a[keep])
    s = paths[keep, 1 - k]
    t = paths[keep, 3 - k]
    return s + (t - s) * f, paths[keep, 4]


def sample(paths, center, direction, depth, through):
    k = int(abs(direction[1]))
    axial = center[k]
    sign = direction[k]
    free = []
    for frac in (0.25, 0.5, 0.75):
        dist, w = spans(paths, k, axial + depth * sign * frac)
        offset = dist - center[1 - k]
        assert min(abs(offset)) > 1.65
        gap = abs(offset) - w / 2
        free.append(min(gap[offset > 0]) + min(gap[offset < 0]))
    counts = []
    if not through:
        for delta in (-0.8, 0, 0.8):
            dist, w = spans(paths, 1 - k, center[1 - k] + delta)
            approach = (dist - axial) * sign - depth
            counts.append(np.count_nonzero((approach > 0) & (approach < 1.07)))
    return free, int(min(counts)) if counts else ""


def run(root, diag, partial=False):
    results = []
    for group in ("S", "L"):
        tasks = []
        for letter in ("A", "B"):
            name = group + letter
            path = root / "Strips" / (name + ".3mf")
            shift = plate_shift(path, name)
            seats = []
            for i, d in enumerate(g.PILOTS):
                plan = g.Plan(group, d)
                through = letter == "B"
                depth = plan.ear - g.keeper.EAR if through else plan.depth
                seats.append((plan, letter, shift + [17 + 13 * i, 0, 5.75], (0, 1, 0), depth, through))
            tasks.append((name, path, seats))
        rot = trimesh.transformations.rotation_matrix(math.pi / 2 - math.atan(g.shell.ANGLE), [1, 0, 0])
        shell = trimesh.load_mesh(root / "Assemblies" / group / "Free_Cowl.stl")
        origin = shell.apply_transform(rot).bounds[0]
        for d in g.PILOTS:
            plan = g.Plan(group, d)
            for name in ("Frame", "Frame-13", "Cowl", "Cowl-FromF"):
                driver = name.startswith("Cowl")
                directory = root / "Plates"
                if name == "Frame-13":
                    directory /= "Thin"
                if name == "Cowl-FromF":
                    directory /= "FromF"
                path = directory / group / plan.code / ("03-Drive.3mf" if driver else "04-Frame.3mf")
                shift = plate_shift(path, "Cowl" if driver else name)
                seats = []
                for j in hardware.joints(plan):
                    if j.host != name.split("-")[0]:
                        continue
                    point = np.array(j.center)
                    if driver:
                        point = rot[:3, :3] @ point - origin
                    else:
                        point += [46.24, 19.22, 8.0]
                    seats.append((plan, j.name, point + shift, j.vector, j.depth, driver))
                tasks.append((name, path, seats))
        for name, path, seats in tasks:
            code = diag / "auto" / path.relative_to(root).with_suffix(".gcode")
            if partial and not code.with_suffix(".sha256").is_file():
                continue
            assert code.with_suffix(".sha256").is_file(), code
            buf, zs = slices(code)
            cache = {}
            for plan, seat, center, vector, depth, through in seats:
                z = min(zs, key=lambda key: abs(key - center[2]))
                assert abs(z - center[2]) < 0.08
                if z not in cache:
                    cache[z] = layer(buf, zs[z])
                free, cap = sample(cache[z], center, vector, depth, through)
                results.append(
                    [
                        plan.code,
                        name,
                        seat,
                        plan.bore,
                        round(z, 4),
                        round(z - center[2], 5),
                        *[round(float(n), 4) for n in free],
                        cap,
                    ]
                )
            print(name, plan.code, results[-1][6:], flush=True)
    if not partial:
        assert len(results) == 192
    gaps = [r[6:9] for r in results]
    dev = np.abs(np.array(gaps) - np.array([r[3] for r in results])[:, None])
    count = min(r[-1] for r in results if r[-1] != "")
    print(
        "paths",
        len(results),
        "min floor crossings",
        count,
        "max idealized span deviation",
        dev.max(),
        flush=True,
    )
    assert count >= 2 and dev.max() < 0.12
    if not partial:
        with (root / "Tests" / "Paths.csv").open("w") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(
                [
                    "variant",
                    "part",
                    "seat",
                    "pilot_mm",
                    "sampled_z_mm",
                    "offset_z_mm",
                    "span_25_mm",
                    "span_50_mm",
                    "span_75_mm",
                    "min_floor_paths",
                ]
            )
            w.writerows(results)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), "--partial" in sys.argv)
