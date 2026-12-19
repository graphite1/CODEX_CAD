"""Make four ordinary model-only 3MF plates. No printer, heater or G-code data."""

import csv
import itertools
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
import trimesh as tm

layout = {
    "01-Solid": [
        ("Soft", 0, 6),
        ("Keeper", 74, 0),
        ("Keeper", 74, 51),
        ("Rotor", 130, 0),
        ("Rotor", 130, 43),
        ("Reset", 134, 86),
        ("Yoke", 9, 105),
        ("Follower", 80, 103),
    ],
    "02-Flat": [("Hatch", 0, 0), ("Release", 99, 12), ("Clip3", 94, 50), ("Left", 35, 81), ("Right", 97, 81)],
    "03-Drive": [("Cowl", 0, 33), ("Lift", 92, 0)],
    "04-Frame": [("Frame", 0, 0)],
}
TYPES = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>"""
RELS = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>"""


def build(root, layout=layout, destination=None):
    dest = destination if destination is not None else root / "Plates"
    dest.mkdir(parents=True, exist_ok=True)
    records = []
    for name, parts in layout.items():
        meshes = {f: tm.load_mesh(root / "STL" / (f + ".stl")) for f, x, y in parts}
        occupied = np.array(
            [[x, y, x + m.extents[0], y + m.extents[1]] for f, x, y in parts for m in (meshes[f],)]
        )
        size = occupied[:, 2:].max(axis=0)
        assert max(size) < 198
        for a, b in itertools.combinations(occupied, 2):
            assert max(np.maximum(b[:2] - a[2:], a[:2] - b[2:])) > 10
        dx, dy = (220 - size) / 2
        data = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
            '<metadata name="Title">KC-S603 F ' + name + "</metadata><resources>",
        ]
        items = []
        for j, (f, x, y) in enumerate(parts, 1):
            m = meshes[f]
            assert m.is_volume and np.abs(m.bounds[0]).max() < 0.001
            data.append(f'<object id="{j}" type="model" name="{escape(f)}"><mesh><vertices>')
            data.extend(f'<vertex x="{u:.7f}" y="{v:.7f}" z="{w:.7f}"/>' for u, v, w in m.vertices)
            data.append("</vertices><triangles>")
            data.extend(f'<triangle v1="{u:d}" v2="{v:d}" v3="{w:d}"/>' for u, v, w in m.faces)
            data.append("</triangles></mesh></object>")
            items.append(f'<item objectid="{j}" transform="1 0 0 0 1 0 0 0 1 {dx + x:.5f} {dy + y:.5f} 0"/>')
            records.append([name, f, j, *np.round([dx + x, dy + y, *m.extents], 4)])
        data.extend(["</resources><build>", *items, "</build></model>"])
        fn = dest / (name + ".3mf")
        with zipfile.ZipFile(fn, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for p, q in [
                ("[Content_Types].xml", TYPES),
                ("_rels/.rels", RELS),
                ("3D/3dmodel.model", "".join(data)),
            ]:
                z.writestr(p, q)
        # Reimport all transforms and triangles. Compare by ordered volume.
        from xml.etree import ElementTree as ET

        with zipfile.ZipFile(fn) as z:
            assert z.testzip() is None
            xml = ET.fromstring(z.read("3D/3dmodel.model"))
        seen = []
        for j, ob in enumerate(xml.findall(".//{*}object")):
            i = xml.find(".//{*}item[@objectid='" + ob.get("id") + "']")
            matrix = np.fromstring(i.get("transform"), sep=" ").reshape(4, 3)
            assert np.allclose(matrix[:3, :], np.eye(3))
            v = np.asarray([[float(r.get(a)) for a in "xyz"] for r in ob.findall(".//{*}vertex")])
            tri = np.asarray(
                [[int(r.get(a)) for a in ["v1", "v2", "v3"]] for r in ob.findall(".//{*}triangle")]
            )
            seen.append(tm.Trimesh(v + matrix[3], tri, process=False))
            assert np.allclose(seen[-1].bounds[0], [dx + parts[j][1], dy + parts[j][2], 0.0], atol=0.001)
        assert len(seen) == len(parts) and all(t.is_volume for t in seen)
        assert np.allclose(
            sorted(t.volume for t in seen), sorted(meshes[f].volume for f, x, y in parts), rtol=0.0001
        )
        print(name, len(parts), size.round(3), flush=True)
    with ((destination if destination is not None else root) / "Plates.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(["plate", "stl", "index", "x_min_mm", "y_min_mm", "x_size_mm", "y_size_mm", "height_mm"])
        w.writerows(records)


def standard(root):
    build(root)
    build(
        root, {"02-Flat": [("Hatch", 0, 0), ("Left", 0, 82), ("Right", 56, 82)]}, destination=root / "FromE"
    )


if __name__ == "__main__":
    standard(Path(sys.argv[1]))
