"""Create and reopen the CC2 projects off-line. No automatic transfer to a printer.

Use the output of ecc2.py as root. Pass the installed ELEGOO Slicer executable
and its resources/profiles/Elegoo directory, followed by a new staging folder.
"""

import argparse
from pathlib import Path

from elegoo import STANDARD, TRIAL, project, slice_file
from optional_ecc2 import create
from tray_view import draw
from verify_project import make


def generate(root, slicer, profiles, staging):
    work = root / "ECC2"
    jobs = work / "Elegoo"
    for trial in (True, False):
        f = project(root, jobs, slicer, profiles, trial)
        draw(f.parent)
        make(jobs, staging, f.stem)
        slice_file(slicer, staging / f.name, work / "Native" / f.stem)
    for a in range(44, 48):
        for b in range(44, 48):
            if (a, b) != (46, 46):
                alt = project(root, jobs, slicer, profiles, a=a, b=b)
                make(jobs, work / "Bores", alt.stem)
    create(root, slicer, profiles)
    assert all((staging / (name + ".3mf")).is_file() for name in (TRIAL, STANDARD))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "slicer", "profiles", "staging"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    generate(args.root.resolve(), args.slicer.resolve(), args.profiles.resolve(), args.staging.resolve())
