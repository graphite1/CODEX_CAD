"""Print only the five new pieces when reusing an intact F build."""

import sys
from pathlib import Path

import insert_model as g
from build import plate


def make(root):
    out = root / "Plates" / "FromF"
    plate(out, {"Hatch": root / "Common" / "STL" / "Hatch.stl"}, {"02-Flat": [("Hatch", 0, 0)]})
    for family in ("S", "L"):
        plate(
            out / family,
            {"Keeper": root / family / "STL" / "Keeper.stl"},
            {"01-Solid": [("Keeper", 0, 0), ("Keeper", 0, 55)]},
        )
        for d in g.PILOTS:
            spec = g.Plan(family, d)
            path = root / family / spec.code / "STL" / "Cowl.stl"
            plate(out / family / spec.code, {"Cowl": path}, {"03-Drive": [("Cowl", 0, 0)]})


if __name__ == "__main__":
    make(Path(sys.argv[1]))
