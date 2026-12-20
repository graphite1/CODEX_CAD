"""Join controlled unit-load results and estimate an ideal clip normal force.

python compare.py BUILD ANALYSIS [OTHER_RUN...]  accepts both solver routes.
Use the F reference metrics shipped in the F release. Keep optional independent
solver results from the same F-even.inp in ANALYSIS/reference.csv.
"""

import csv
import io
import shutil
import sys
from pathlib import Path
from zipfile import ZipFile


def write(root, name, rows):
    with (root / name).open("w", encoding="utf-8") as f:
        t = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        t.writeheader()
        t.writerows(rows)


def compare(build, folders):
    folder = build / "Tests" / "Flex"
    folder.mkdir(parents=True, exist_ok=True)
    origin = Path(__file__).resolve().parents[3] / "models" / "KC-S603-F" / "KC-S603-F.zip"
    with ZipFile(origin) as z:

        def baseline(name):
            return list(csv.DictReader(io.StringIO(z.read("KC-S603-F/" + name + ".csv").decode())))

        result = [r for r in baseline("FrameTest") if r["model"] in ("F", "F_coarse")]
        for name in ("Grip", "ButtonForce", "Ejection"):
            write(folder, "FromF-" + name + ".csv", baseline(name))

    def find(name):
        return next(d / name for d in folders if (d / name).is_file())

    def load(name):
        with find(name + ".csv").open() as f:
            return list(csv.DictReader(f))

    for tag in ("S", "L", "S_coarse", "L_coarse", "Swide", "Lwide"):
        data = load(tag)
        rows = [r for r in data if r["load"] == "Clip" or "wide" not in tag]
        assert len(rows) == (1 if "wide" in tag else 4)
        assert all(r["model"] == tag for r in rows)
        result.extend(rows)
    if any((d / "reference.csv").is_file() for d in folders):
        reference = load("reference")
        old = [v for v in result if v["model"] == "F"]
        assert len(old) == len(reference) == 4
        for r, v in zip(reference, old, strict=True):
            assert r["load"] == v["load"] and r["tetra"] == v["tetra"]
            for field in ("balanced_mm_per_N", "right_only_mm_per_N"):
                if r[field]:
                    assert abs(float(v[field]) - float(r[field])) < 5.1e-8
        write(folder, "F-Independent.csv", reference)
    write(folder, "FrameTest.csv", result)

    def compliance(tag, k, field="balanced_mm_per_N"):
        r = next(v for v in result if v["model"] == tag and v["load"] == k)
        return float(r[field])

    variation = []
    for tag in ("S", "L"):
        for load in ("Rail", "End", "Side", "Clip"):
            for mode in ("balanced_mm_per_N", "right_only_mm_per_N"):
                if mode.startswith("right") and load == "Clip":
                    continue
                f = compliance("F", load, mode)
                a = compliance(tag, load, mode)
                b = compliance(tag + "_coarse", load, mode)
                variation.append(
                    {
                        "model": tag,
                        "load": load,
                        "measure": mode,
                        "F": f,
                        "fine": a,
                        "coarse": b,
                        "delta_from_F_pct": round((a / f - 1) * 100, 4),
                        "coarse_vs_fine_pct": round((b / a - 1) * 100, 4),
                    }
                )
    print("max displacement sensitivity %", max(abs(r["coarse_vs_fine_pct"]) for r in variation))
    write(folder, "Comparison.csv", variation)
    clips = []
    for tag in ("S", "L", "Swide", "Lwide"):
        c = compliance(tag, "Clip")
        assert c > 0
        free = 2.20 if tag.endswith("wide") else 1.10
        for t in [4, 4.5, 5] if tag.endswith("wide") else [3]:
            clips.append(
                {
                    "model": tag,
                    "lip_mm": t,
                    "free_tip_mm": free,
                    "opening_mm_per_N": c,
                    "ideal_normal_N": round((t - free) / c, 5),
                }
            )
    write(folder, "Clips.csv", clips)
    for name in ("F", "S", "L", "Swide", "Lwide"):
        shutil.copyfile(find(name + ".step"), folder / (name + ".step"))
    print(len(result), "loads", len(clips), "clip conditions")


if __name__ == "__main__":
    compare(Path(sys.argv[1]), list(map(Path, sys.argv[2:])))
