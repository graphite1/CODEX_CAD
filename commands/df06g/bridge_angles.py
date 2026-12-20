"""Compare the maximum unsupported lengths across the rotated Hatch in one native slice."""

import csv
import json
import sys
from pathlib import Path

from elegoo import project, run, save, slice_file
from spans import inspect


def compare(root, slicer, profiles):
    layout = [("Hatch", x, y, True) for y in (30.0, 140.0) for x in (10.0, 94.0, 178.0)]
    work = root / "ECC2"
    f = project(root, work / "Elegoo", slicer, profiles, option=("angle", layout))
    folder = f.parent
    d = json.loads((folder / "plate.json").read_text())
    angles = (90, 80, 71, 25, 10, 0)
    for value, item in zip(angles, d["plates"][0]["objects"], strict=True):
        item["print_params"]["bridge_angle"] = str(value)
    save(folder / "compare.json", d)
    run(
        slicer,
        folder,
        [
            "--load-settings",
            "machine.json;process.json",
            "--load-filaments",
            "filament.json",
            "--load-assemble-list",
            "compare.json",
            "--export-3mf",
            "compare.3mf",
        ],
    )
    slice_file(slicer, folder / "compare.3mf", work / "Native" / "angle")
    rows = list(inspect(work, "angle", work / "Native"))
    with (work / "Tests" / "BridgeAngles.csv").open("w") as dest:
        w = csv.writer(dest, lineterminator="\n")
        w.writerow(["part", "angle_degrees", "orientation_on_bed", "longest_sampled_gap_mm", "layer_z_mm"])
        for angle, row in sorted(zip(angles, rows, strict=True)):
            w.writerow(["Hatch", angle, "CCW90", *row[4:]])
    assert min(zip(angles, rows, strict=True), key=lambda v: v[1][4])[0] == 25


if __name__ == "__main__":
    compare(*(Path(arg).resolve() for arg in sys.argv[1:]))
