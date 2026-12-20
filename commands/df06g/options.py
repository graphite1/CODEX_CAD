"""Small replacement plates. Use only if a different fit is needed."""

import sys
from pathlib import Path

from build import plate


def make(root):
    common = root / "Common" / "STL"
    dest = root / "Options"
    # A single pair on each plate avoids mixing different hooks by mistake.
    for group in ("S", "L"):
        for length in (160, 161, 163, 164):
            part = f"Keeper-{length}"
            path = root / group / "STL" / (part + ".stl")
            plate(dest / group / str(length), {part: path}, {"01-Solid": [(part, 0, 0), (part, 0, 55)]})
    plate(dest / "Clip45", {"Clip45": common / "Clip45.stl"}, {"02-Flat": [("Clip45", 0, 0)]})
    pair = ["Left-Soft", "Right-Soft"]
    plate(
        dest / "Arms",
        {key: common / (key + ".stl") for key in pair},
        {"02-Flat": [(pair[0], 0, 0), (pair[1], 62, 0)]},
    )


if __name__ == "__main__":
    make(Path(sys.argv[1]))
