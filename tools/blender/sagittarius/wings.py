"""Ombreira (the wide upturned pauldron) and Asa (wing: root, arm with two rows of coverts,
articulated secondaries and long flame-shaped primaries with barbs)."""
import math

import numpy as np

from armorkit.kit import FLAT, M, Surface, gem_on, lathe, offset, orient, resample, ribbon, slab, spiral, spline, studs
from .common import outline

# ---------------------------------------------------------------- pauldron


def _pad_surface(h0=0.074, R=0.135, up_out=3.6, up_in=1.6, u_out=0.12, u_in=-0.06, lift=0.0):
    """Sheet (u, v): u runs along the shoulder (outward), v toward the back. Normal points up."""
    def fn(u, v):
        vv = np.clip(v, -R * 0.97, R * 0.97)
        drape = R - np.sqrt(R * R - vv * vv)
        h = h0 + lift - drape * 0.9 + up_out * np.maximum(0, u - u_out) ** 2 + up_in * np.maximum(0, u_in - u) ** 2
        return np.stack([u, h, -v], axis=1)
    return Surface(fn)


def _rings(surf, ctrl, T, insets=(0.008, 0.014), w=(0.003, 0.0018), slot='trim'):
    loop = orient(resample(outline(ctrl), 0.003), True)
    return [surf.wrap(ribbon(offset(loop, i), ww, ww * 0.85, z0=T - 0.0006, closed=True, slot=slot)) for i, ww in zip(insets, w)]


def shoulder():
    surf = _pad_surface()
    ctrl = [
        (-0.118, 0.0, 1), (-0.1, 0.045), (-0.05, 0.088), (0.03, 0.118), (0.11, 0.108), (0.175, 0.072),
        (0.222, 0.03), (0.252, 0.004, 1), (0.215, -0.04), (0.15, -0.092), (0.06, -0.122),
        (-0.03, -0.1), (-0.09, -0.06),
    ]
    T = 0.0075
    geos = [surf.wrap(slab(outline(ctrl), t=T, bevel=0.0026, step=0.005, slot='gold'))]
    geos += _rings(surf, ctrl, T)
    loop = orient(resample(outline(ctrl), 0.003), True)
    geos.append(studs(surf, offset(loop, 0.022), every=0.03, z=T - 0.0005))
    # raised top layer: a second, smaller plate following the same curve
    top = [(-0.07, 0.0, 1), (-0.03, 0.05), (0.06, 0.07), (0.14, 0.05), (0.2, 0.012, 1), (0.14, -0.04), (0.05, -0.07), (-0.04, -0.05)]
    up = _pad_surface(lift=T - 0.001)
    geos.append(up.wrap(slab(outline(top), t=0.006, bevel=0.0024, step=0.0045, slot='trim')))
    geos += _rings(up, top, 0.006, insets=(0.007,), w=(0.0024,), slot='pale')
    for (cx, cy, r0, turns, sgn, st) in [(0.12, 0.0, 0.034, 1.5, 1, math.pi), (0.0, 0.026, 0.022, 1.2, -1, 0.0), (0.0, -0.026, 0.02, 1.1, 1, 0.0)]:
        geos.append(up.wrap(ribbon(spiral(cx, cy, r0, 0.006, turns, start=st, sign=sgn, n=80), 0.0028, 0.0026, z0=0.0055, taper=0.12, slot='pale')))
    geos += gem_on(up, 0.045, 0.0, 0.0055, r=0.011, h=0.008)
    # layered deltoid plates hanging over the upper arm (arm axis tilted 20 degrees outward)
    arm = Surface(lambda x, y: np.stack([0.072 * np.sin(x / 0.072), y, 0.072 * 0.95 * np.cos(x / 0.072)], axis=1))
    for k in range(3):
        top_y = 0.012 - k * 0.028
        w = 0.07 - k * 0.006
        lame = [(-w, top_y, 1), (w, top_y, 1), (w * 0.92, top_y - 0.05), (0.0, top_y - 0.062), (-w * 0.92, top_y - 0.05)]
        place = M((0.02 + k * 0.006, 0.0, 0.0), (0, 0, 20))
        geos.append(arm.wrap(slab(outline(lame), t=0.005, bevel=0.0018, step=0.0045, slot='trim' if k == 1 else 'gold').xform(M((0.08, 0, 0)))).xform(place))
        rib = ribbon(np.array([[0.08 - w * 0.8, top_y - 0.008], [0.08 + w * 0.8, top_y - 0.008]]), 0.0022, 0.0018, z0=0.0045, taper=0.2, slot='pale')
        geos.append(arm.wrap(rib).xform(place))
        geos.append(studs(arm, np.array([[0.08 - w * 0.7, top_y - 0.03], [0.08, top_y - 0.04], [0.08 + w * 0.7, top_y - 0.03]]), every=w * 0.7, z=0.0045, closed=False, r=0.003, h=0.0024).xform(place))
    return geos


# ---------------------------------------------------------------- wing

FEATHERS = 10
SECONDARIES = 7


def feather_outline(L, w, curl=0.12, kink=0.05):
    """Long flame-shaped feather along +y from the root, S-curved, with a hooked tip."""
    s = np.linspace(0, 1, 70)
    cx = kink * L * np.sin(math.pi * s) * (1 - s) - curl * L * s ** 3
    hw = w * (0.38 + 0.9 * s * (1 - s) ** 0.55 * 1.6) * (1 - s ** 6) * 0.6
    hw[-1] = 0.0
    right = np.stack([cx + hw, s * L], axis=1)
    left = np.stack([cx - hw * 0.8, s * L], axis=1)[::-1]
    left_root = np.array([[cx[0] - hw[0] * 0.8, -0.004]])
    pts = np.vstack([right, left[:-1], left_root])
    return pts, np.stack([cx, s * L], axis=1), hw


def feather(L, w, curl=0.12, slot='gold', rib=True, barbs=True):
    pts, center, hw = feather_outline(L, w, curl)
    bend = Surface(lambda x, y: np.stack([x, y, -1.6 * x * x - 0.06 * y * y], axis=1))
    T = 0.0075
    geos = [bend.wrap(slab(pts, t=T, bevel=0.0028, step=0.009, slot=slot))]
    if rib:
        c = center[3:-6]
        geos.append(bend.wrap(ribbon(c, 0.0034, 0.003, z0=T - 0.0007, taper=0.2, step=0.007, slot='trim')))
        loop = orient(resample(pts, 0.006), True)
        geos.append(bend.wrap(ribbon(offset(loop, 0.0055), 0.0018, 0.0016, z0=T - 0.0006, closed=True, step=0.007, seg=3, slot='trim')))
    if barbs and L > 0.15:
        n = len(center)
        count = max(3, int(L / 0.075))
        for k in range(count):
            i = int(n * (0.12 + 0.72 * k / count))
            j = min(n - 2, i + max(2, int(n * 0.06)))
            for side, f in ((1, 1.0), (-1, 0.8)):
                a = center[i] + np.array([side * hw[i] * 0.12, 0.0])
                b = center[j] + np.array([side * hw[j] * f * 0.72, 0.0])
                geos.append(bend.wrap(ribbon(np.array([a, (a + b) / 2 + np.array([0, 0.004]), b]), 0.0016, 0.0016, z0=T - 0.0006, taper=0.35, step=0.005, seg=3, slot='trim')))
    return geos


def primary(i):
    t = i / (FEATHERS - 1)
    L = 0.44 + 0.7 * t ** 0.9
    w = 0.088 + 0.026 * t
    return feather(L, w, curl=0.1 + 0.05 * t, slot='pale' if i % 2 else 'gold')


def secondary(i):
    t = i / (SECONDARIES - 1)
    L = 0.3 + 0.28 * t
    return feather(L, 0.08, curl=0.08, slot='gold' if i % 2 else 'pale')


def wing_root():
    prof = [(0.0, -0.03), (0.04, -0.03), (0.046, -0.018), (0.046, 0.018), (0.04, 0.03), (0.0, 0.03)]
    g = lathe(prof, seg=28, slot='trim').xform(M(r=(90, 0, 0)))
    ring = lathe([(0.05, -0.006), (0.058, 0.0), (0.05, 0.006), (0.046, 0.0)], seg=32, closed_profile=True, slot='pale').xform(M(r=(90, 0, 0)))
    return [g, ring] + gem_on(FLAT, 0.0, 0.0, 0.03, r=0.016, h=0.01)


def wing_arm():
    """Upper frame of the wing (along +x from the root) with two rows of coverts underneath."""
    arm_ctrl = [(0.0, -0.045, 1), (0.12, -0.06), (0.3, -0.05), (0.46, -0.02), (0.58, 0.03, 1), (0.48, 0.05), (0.3, 0.062), (0.12, 0.064), (0.0, 0.045, 1)]
    bend = Surface(lambda x, y: np.stack([x, y, -0.12 * x * x], axis=1))
    T = 0.016
    geos = [bend.wrap(slab(outline(arm_ctrl), t=T, bevel=0.004, step=0.006, slot='trim'))]
    loop = orient(resample(outline(arm_ctrl), 0.004), True)
    geos.append(bend.wrap(ribbon(offset(loop, 0.008), 0.0028, 0.0026, z0=T - 0.0008, closed=True, slot='pale')))
    geos.append(bend.wrap(ribbon(offset(loop, 0.016), 0.0018, 0.0016, z0=T - 0.0008, closed=True, slot='pale')))
    geos.append(bend.wrap(ribbon(spiral(0.08, 0.005, 0.032, 0.006, 1.3, start=math.pi, sign=1), 0.003, 0.003, z0=T - 0.0008, taper=0.12, slot='pale')))
    geos.append(bend.wrap(ribbon(spline([(0.13, 0.0), (0.3, 0.01), (0.47, 0.02)], False, 10), 0.003, 0.0026, z0=T - 0.0008, slot='pale')))
    geos.append(studs(bend, spline([(0.16, 0.03), (0.32, 0.038), (0.48, 0.03)], False, 8), every=0.04, z=T - 0.0006, closed=False))
    geos += gem_on(bend, 0.3, 0.008, T - 0.0006, r=0.012, h=0.008)
    # coverts: two rows of short feathers hanging from the arm, fixed to it
    for row, (n, base, span, Lmin, Lmax, zoff) in enumerate([(7, 0.04, 0.5, 0.17, 0.33, -0.012), (6, 0.08, 0.42, 0.1, 0.18, 0.004)]):
        for k in range(n):
            t = k / (n - 1)
            L = Lmin + (Lmax - Lmin) * t
            x = base + span * t
            ang = -100 + 40 * t
            for g in feather(L, 0.075 if row == 0 else 0.06, curl=0.08, slot='gold' if (k + row) % 2 else 'pale', barbs=row == 0):
                geos.append(g.xform(M((x, -0.02 - row * 0.012, zoff - 0.003 * k), (0, 0, ang - 90))))
    return geos
