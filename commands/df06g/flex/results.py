"""Extract matching unit-load displacements and integration point stresses."""

import csv
import io
import json
import sys
from pathlib import Path

import numpy as np


def solve(tag):
    m = Path(tag + ".msh").read_text().splitlines()
    i = m.index("$Nodes") + 2
    nodes = np.loadtxt(m[i : i + int(m[i - 1])])
    xyz = np.zeros((int(nodes[:, 0].max()) + 1, 3))
    xyz[nodes[:, 0].astype(int)] = nodes[:, 1:]
    i = m.index("$Elements") + 2
    tet = np.array(
        [list(map(int, r.split()[-10:-6])) for r in m[i : i + int(m[i - 1])] if r.split()[1] == "11"]
    )
    pts = xyz[tet]
    ct = pts.mean(axis=1)
    vol = np.abs(np.linalg.det(pts[:, 1:] - pts[:, :1])) / 6
    x, y, z = ct.T
    regions = {
        "Upper": (z > 97) & (x > 24),
        "Clip": (x < 14.1) & (y > 12.49 + {"F": 0, "L": 5.3, "S": 1.3}[tag[0]]) & (z > 48),
    }
    patch = ["Rail", "End", "Side", "Clip"]
    vals = []
    stress = []
    for sym in ["even", "odd"]:
        base = tag + "-" + sym
        weights = json.loads(Path(base + ".weights").read_text())
        txt = Path(base + ".dat").read_text()
        disp = []
        for i, b in enumerate(txt.split("displacements")[1:]):
            pos = {
                int(v[0]): np.array(v[1:4], float)
                for line in b.split("\n", 1)[1].strip().split("\n\n", 1)[0].splitlines()
                if len(v := line.split()) == 4
            }

            def d(key, pos=pos, weights=weights):
                return sum(pos[int(k)] * w for k, w in weights[key].items())

            disp.append((d("Tip") - d("Back"))[1] if i == 3 else d(patch[i])[int(i != 2)])
        vals.append(disp)
        if sym == "odd":
            continue
        forces = np.array(
            [
                np.fromstring(b.split("\n", 1)[1].strip().split("\n", 1)[0], sep=" ")
                for b in txt.split("total force")[1:]
            ]
        )
        assert np.allclose(forces[:, 1], [-0.5, -0.5, 0, 0], atol=1e-5)
        for i, b in enumerate(txt.split("stresses")[1:]):
            data = np.loadtxt(io.StringIO(b.split("total force")[0].split("\n", 1)[1]))
            assert len(data) == len(tet) * 4 and np.all(
                data[:, 0].reshape(-1, 4) == np.arange(1, len(tet) + 1)[:, None]
            )
            a, c, d, e, f, g = data[:, 2:].T
            vm = np.sqrt(0.5 * ((a - c) ** 2 + (c - d) ** 2 + (d - a) ** 2) + 3 * (e * e + f * f + g * g))
            reg = "Clip" if i == 3 else "Upper"
            roi = np.repeat(regions[reg], 4)
            dist = vm[roi]
            order = dist.argsort()
            sums = np.cumsum(np.repeat(vol, 4)[roi][order])
            ip = (np.where(roi)[0][dist.argmax()]) // 4
            stress.append([reg, dist[order[np.searchsorted(sums, 0.99 * sums[-1])]], dist.max(), *ct[ip]])
    for i, label in enumerate(patch):
        row = [
            tag.split("/")[-1],
            len(nodes),
            len(tet),
            label,
            vals[0][i],
            vals[0][i] + vals[1][i] if i < 3 else "",
            *stress[i],
        ]
        yield [round(v, 7) if isinstance(v, float) else v for v in row]


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        [
            "model",
            "nodes",
            "tetra",
            "load",
            "balanced_mm_per_N",
            "right_only_mm_per_N",
            "region",
            "VM_p99_volume_MPa_at_1N",
            "VM_point_max_MPa_at_1N",
            "peak_tet_x",
            "peak_tet_y",
            "peak_tet_z",
        ]
    )
    for name in sys.argv[1:]:
        writer.writerows(solve(name))
