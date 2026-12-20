"""Independent linear C3D10 stiffness check against CalculiX for the frame fixtures.

Read *only* the straight-sided quadratic tetrahedra and isotropic unit loads made
by model.py. Use the four point Gauss rule (exact for a quadratic integrand),
eliminate constrained DOFs, reuse one Cholesky factor for all RHS of each symmetry.
No thermal, thread, knurl, layer, creep, large deflection or contact modelling.
"""

import csv
import io
import json
import sys
import time
from pathlib import Path

import numpy as np
from cvxopt import cholmod, matrix, spmatrix
from scipy.sparse import coo_matrix

START = time.time()


def status(*args):
    print(round(time.time() - START, 1), *args, file=sys.stderr, flush=True)


def read(tag):
    source = Path(tag + "-even.inp").read_text()

    def part(keyword):
        return source.split(keyword + "\n", 1)[1].split("*", 1)[0]

    def values(key, dtype):
        return np.loadtxt(io.StringIO(part(key)), dtype=dtype, delimiter=",")

    nodes = values("*NODE", float)
    size = int(nodes[:, 0].max()) + 1
    xyz = np.zeros((size, 3))
    xyz[nodes[:, 0].astype(int)] = nodes[:, 1:]
    elems = values("*ELEMENT, TYPE=C3D10, ELSET=Part", np.int32)
    fixed, sym = [
        np.fromstring(part("*NSET, NSET=" + k).strip().replace("\n", ","), sep=",", dtype=np.int32)
        for k in ("Fixed", "Symmetry")
    ]
    assert len(fixed) > 20 and np.max(abs(xyz[sym, 0])) < 1.0e-6
    E, nu = values("*ELASTIC", float)
    mu = E / (2 * (1 + nu))
    lam = E * nu / ((1 + nu) * (1 - 2 * nu))
    tet = elems[:, 1:]
    active = np.zeros((size, 3), bool)
    active[np.unique(tet)] = True
    active[fixed] = False
    weights = json.loads(Path(tag + "-even.weights").read_text())
    rhs = np.zeros((size, 3, 4))
    for key, group, axis, f in [
        ("Rail", 0, 1, 0.5),
        ("End", 1, 1, 0.5),
        ("Side", 2, 0, 0.5),
        ("Tip", 3, 1, 0.5),
        ("Back", 3, 1, -0.5),
    ]:
        for k, w in weights[key].items():
            rhs[int(k), axis, group] += f * w
    for inc, z in enumerate(source.split("*CLOAD,OP=NEW\n")[1:]):
        ref = np.zeros_like(rhs[:, :, 0])
        for row in z.split("*", 1)[0].splitlines():
            n, d, val = row.split(",")
            ref[int(n), int(d) - 1] += float(val)
        assert np.max(abs(rhs[:, :, inc] - ref)) < 1.0e-10
    return xyz, tet, mu, lam, sym, active, rhs.reshape((-1, 4))


EDGES = np.array([[0, 1], [1, 2], [2, 0], [0, 3], [1, 3], [2, 3]])
POINTS = np.eye(4) / np.sqrt(5.0) + (1 - 1 / np.sqrt(5.0)) / 4
DREF = np.array([[-1.0, -1.0, -1.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])


def geometry(xyz, tet):
    points = xyz[tet[:, :4]]
    for n, (i, j) in enumerate(EDGES, 4):
        assert abs(xyz[tet[:, n]] - (points[:, i] + points[:, j]) / 2).max() < 1.0e-6
    jac = points[:, 1:] - points[:, :1]
    volume = np.abs(np.linalg.det(jac)) / 6
    assert volume.min() > 1.0e-10
    G = DREF @ np.linalg.inv(jac).transpose(0, 2, 1)
    # For x_i = x_0 + J^T xi use grad_x N = inv(J) grad_xi N.
    grad = np.empty((len(tet), 4, 10, 3))
    for i, l in enumerate(POINTS):
        grad[:, i, :4] = (4 * l[:, None] - 1) * G
        for j, (u, v) in enumerate(EDGES, 4):
            grad[:, i, j] = 4 * (l[u] * G[:, v] + l[v] * G[:, u])
    assert np.max(abs(grad.sum(axis=2))) < 1.0e-8
    return volume, grad, points.mean(axis=1)


def stiffness(grad, volume, tet, mu, lam, n):
    # One (lower) triangle per element. Preserve its global row/column
    # orientation when accumulating all incident elements in CSR form.
    pos = np.tril_indices(30)
    r = np.empty((len(tet), len(pos[0])), np.int32)
    c = np.empty_like(r)
    k = np.empty(r.shape)
    for a in range(0, len(tet), 1800):
        b = slice(a, a + 1800)
        D = grad[b].reshape(-1, 4, 30)
        h = ((D.transpose(0, 2, 1) @ D) * (volume[b, None, None] * 0.25)).reshape(-1, 10, 3, 10, 3)
        C = lam * h + mu * h.transpose(0, 1, 4, 3, 2)
        diag = mu * np.einsum("eiaja->eij", h)
        for i in range(3):
            C[:, :, i, :, i] += diag
        dofs = (tet[b, :, None] * 3 + np.arange(3, dtype=np.int32)).reshape(-1, 30)
        x, y = dofs[:, pos[0]], dofs[:, pos[1]]
        r[b] = np.maximum(x, y)
        c[b] = np.minimum(x, y)
        k[b] = C.reshape(-1, 30, 30)[:, pos[0], pos[1]]
    lower = coo_matrix((k.ravel(), (r.ravel(), c.ravel())), shape=(n, n)).tocsr()
    lower.eliminate_zeros()
    return lower


def solution(K, f, mask):
    idx = np.flatnonzero(mask)
    core = K[idx][:, idx].tocoo()
    status("factor", len(idx), "DOFs", core.nnz, "entries")
    entries = spmatrix(core.data, core.row.astype(np.int64), core.col.astype(np.int64), size=core.shape)
    delta = matrix(f[idx])
    cholmod.linsolve(entries, delta, uplo="L")
    u = np.zeros_like(f)
    u[idx] = np.asarray(delta)
    reactions = K @ u + K.T @ u - K.diagonal()[:, None] * u - f
    error = np.abs(reactions[idx]).max()
    assert error < 1.0e-7, error
    status("residual", error)
    return u


def mises(grad, tet, u, mu, lam):
    disp = u.reshape(-1, 3)[tet]
    h = grad.transpose(0, 1, 3, 2) @ disp[:, None, :, :]
    sigma = mu * (h + h.transpose(0, 1, 3, 2)) + lam * np.trace(h, axis1=2, axis2=3)[
        :, :, None, None
    ] * np.eye(3)
    dev = sigma - np.trace(sigma, axis1=2, axis2=3)[:, :, None, None] * np.eye(3) / 3
    return np.sqrt(1.5 * (dev * dev).sum(axis=(2, 3)))


def run(tag):
    xyz, tet, mu, lam, sym, active, f = read(tag)
    label = Path(tag).name
    xshift = {"F": 0, "L": 5.3, "S": 1.3}[label[0]]
    v, g, c = geometry(xyz, tet)
    status(label, len(tet), "tetra", v.sum(), "mm3")
    K = stiffness(g, v, tet, mu, lam, len(f))
    status("assembled")
    even, odd = active.copy(), active.copy()
    even[sym, 0] = False
    odd[sym, 1:] = False
    u = solution(K, f, even)
    d0 = 2 * np.diag(f.T @ u)
    if "wide" not in tag:
        alt = solution(K, f[:, :3], odd)
        d1 = d0[:3] + 2 * np.diag(f[:, :3].T @ alt)
    x, y, z = c.T
    for i, load in enumerate(("Rail", "End", "Side", "Clip")):
        if "wide" in tag and i != 3:
            continue
        mask = (x < 14.1) & (y > 12.49 + xshift) & (z > 48) if i == 3 else (z > 97) & (x > 24)
        dist = mises(g, tet, u[:, i], mu, lam)[mask].ravel()
        order = dist.argsort()
        sums = np.cumsum(np.repeat(v[mask], 4)[order])
        p99 = dist[order[np.searchsorted(sums, 0.99 * sums[-1])]]
        peak = c[mask][dist.argmax() // 4]
        yield [
            label,
            len(np.unique(tet)),
            len(tet),
            load,
            round(d0[i], 8),
            round(d1[i], 8) if i < 3 else "",
            "Clip" if i == 3 else "Upper",
            round(p99, 8),
            round(dist.max(), 8),
            *np.round(peak, 7),
        ]
    status("done", label)


FIELDS = [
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
if __name__ == "__main__":
    w = csv.writer(sys.stdout, lineterminator="\n")
    w.writerow(FIELDS)
    for tag in sys.argv[1:]:
        w.writerows(run(tag))
