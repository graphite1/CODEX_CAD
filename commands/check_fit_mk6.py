"""Confirm the contact of the free runner, clearance after preload, and rotor fit."""
import csv
from pathlib import Path
import sys

import cadquery as cq
from duraforce_mk6 import B, join, lower_tab


def overlap(a, b):
    return sum(abs(s.Volume()) for s in a.intersect(b).Solids())


def verify(out):
    def step(name):
        return cq.importers.importStep(str(out / 'STEP' / (name + '.step'))).val()

    free, track, post, gear = map(step, ('TestRunner', 'TestTrack', 'TestPost', 'Rotor'))
    seated = join(lower_tab(), B(39.3, 45.3, -15.35, -10.6, 34.8, 42.4))
    rows = []
    for x in [25, 22, 20, 17, 15, 12, 10, 9.14286, 7, 5, 3, 1, 0, -.31428]:
        unbent = overlap(free.translate((x, 0, 0)), track)
        fitted = overlap(seated.translate((x, 0, 0)), track)
        assert fitted < 1e-7
        if x <= 9.14286:
            assert unbent > 0
        rows.append(['TestRunner', x, unbent, fitted])
    v = overlap(post, gear.translate((-21.45, 0, -74)))
    assert v < 1e-7
    rows.append(['Rotor', 0, v, v])
    with (out / 'FitTest.csv').open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['part', 'extension_mm', 'free_overlap_mm3', 'seated_overlap_mm3'])
        writer.writerows(rows)


if __name__ == '__main__':
    verify(Path(sys.argv[1]))
