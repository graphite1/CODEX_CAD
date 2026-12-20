#!/usr/bin/env bash
# Prepare fresh Gmsh inputs as in run.sh. Use one factorization for each
# symmetry group and solve as a block. Validate against the CalculiX route.
set -eu
src="$(cd "$(dirname "$0")" && pwd)"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for tag in "$@"; do
    h=2.15
    if [[ $tag == *_coarse ]]; then h=2.8; fi
    gmsh -3 "${tag%_coarse}.step" -o "$tag.msh" -format msh2 -order 2 -clmin 1.0 -clmax "$h" -setnumber Mesh.SecondOrderLinear 1 -setnumber Mesh.MeshSizeFromCurvature 8 -nt 1 > "$tag.log" 2>&1
    python3 "$src/model.py" "$tag" even
    python3 "$src/multiload.py" "$tag" >"$tag.csv"
done
