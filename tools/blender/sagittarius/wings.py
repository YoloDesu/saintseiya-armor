"""Ombreira (the wide upturned pauldron) and Asa (wing: root, arm with coverts, long flame feathers)."""
import math

import numpy as np

from armorkit.kit import FLAT, M, Surface, lathe, offset, orient, resample, ribbon, slab, spiral, spline
from .common import outline

# ---------------------------------------------------------------- pauldron


def _pad_surface(h0=0.074, R=0.135, up_out=3.6, up_in=1.6, u_out=0.12, u_in=-0.06):
    """Sheet (u, v): u runs along the shoulder (outward), v toward the back. Normal points up."""
    def fn(u, v):
        vv = np.clip(v, -R * 0.97, R * 0.97)
        drape = R - np.sqrt(R * R - vv * vv)
        h = h0 - drape * 0.9 + up_out * np.maximum(0, u - u_out) ** 2 + up_in * np.maximum(0, u_in - u) ** 2
        return np.stack([u, h, -v], axis=1)
    return Surface(fn)


def shoulder():
    surf = _pad_surface()
    ctrl = [
        (-0.118, 0.0, 1), (-0.1, 0.045), (-0.05, 0.088), (0.03, 0.118), (0.11, 0.108), (0.175, 0.072),
        (0.222, 0.03), (0.252, 0.004, 1), (0.215, -0.04), (0.15, -0.092), (0.06, -0.122),
        (-0.03, -0.1), (-0.09, -0.06),
    ]
    T = 0.0075
    geos = [surf.wrap(slab(outline(ctrl), t=T, bevel=0.0026, step=0.005, slot='gold'))]
    loop = orient(resample(outline(ctrl), 0.003), True)
    geos.append(surf.wrap(ribbon(offset(loop, 0.008), 0.003, 0.0026, z0=T - 0.0006, closed=True, slot='trim')))
    for (cx, cy, r0, turns, sgn, st) in [(0.12, 0.0, 0.05, 1.55, 1, math.pi), (0.0, 0.03, 0.03, 1.2, -1, 0.0), (0.0, -0.05, 0.026, 1.1, 1, 0.0)]:
        geos.append(surf.wrap(ribbon(spiral(cx, cy, r0, 0.007, turns, start=st, sign=sgn, n=90), 0.003, 0.0028, z0=T - 0.0006, taper=0.12, slot='trim')))
    geos.append(surf.wrap(ribbon(spline([(-0.08, 0.0), (-0.03, -0.012), (0.04, -0.004), (0.07, 0.03)], False, 10), 0.0028, 0.0024, z0=T - 0.0006, slot='trim')))
    # layered deltoid plates hanging over the upper arm (arm axis tilted 20 degrees outward)
    arm = Surface(lambda x, y: np.stack([0.072 * np.sin(x / 0.072), y, 0.072 * 0.95 * np.cos(x / 0.072)], axis=1))
    for k in range(3):
        top = 0.012 - k * 0.028
        w = 0.07 - k * 0.006
        lame = [(-w, top, 1), (w, top, 1), (w * 0.92, top - 0.05), (0.0, top - 0.062), (-w * 0.92, top - 0.05)]
        g = slab(outline(lame), t=0.005, bevel=0.0018, step=0.0045, slot='trim' if k == 1 else 'gold')
        g = arm.wrap(g.xform(M((0.08, 0, 0))))
        geos.append(g.xform(M((0.02 + k * 0.006, 0.0, 0.0), (0, 0, 20))))
        rib = ribbon(np.array([[0.08 - w * 0.8, top - 0.008], [0.08 + w * 0.8, top - 0.008]]), 0.0022, 0.0018, z0=0.0045, taper=0.2, slot='trim')
        geos.append(arm.wrap(rib).xform(M((0.02 + k * 0.006, 0.0, 0.0), (0, 0, 20))))
    return geos


# ---------------------------------------------------------------- wing

FEATHERS = 8


def feather_outline(L, w, curl=0.12, kink=0.05):
    """Long flame-shaped feather along +y from the root, S-curved, with a hooked tip."""
    s = np.linspace(0, 1, 60)
    cx = kink * L * np.sin(math.pi * s) * (1 - s) - curl * L * s ** 3
    hw = w * (0.38 + 0.9 * s * (1 - s) ** 0.55 * 1.6) * (1 - s ** 6) * 0.6
    hw[-1] = 0.0
    right = np.stack([cx + hw, s * L], axis=1)
    left = np.stack([cx - hw * 0.8, s * L], axis=1)[::-1]
    left_root = np.array([[cx[0] - hw[0] * 0.8, -0.004]])
    pts = np.vstack([right, left[:-1], left_root])
    return pts, np.stack([cx, s * L], axis=1)


def feather(L, w, curl=0.12, slot='gold', rib=True):
    pts, center = feather_outline(L, w, curl)
    bend = Surface(lambda x, y: np.stack([x, y, -1.6 * x * x - 0.06 * y * y], axis=1))
    T = 0.0075
    geos = [bend.wrap(slab(pts, t=T, bevel=0.0028, step=0.009, slot=slot))]
    if rib:
        c = center[3:-6]
        geos.append(bend.wrap(ribbon(c, 0.0032, 0.0028, z0=T - 0.0007, taper=0.2, step=0.007, slot='trim')))
        loop = orient(resample(pts, 0.006), True)
        geos.append(bend.wrap(ribbon(offset(loop, 0.0055), 0.0018, 0.0016, z0=T - 0.0006, closed=True, step=0.007, seg=3, slot='trim')))
    return geos


def primary(i):
    t = i / (FEATHERS - 1)
    L = 0.42 + 0.66 * t ** 0.9
    w = 0.085 + 0.025 * t
    return feather(L, w, curl=0.1 + 0.05 * t, slot='pale' if i % 2 else 'gold')


def wing_root():
    prof = [(0.0, -0.03), (0.04, -0.03), (0.046, -0.018), (0.046, 0.018), (0.04, 0.03), (0.0, 0.03)]
    g = lathe(prof, seg=28, slot='trim').xform(M(r=(90, 0, 0)))
    ring = lathe([(0.05, -0.006), (0.058, 0.0), (0.05, 0.006), (0.046, 0.0)], seg=32, closed_profile=True, slot='pale').xform(M(r=(90, 0, 0)))
    return [g, ring]


def wing_arm():
    """Upper frame of the wing (along +x from the root) with layered coverts underneath."""
    arm_ctrl = [(0.0, -0.045, 1), (0.12, -0.06), (0.3, -0.05), (0.46, -0.02), (0.58, 0.03, 1), (0.48, 0.05), (0.3, 0.062), (0.12, 0.064), (0.0, 0.045, 1)]
    bend = Surface(lambda x, y: np.stack([x, y, -0.12 * x * x], axis=1))
    T = 0.016
    geos = [bend.wrap(slab(outline(arm_ctrl), t=T, bevel=0.004, step=0.006, slot='trim'))]
    loop = orient(resample(outline(arm_ctrl), 0.004), True)
    geos.append(bend.wrap(ribbon(offset(loop, 0.008), 0.0028, 0.0026, z0=T - 0.0008, closed=True, slot='pale')))
    geos.append(bend.wrap(ribbon(spiral(0.08, 0.005, 0.032, 0.006, 1.3, start=math.pi, sign=1), 0.003, 0.003, z0=T - 0.0008, taper=0.12, slot='pale')))
    geos.append(bend.wrap(ribbon(spline([(0.13, 0.0), (0.3, 0.01), (0.47, 0.02)], False, 10), 0.003, 0.0026, z0=T - 0.0008, slot='pale')))
    # coverts: shorter feathers hanging from the arm, fixed to it
    for k in range(6):
        t = k / 5
        L = 0.17 + 0.16 * t
        x = 0.05 + 0.44 * t
        ang = -100 + 38 * t
        for g in feather(L, 0.075, curl=0.08, slot='gold' if k % 2 else 'pale'):
            geos.append(g.xform(M((x, -0.02, -0.012 - 0.003 * k), (0, 0, ang - 90))))
    return geos
