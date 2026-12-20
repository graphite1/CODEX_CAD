"""Optional replacements, never included on the 16-part standard bed."""

import sys
from pathlib import Path

from elegoo import project
from verify_project import finish, verify

OPTIONS = {
    "Clip45": [("Clip45", 89.0, 124.0, False)],
    "Arms-Soft": [("Left-Soft", 76.0, 87.0, False), ("Right-Soft", 140.0, 87.0, False)],
}
for length in (160, 161, 163, 164):
    name = f"Keeper-{length}"
    OPTIONS[name] = [(name, 78, 107, False), (name, 136, 107, False)]


def create(root, slicer, presets):
    from tray_view import draw

    out = root / "ECC2"
    for name, layout in OPTIONS.items():
        f = project(root, out / "Elegoo", slicer, presets, option=(name, layout))
        draw(f.parent)
        dest = out / "Options" / f.name
        finish(f, dest, f.parent)
        verify(dest, f.parent, layout)


if __name__ == "__main__":
    create(*(Path(x).resolve() for x in sys.argv[1:]))
