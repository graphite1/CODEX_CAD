"""DF06R, discrete planar elastica approximation. Units mm, N, MPa.
Straight segments are inextensible. Revolute chain stiffness EI / ds.
The two end pads are assumed pinned. The end load is axial. Even number of turns.
"""

import math

import numpy as np
from scipy.optimize import brentq, root

E = 1700.0


def path(n, a, r, free, step):
    alpha = brentq(lambda x: 2 * a * math.tan(x) + 2 * r * math.cos(x) - free / n, -0.25, 0.38)
    ds = []
    phi = []

    def leg(angle, L):
        k = max(3, round(L / step))
        ds.extend([L / k] * k)
        phi.extend([angle] * k)

    leg(alpha, a / math.cos(alpha))
    for i in range(n):
        turns = max(round(math.pi * r / step), 16)
        angles = np.linspace(alpha, np.pi - alpha, turns + 1)
        if i % 2:
            angles = angles[::-1]
        phi.extend((angles[1:] + angles[:-1]) / 2)
        ds.extend([2 * r * math.sin(abs(angles[1] - angles[0]) / 2)] * turns)
        leg(angles[-1], (1 if i == n - 1 else 2) * a / math.cos(alpha))
    return np.array(ds), np.array(phi)


def solve(params, h, step=0.7, t_mod=0):
    n, a, r, free, t, b, _pad = params
    ds, phi = path(n, a, r, free, step)
    # First-passage integration of bending moment relative to the undeformed state.
    q = list(zip(ds, phi, (ds + np.roll(ds, -1)) / 2))

    def run(u, profile=False):
        delta, k = u
        x, z = 0.0, 0.0
        pts = [(0.0, 0.0)]
        for l, theta, dl in q:
            delta += k * x * dl
            x += l * math.cos(theta + delta)
            z += l * math.sin(theta + delta)
            if profile:
                pts.append((x, z))
        if profile:
            return np.array(pts)
        return [x, z - h]

    init = [-(free - h) / (1.45 * n * a), (free - h) * 1.5 / (n * a**3)]
    u = root(run, init)
    if max(abs(x) for x in u.fun) > 1e-5:
        raise ValueError(u)
    pts = run(u.x, True)
    k = u.x[1]
    t += t_mod
    return pts, {
        "F_N": k * E * b * t**3 / 12,
        "stress_MPa": k * E * abs(pts[:, 0]).max() * t / 2,
        "xmax": abs(pts[:, 0]).max() + t / 2,
        "mid_z": h,
        "tilt": math.degrees(phi[0] + u.x[0]),
    }


# turns, straight half span, radius of bends, free distance, thickness, depth, pad radius
MAIN = (6, 26.4, 3.15, 72.0, 3.25, 5.45, 2.95)
LIGHT = MAIN[:4] + (3.05,) + MAIN[5:]
RESET = (4, 6.75, 1.9, 20.8, 1.26, 7.68, 1.58)


def trace(pars, stroke=0.0, free=False, step=0.61):
    horizontal = pars == RESET
    span = pars[3] if free else (19.8 - stroke if horizontal else 36.0 + stroke)
    pts, load = solve(pars, span, min(step, 0.32) if horizontal else step)
    if horizontal:
        # local CCW tangent arcs, turned clockwise through 90 degrees
        pts = np.stack([-32.2 + pts[:, 1], 112.1 - pts[:, 0]], axis=1)
    else:
        pts[:, 1] -= 2
    return pts, load
