"""Check the optional assembly tools alone and as a pair. No printer operations."""

import argparse
import csv
import shlex
import subprocess
from pathlib import Path

from layer_checks import inspect
from slice_checks import scan


def check(root, work, slicer):
    base = root / "Tools"
    settings = root / "Settings" / "02-Flat.ini"
    work.mkdir(exist_ok=True, parents=True)
    out = []
    for f in sorted((base / "STL").glob("*.stl")):
        results, _ = inspect(f)
        assert results[4] == 0
        print(*results, flush=True)
    for f in [base / "Index.3mf", *sorted((base / "STL").glob("*.stl"))]:
        path = work / (f.stem + ".gcode")
        command = shlex.split(slicer) + [
            "--threads",
            "1",
            "--load",
            str(settings),
            "--gcode-flavor",
            "marlin",
            "--filament-diameter",
            "1.75",
            "--nozzle-diameter",
            ".4",
            "--filament-type",
            "PETG",
            "--dont-arrange",
            "--center",
            "110,110",
            "--bed-shape",
            "0x0,220x0,220x220,0x220",
            "--support-material",
            "--support-material-auto",
        ]
        if f.suffix == ".stl":
            command += ["--brim-width", "0"]
        with path.with_suffix(".log").open("w") as log:
            subprocess.run(
                command + ["--export-gcode", "--output", str(path), str(f)],
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
            )
        conf, rec = scan(path)
        assert conf["support_material"] == "1" and conf["layer_height"] == "0.15"
        row = [f.stem, conf["brim_width"], *rec]
        print(*row, flush=True)
        out.append(row)
    assert len(out) == 3
    with (base / "IndexPrint.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "name",
                "brim_mm",
                "layers",
                "filament_cm3",
                "support_cm3",
                "duration",
                "support_moves",
                "bridge_cm3",
            ]
        )
        w.writerows(out)
    assert all(row[-2] == 0 for row in out), out


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("root", type=Path)
    args.add_argument("work", type=Path)
    args.add_argument("--slicer", default="prusa-slicer")
    check(**vars(args.parse_args()))
