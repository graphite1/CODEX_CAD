#!/usr/bin/env bash
# Run in the separate mesh directory populated by prep.py.
set -eu
src="$(cd "$(dirname "$0")" && pwd)"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
run_frame() {
    name="$1"
    h="$2"
    tag="$name"
    if [ "$h" != 2.15 ]; then tag="${tag}_coarse";fi
    gmsh -3 "$name.step" -o "$tag.msh" -format msh2 -order 2 -clmin 1.0 -clmax "$h" -setnumber Mesh.SecondOrderLinear 1 -setnumber Mesh.MeshSizeFromCurvature 8 -nt 1 > "$tag.log" 2>&1
    for parity in even odd; do
        python3 "$src/model.py" "$tag" "$parity"
        ccx "$tag-$parity" >"$tag-$parity.log" 2>&1
        grep 'Job finished' "$tag-$parity.log"
    done
    python3 "$src/results.py" "$tag" > "$tag.csv"
}
if [ "$#" -eq 0 ]; then set -- S L F Swide Lwide; fi
for name in "$@"; do
    run_frame "$name" 2.15
    if [[ $name != *wide ]]; then run_frame "$name" 2.8;fi
done
