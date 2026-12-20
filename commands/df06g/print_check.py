"""Re-slice the actual production 3MF files. Diagnostic G-code stays outside the kits."""

import argparse
import csv
import hashlib
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "df06f"))
from slice_checks import scan


def jobs(root):
    for part in sorted((root / "Strips").glob("*.3mf")):
        yield part, "04-Frame" if part.stem.endswith("A") else "03-Drive"
    for part in sorted((root / "Plates").rglob("*.3mf")):
        yield part, part.stem
    for part in sorted((root / "Options").rglob("*.3mf")):
        yield part, part.stem
    for part in sorted((root / "Checks").glob("*.3mf")):
        yield part, "01-Solid" if part.stem == "Inserts" else "03-Drive"
    yield root / "Tools" / "Index.3mf", "02-Flat"
    if (root / "Tools" / "Depth.3mf").exists():
        yield root / "Tools" / "Depth.3mf", "02-Flat"


def slice_model(root, work, slicer, model, preset, automatic, threads):
    relative = model.relative_to(root)
    name = relative.as_posix()
    mark = "auto" if automatic else "off"
    gcode = work / mark / relative.with_suffix(".gcode")
    gcode.parent.mkdir(exist_ok=True, parents=True)
    settings = root / "Settings" / (preset + ".ini")
    args = shlex.split(slicer) + [
        "--threads",
        str(threads),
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
    ]
    if automatic:
        args += ["--support-material", "--support-material-auto"]
    args += ["--export-gcode", "--output", str(gcode), str(model)]
    digest = hashlib.sha256(settings.read_bytes() + model.read_bytes() + str(args).encode()).hexdigest()
    cache = gcode.with_suffix(".sha256")
    if not (gcode.exists() and cache.exists() and cache.read_text() == digest):
        with gcode.with_suffix(".log").open("w") as log:
            subprocess.run(args, stdout=log, stderr=subprocess.STDOUT, check=True)
    conf, data = scan(gcode)
    assert int(conf["support_material"]) == int(automatic)
    cache.write_text(digest)
    row = [name, mark, preset, conf["layer_height"], conf["brim_width"], *data, round(data[1] * 1.27, 3)]
    print(*row, flush=True)
    return row


def report(root, rows):
    with (root / "Support.csv").open("w", encoding="utf-8") as f:
        table = csv.writer(f, lineterminator="\n")
        table.writerow(
            [
                "path",
                "mode",
                "preset",
                "layer_mm",
                "brim_mm",
                "layers",
                "total_cm3",
                "support_cm3",
                "duration",
                "support_moves",
                "bridge_cm3",
                "grams_1p27",
            ]
        )
        table.writerows(rows)
    assert rows and all(row[7] == 0 and row[9] == 0 for row in rows), "inspect Support.csv"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--slicer", default="prusa-slicer")
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--both", action="store_true")
    params = parser.parse_args()
    modes = (True, False) if params.both else (True,)
    report(
        params.build,
        [
            slice_model(params.build, params.work, params.slicer, f, k, a, params.threads)
            for f, k in jobs(params.build)
            for a in modes
        ],
    )
