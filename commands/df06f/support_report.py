"""Join the 3MF placements, standalone slices, and plate measurements. No G-code is written.
Optional second directory is the expanded KC-S603 E release with Slice.csv and PlateSlice.csv.
"""

import csv
import sys
from collections import Counter
from pathlib import Path


def read(root, name):
    with (root / (name + ".csv")).open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def check(root, previous=None):
    parts = Counter(o["stl"] for o in read(root, "Plates"))
    assert sum(parts.values()) == 16 and len(parts) == 14
    rows = read(root, "AutoCheck")
    runs = {(r["mode"], r["name"]): r for r in rows}
    assert len(rows) == len(runs) == 12
    for rec in rows:
        assert int(rec["support_auto"]) == int(rec["mode"] != "off")
        assert float(rec["support_cm3"]) == 0 and int(rec["support_moves"]) == 0, rec
    release = read(root, "PlateSlice")
    assert len(release) == 4
    for r in release:
        assert float(r["support_cm3"]) == 0
        name = r["plate"]
        for mode in ("auto", "off"):
            val = runs[mode, name]
            assert abs(float(val["filament_cm3"]) - float(r["total_cm3"])) < 0.003, (name, mode, val)
            assert val["time_estimate"] == r["duration"], (name, mode, val)
    tests = read(root, "Slice")
    assert {r["name"] for r in tests} == {r["part"] for r in read(root, "LayerAudit")}
    assert all(int(t["support_auto"]) and int(t["support_moves"]) == 0 for t in tests)
    assert all(int(t["islands"]) == 0 for t in read(root, "LayerAudit"))
    assert all(int(r["model_paths"]) >= 3 and int(r["support_paths"]) == 0 for r in read(root, "Paths"))
    assert len(read(root, "Paths")) == 22
    bridges = read(root, "Bridges")
    assert len(bridges) == 3 and min(int(x["paths"]) for x in bridges) >= 10
    jigs = read(root / "Tools", "IndexPrint")
    assert len(jigs) == 3 and all(float(x["support_cm3"]) == 0 and int(x["support_moves"]) == 0 for x in jigs)
    # E had a single piece for the lifting rack, follower and yoke.
    groups = {
        "Frame": ["Frame"],
        "Cowl": ["Cowl"],
        "Left": ["Left"],
        "Right": ["Right"],
        "Lift": ["Lift", "Yoke", "Follower"],
        "Hatch": ["Hatch"],
    }

    def totals(src, names):
        index = {e["name"]: e for e in read(src, "Slice")}
        return [
            round(sum(float(index[name][key]) for name in names), 5)
            for key in ["filament_cm3", "support_cm3"]
        ]

    def set_totals(src):
        group = read(src, "PlateSlice")
        return [round(sum(float(r[key]) for r in group), 5) for key in ["total_cm3", "support_cm3"]]

    with (root / "Support.csv").open("w") as fp:
        w = csv.writer(fp)
        w.writerow(
            [
                "scope",
                "E_component",
                "F_components",
                "E_filament_cm3",
                "E_support_cm3",
                "F_filament_cm3",
                "F_support_cm3",
            ]
        )
        for before, after in groups.items():
            w.writerow(
                [
                    "single_no_brim",
                    before,
                    "+".join(after),
                    *(totals(previous, [before]) if previous else ["", ""]),
                    *totals(root, after),
                ]
            )
        w.writerow(
            [
                "four_plates_with_brims",
                "14",
                "16",
                *(set_totals(previous) if previous else ["", ""]),
                *set_totals(root),
            ]
        )
    print(
        len(tests),
        "printer geometries,",
        len(parts),
        "standard meshes,",
        sum(parts.values()),
        "placed pieces,",
        sum(int(t["slices"]) for t in read(root, "LayerAudit")),
        "mesh samples,",
        len(rows),
        "plate runs,",
        set_totals(root),
    )


if __name__ == "__main__":
    check(*map(Path, sys.argv[1:]))
