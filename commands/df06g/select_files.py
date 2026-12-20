"""Make a completely offline file picker. Only embed the verified print outputs.
The ZIP writer in selector.html uses the stored method, preserving the 3MF bytes.
"""

import base64
import csv
import json
import re
import sys
from pathlib import Path


def seconds(t):
    return sum(
        int(a) * {"d": 86400, "h": 3600, "m": 60, "s": 1}[u] for a, u in re.findall(r"(\d+)\s*([dhms])", t)
    )


def files(root):
    for pattern in [
        "Plates/**/*.3mf",
        "Strips/*.3mf",
        "Settings/*.ini",
        "Tools/Index.3mf",
        "Tools/Depth.3mf",
        "Options/Clip45/02-Flat.3mf",
        "TestPhone/*.stl",
        "Checks/*.3mf",
        "Guide.pdf",
        "Bench.pdf",
        "Check.md",
    ]:
        for file in sorted(root.glob(pattern)):
            yield file.relative_to(root).as_posix(), base64.b64encode(file.read_bytes()).decode()


def create(root, draft=False):
    contents = dict(files(root))
    tests = {}
    if (root / "Support.csv").is_file():
        for row in csv.DictReader((root / "Support.csv").open()):
            if row["mode"] != "auto":
                continue
            assert float(row["support_cm3"]) == int(row["support_moves"]) == 0
            tests[row["path"]] = [seconds(row["duration"]), float(row["grams_1p27"])]
    if not draft:
        assert len([k for k in contents if k.startswith("Plates/")]) == 38
        assert {
            "Guide.pdf",
            "Bench.pdf",
            "Check.md",
            "Tools/Depth.3mf",
            "TestPhone/Trial-13.stl",
            "TestPhone/Trial-14.stl",
        }.issubset(contents)
        assert all(k in tests for k in contents if k.endswith(".3mf"))
    page = Path(__file__).with_name("selector.html").read_text()
    page = page.replace("/*SCHEDULE*/{}", json.dumps(tests, separators=(",", ":")))
    page = page.replace("/*GEOMETRY*/{}", json.dumps(contents, separators=(",", ":")))
    (root / "Select.html").write_text(page)
    print(len(contents), len(page))


if __name__ == "__main__":
    create(Path(sys.argv[1]), "--draft" in sys.argv)
