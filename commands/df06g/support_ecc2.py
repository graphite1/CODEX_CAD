"""Optional independent overhang check using PrusaSlicer 2.9.2. No printer code released."""

import sys
from pathlib import Path

from print_check import report, slice_model


def projects():
    for name, setting in (("Trials/5A", "04-Frame"), ("Trials/5B", "03-Drive"), ("Tools/Depth", "02-Flat")):
        yield "ECC2/" + name, setting
    for folder, stem in (("Tools", "Index"), ("Plates", "02-Flat"), ("Plates/L", "01-Solid")):
        yield folder + "/" + stem, ("02-Flat" if stem == "Index" else stem)
    for n in (46, 47, 44, 45):
        for name in ("04-Frame", "03-Drive"):
            yield f"ECC2/Input/L{n}/" + name, name


if __name__ == "__main__":
    root, work = map(Path, sys.argv[1:3])
    rows = [
        slice_model(root, work, sys.argv[3], root / (name + ".3mf"), setting, True, 1)
        for name, setting in projects()
    ]
    report(root / "ECC2", rows)
