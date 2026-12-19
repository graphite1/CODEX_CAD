"""Optional. Compare reusable E parts against the printed F set, including the tooth forms.
Run: python check_upgrade.py KC-S603-F KC-S603-E (expanded directories).
"""

import csv
import sys
from hashlib import sha256
from pathlib import Path


def report(root, previous):
    records = []
    for name, n in [
        ("Soft", 1),
        ("Rotor", 2),
        ("Keeper", 2),
        ("Reset", 1),
        ("Clip3", 1),
        ("Release", 1),
        ("Power", 0),
        ("Clip45", 0),
    ] + [("Keeper-" + str(h), 0) for h in (160, 161, 163, 164)]:

        def digest(src, name=name):
            return sha256((src / "STL" / (name + ".stl")).read_bytes()).hexdigest()

        old, new = digest(previous), digest(root)
        assert old == new, name
        records.append([name, n, old, new])
    assert sum(r[1] for r in records) == 8
    with (root / "Upgrade.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(["part", "standard_qty", "E_sha256", "F_sha256"])
        w.writerows(records)


if __name__ == "__main__":
    report(*map(Path, sys.argv[1:3]))
