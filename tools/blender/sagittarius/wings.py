"""Ombreira (the wide upturned pauldron) and Asa (wing: root, arm with two rows of coverts,
articulated secondaries and long flame-shaped primaries with barbs)."""
import math

import numpy as np

from armorkit.kit import FLAT, M, Geo, Surface, gem_on, lathe, ribbon, slab, spiral, spline, studs
from .common import chased_plate, outline, plate_rim, plate_rivets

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
    return [plate_rim(surf, outline(ctrl), i, ww, ww * 0.85, T - 0.001, slot) for i, ww in zip(insets, w)]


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
    geos.append(plate_rivets(surf, outline(ctrl), 0.022, 0.038, T - 0.0015, r=0.0032))
    # raised top layer: a second, smaller plate following the same curve
    top = [(-0.095, 0.0, 1), (-0.044, 0.053), (0.048, 0.081), (0.134, 0.063), (0.227, 0.011, 1),
           (0.135, -0.050), (0.049, -0.084), (-0.047, -0.054)]
    up = _pad_surface(lift=T - 0.001)
    marks = [(spiral(0.12, 0, 0.039, 0.005, 1.3, start=math.pi, n=96), 0.0028, 0.0052)]
    for sign in (-1, 1):
        curl = spline([(-0.068, 0), (-0.025, 0.040 * sign), (0.037, 0.044 * sign),
                       (0.060, 0.026 * sign), (0.039, 0.013 * sign), (0.026, 0.025 * sign)], False, 16)
        marks.append((curl, 0.0027, 0.0040))
    geos.append(chased_plate(up, outline(top), 0.010, marks, bevel=0.0038, step=0.0023, slot='gold'))
    geos += _rings(up, top, 0.010, insets=(0.009,), w=(0.0025,), slot='trim')
    flange = [(0.018, -0.016, 1), (0.050, -0.033), (0.128, -0.022), (0.225, 0.01, 1),
              (0.141, 0.001), (0.073, -0.011)]
    geos.append(chased_plate(up, outline(flange), 0.009, [], bevel=0.0035, step=0.0029, lift=0.007, slot='trim'))
    return geos


def shoulder_lames():
    # Scalloped upper-arm lames descend from the underside of the pauldron.
    geos = []
    for k in range(4):
        top_y = 0.023 - k * 0.046
        r = 0.083 - k * 0.0068
        arm = Surface(lambda x, y: np.stack([r * np.cos(x / r), y, -0.9 * r * np.sin(x / r)], axis=1))
        w = 0.116 - k * 0.011
        lame = [(-w, top_y + 0.006, 1), (0.0, top_y + 0.014), (w, top_y + 0.006, 1),
                (0.91 * w, top_y - 0.035), (0.46 * w, top_y - 0.047), (0.0, top_y - 0.064, 1),
                (-0.46 * w, top_y - 0.047), (-0.91 * w, top_y - 0.035)]
        loop = outline(lame)
        place = M((0.034, 0.0, 0.0), (0, 0, 18))
        geos.append(arm.wrap(slab(loop, t=0.007, bevel=0.0025, step=0.0045, slot='gold')).xform(place))
        geos.append(plate_rim(arm, loop, 0.006, 0.0017, 0.0019, 0.006, 'trim').xform(place))
        geos.append(plate_rivets(arm, loop, 0.016, 0.052, 0.0054, r=0.0028).xform(place))
    return geos


# ---------------------------------------------------------------- wing

FEATHERS = 10
SECONDARIES = 7


def feather(L, w, curl=0.12, slot='gold', rib=True, barbs=True):
    """Loft a solid feather with a high spine, cut edges and swept fluting on both faces."""
    stations = max(42, int(L / 0.0044))
    section = 48
    s = np.linspace(0, 1, stations, endpoint=False)[:, None]
    a = np.linspace(0, math.tau, section, endpoint=False)[None, :]
    u = np.broadcast_to(np.cos(a), (stations, section))
    edge = np.abs(u)
    progress = np.minimum(1.0, 12 * s) * (1 - s ** 4)
    camber = 0.05 * L * np.sin(math.pi * s) * (1 - s) - curl * L * s ** 3
    hw = w * (0.26 + 1.10 * s * (1 - s) ** 0.58) * (1 - s ** 5) * 0.85
    spine = np.exp(-np.square(u / 0.19)) if rib else 0.0
    # Relief comes from the cross-section itself: the chevrons curve toward the tips.
    phase = s * max(4, round(L / 0.067)) - 0.87 * edge ** 1.45 + 0.19 * u
    channels = (0.5 + 0.5 * np.cos(math.tau * phase)) ** 3
    flutes = channels * edge ** 0.62 * (1 - edge ** 8) if barbs else 0.0
    thickness = min(0.012, w * 0.17)
    height = thickness * (0.38 + progress * (0.28 + 0.70 * spine - 0.18 * flutes))
    bevel = 1 + 0.17 * np.exp(-np.square((edge - 0.94) / 0.06))
    x = camber + hw * u * np.where(u < 0, 0.8, 1.0)
    y = L * s + progress * min(0.008, L * 0.04) * edge ** 2
    z = 0.004 - 0.083 * y * y - 1.25 * x * x + height * np.sin(a) * bevel * (1 - s ** 8)
    vertices = np.stack([x, y, z], axis=-1).reshape(-1, 3).tolist()
    vertices.append((-curl * L, L, 0.004 - 0.083 * L ** 2 - 1.25 * (curl * L) ** 2))
    faces = [tuple(reversed(range(section)))]
    for i in range(stations - 1):
        for j in range(section):
            k = (j + 1) % section
            faces.append((i * section + j, i * section + k, (i + 1) * section + k, (i + 1) * section + j))
    last = (stations - 1) * section
    for j in range(section):
        faces.append((last + j, last + (j + 1) % section, len(vertices) - 1))
    return [Geo(vertices, faces, slot)]


def primary(i):
    t = i / (FEATHERS - 1)
    L = 0.50 + 0.63 * t ** 0.79
    w = 0.112 + 0.050 * t
    return feather(L, w, curl=0.076 + 0.098 * t, slot='trim' if i in (3, 6, 9) else 'gold')


def secondary(i):
    t = i / (SECONDARIES - 1)
    L = 0.3 + 0.28 * t
    return feather(L, 0.10, curl=0.095, slot='gold' if i % 2 else 'trim')


def wing_root():
    prof = [(0.0, -0.03), (0.04, -0.03), (0.046, -0.018), (0.046, 0.018), (0.04, 0.03), (0.0, 0.03)]
    g = lathe(prof, seg=28, slot='trim').xform(M(r=(90, 0, 0)))
    ring = lathe([(0.05, -0.006), (0.058, 0.0), (0.05, 0.006), (0.046, 0.0)], seg=32, closed_profile=True, slot='pale').xform(M(r=(90, 0, 0)))
    return [g, ring] + gem_on(FLAT, 0.0, 0.0, 0.03, r=0.016, h=0.01)


def wing_arm():
    """Upper frame of the wing (along +x from the root) with two rows of coverts underneath."""
    arm_ctrl = [(0.0, -0.043, 1), (0.09, -0.067), (0.29, -0.056), (0.43, -0.005), (0.58, 0.098, 1),
                (0.421, 0.082), (0.28, 0.12), (0.167, 0.119), (0.072, 0.085), (0.0, 0.041, 1)]
    bend = Surface(lambda x, y: np.stack([x, y, -0.12 * x * x + 0.007 * np.sin(x * 4.9)], axis=1))
    T = 0.016
    marks = [(spline([(0.030, 0), (0.114, 0.031), (0.254, 0.064), (0.425, 0.040),
                      (0.534, 0.081)], False, 19), 0.0042, 0.0056)]
    geos = [chased_plate(bend, outline(arm_ctrl), T, marks, bevel=0.004, step=0.004, slot='gold')]
    geos += _rings(bend, arm_ctrl, T, slot='pale')
    geos.append(bend.wrap(ribbon(spiral(0.08, 0.005, 0.032, 0.006, 1.3, start=math.pi, sign=1), 0.003, 0.003, z0=T - 0.0008, taper=0.12, slot='pale')))
    geos.append(bend.wrap(ribbon(spline([(0.13, 0.0), (0.3, 0.01), (0.47, 0.02)], False, 10), 0.003, 0.0026, z0=T - 0.0008, slot='pale')))
    geos.append(studs(bend, spline([(0.16, 0.03), (0.32, 0.038), (0.48, 0.03)], False, 8), every=0.04, z=T - 0.0006, closed=False))
    # Underside of the hinge beam, visible as the feathers fan out in Object mode.
    underside = Surface(lambda x, y: np.stack([x, -y, -0.12 * x * x + 0.001], axis=1))
    shield = [(0.025, 0, 1), (0.104, -0.039), (0.277, -0.041), (0.415, -0.023), (0.528, -0.017, 1),
              (0.435, 0.012), (0.319, 0.020), (0.126, 0.021)]
    geos.append(underside.wrap(slab(outline(shield), t=0.007, bevel=0.0026, step=0.005, slot='gold')))
    geos.append(plate_rim(underside, outline(shield), 0.006, 0.0019, 0.002, 0.0062, 'pale'))
    for i in range(6):
        x = 0.105 + i * 0.062
        vane = spline([(x - 0.035, -0.019), (x, -0.015), (x + 0.024, 0.002), (x + 0.046, 0.007)], False, 7)
        geos.append(underside.wrap(ribbon(vane, 0.0021, 0.0022, z0=0.0063, taper=0.36)))
    for i in range(FEATHERS):
        x = 0.05 + 0.048 * i
        geos.append(lathe([(0, 0), (0.016, 0), (0.016, 0.004), (0.011, 0.007), (0, 0.007)],
                          seg=24, slot='gold').xform(M((x, -0.021, -0.12 * x * x + 0.001), (-90, 0, 0))))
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
