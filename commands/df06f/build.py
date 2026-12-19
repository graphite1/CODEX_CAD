"""Build the KC-S603 F model and run the geometry checks in a new directory."""

import argparse
import subprocess
import sys
from pathlib import Path

STAGES = [
    ("kc_s603",),
    ("test_phone",),
    ("test_bridge",),
    ("plates",),
    ("slicer_presets",),
    ("envelope",),
    ("check_kc", "--solid"),
    ("check_keeper",),
    ("check_joints",),
    ("check_kc_fit",),
    ("check_kc_keys",),
    ("check_kc_assembly",),
    ("check_mount_mk6r",),
    ("check_rims",),
    ("check_fasteners",),
    ("alignment",),
    ("check_closure",),
    ("check_access",),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    root = args.destination.resolve()
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        parser.error("Choose an empty build directory to avoid overwriting an existing design")
    for module, *opts in STAGES:
        print("Running", module, flush=True)
        script = Path(__file__).resolve().with_name(module + ".py")
        subprocess.run([sys.executable, str(script), str(root), *opts], check=True)


if __name__ == "__main__":
    main()
