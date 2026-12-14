"""Ombreira (the wide upturned pauldron) and Asa (wing: root, arm with two rows of coverts,
articulated secondaries and long flame-shaped primaries with barbs)."""
import math

import numpy as np

from armorkit.kit import FLAT, M, Geo, Surface, dense, gem_on, lathe, ribbon, slab, spiral, spline, studs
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
    geos = [chased_plate(surf, outline(ctrl), T, [], bevel=0.0026, step=0.0036, inner='inner', panel=0.032)]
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
    # Third tier: a pointed ridge plate riding the crown of the pauldron, out to the upturned tip.
    top2 = _pad_surface(lift=T + 0.0075)
    ridge = [(-0.070, 0.0, 1), (-0.030, 0.030), (0.060, 0.044), (0.150, 0.034), (0.238, 0.006, 1),
             (0.150, -0.022), (0.060, -0.034), (-0.030, -0.026)]
    # three cast feathers fanning out of a volute toward the upturned tip
    rmarks = [(spiral(-0.030, 0.0, 0.018, 0.003, 1.2, start=0.0, sign=1, n=70), 0.0020, 0.0030)]
    for tip, bulge in (((0.205, 0.004), 0.010), ((0.150, 0.026), 0.008), ((0.150, -0.022), 0.008)):
        base = np.array([0.0, 0.0])
        axis = np.array(tip) - base
        side = np.array([-axis[1], axis[0]]) / np.linalg.norm(axis)
        leaf = spline([tuple(base), tuple(base + axis * 0.4 + side * bulge), tuple(tip),
                       tuple(base + axis * 0.45 - side * bulge * 0.8)], True, 14)
        rmarks.append((leaf, 0.0018, 0.0026, True))
        rmarks.append((spline([tuple(base + axis * 0.08), tuple(base + axis * 0.85)], False, 6), 0.0011, 0.0015))
    geos.append(chased_plate(top2, outline(ridge), 0.0085, rmarks, bevel=0.0032, step=0.0022, slot='gold'))
    geos.append(plate_rim(top2, outline(ridge), 0.0055, 0.0017, 0.0018, 0.0078, 'trim'))
    geos.append(plate_rivets(top2, outline(ridge), 0.014, 0.045, 0.0072, r=0.0028))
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
        geos.append(chased_plate(arm, loop, 0.007, [], bevel=0.0025, step=0.0032, inner='inner', panel=0.011).xform(place))
        geos.append(plate_rim(arm, loop, 0.006, 0.0017, 0.0019, 0.006, 'trim').xform(place))
        geos.append(plate_rivets(arm, loop, 0.016, 0.052, 0.0054, r=0.0028).xform(place))
    return geos


# ---------------------------------------------------------------- wing

FEATHERS = 10
SECONDARIES = 7


def feather(L, w, curl=0.12, slot='gold', rib=True, barbs=True):
    """Polished cast blade feather, as on the collectible figure: lens-shaped section with a raised
    spine, a bevelled facet along both edges and (barbs=True) an engraved line between them.
    Thin crisp edges, a narrow root and a long pointed tip curling back by `curl`."""
    stations = dense(max(90, int(L / 0.0022)), 40)
    section = dense(104, 48)
    s = np.linspace(0, 1, stations)[:, None]
    a = np.linspace(0, math.tau, section, endpoint=False)[None, :]
    u = np.broadcast_to(np.cos(a), (stations, section))
    top = np.sin(a) >= 0
    au = np.abs(u)
    # planform: narrow quill, widest near a third of the length, long concave taper to the point
    body = np.clip(s / 0.08, 0, 1) ** 0.5
    hw = w * 0.66 * (0.34 + 0.66 * body) * (1 - s) ** 0.62 * (1 + 0.9 * s * (1 - s))
    hw = np.maximum(hw, 0.0006)
    camber = 0.05 * L * np.sin(math.pi * s) * (1 - s) - curl * L * s ** 3
    x = camber + hw * u * np.where(u < 0, 0.78, 1.0)
    y = L * s + 0.006 * L * au ** 2 * (1 - s)
    T = min(0.0105, w * 0.11) * (1 - 0.65 * s ** 1.6)
    ring = np.sqrt(np.maximum(1 - u * u, 0))
    lens = 0.32 + 0.68 * (1 - au) ** 1.15
    spine = 0.85 * np.exp(-(u / 0.075) ** 2) if rib else 0.0
    facet = 0.22 * np.clip((au - 0.74) / 0.26, 0, 1)
    h_top = T * (lens + spine - facet)
    if barbs:
        # three engraved vanes per side, staggered like the cast feathers of the figure
        for at, start, stop, depth in ((0.34, 0.10, 0.80, 0.34), (0.52, 0.05, 0.90, 0.42), (0.70, 0.14, 0.72, 0.30)):
            fade = np.clip((s - start) / 0.05, 0, 1) * np.clip((stop - s) / 0.12, 0, 1)
            wall = np.clip((np.abs(au - at) / 0.032 - 0.45) / 0.55, 0, 1)
            h_top = h_top - T * depth * fade * (1 - wall * wall * (3 - 2 * wall))
    h_bot = T * (0.30 * lens + 0.35 * spine)
    if barbs:
        # the reverse is cast too: two shallow vanes either side of the spine
        for at, start, stop in ((0.40, 0.12, 0.78), (0.62, 0.18, 0.66)):
            fade = np.clip((s - start) / 0.05, 0, 1) * np.clip((stop - s) / 0.12, 0, 1)
            wall = np.clip((np.abs(au - at) / 0.03 - 0.45) / 0.55, 0, 1)
            h_bot = h_bot - T * 0.11 * fade * (1 - wall * wall * (3 - 2 * wall))
    z0 = 0.004 - 0.083 * y * y - 1.25 * x * x
    z = z0 + np.where(top, h_top, -h_bot) * ring
    vertices = np.stack([x, y, z], axis=-1).reshape(-1, 3).tolist()
    tip = len(vertices)
    vertices.append((camber[-1, 0], L * 1.004, 0.004 - 0.083 * L ** 2 - 1.25 * camber[-1, 0] ** 2))
    faces = [tuple(reversed(range(section)))]
    for i in range(stations - 1):
        for j in range(section):
            k = (j + 1) % section
            faces.append((i * section + j, i * section + k, (i + 1) * section + k, (i + 1) * section + j))
    last = (stations - 1) * section
    for j in range(section):
        faces.append((last + j, last + (j + 1) % section, tip))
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
    # domed on both faces, so the socket reads as a cast hinge from behind as well
    prof = [(0.0, -0.046), (0.016, -0.044), (0.030, -0.038), (0.041, -0.028), (0.046, -0.016),
            (0.046, 0.016), (0.041, 0.028), (0.030, 0.036), (0.0, 0.039)]
    g = lathe(prof, seg=40, slot='trim').xform(M(r=(90, 0, 0)))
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
    geos = [chased_plate(bend, outline(arm_ctrl), T, marks, bevel=0.004, step=0.003, slot='gold', panel=0.026)]
    geos += _rings(bend, arm_ctrl, T, slot='pale')
    # Raised crest plate: a flame sweeping out along the leading edge, with its own engraving.
    crest = [(0.03, 0.040, 1), (0.10, 0.082), (0.22, 0.110), (0.36, 0.104), (0.47, 0.098), (0.575, 0.112, 1),
             (0.47, 0.066), (0.36, 0.060), (0.24, 0.058), (0.13, 0.036), (0.06, 0.016)]
    up = Surface(lambda x, y: bend.fn(x, y) + np.array([0.0, 0.0, T - 0.003]))
    cmarks = [(spline([(0.07, 0.034), (0.18, 0.070), (0.32, 0.083), (0.45, 0.080), (0.55, 0.103)], False, 18),
               0.0030, 0.0040)]
    geos.append(chased_plate(up, outline(crest), 0.011, cmarks, bevel=0.0034, step=0.0028, slot='trim'))
    geos.append(plate_rim(up, outline(crest), 0.0065, 0.0019, 0.0019, 0.0102, 'gold'))
    # Metal scales overlapping along the lower edge of the beam, like the alula of a real wing.
    for k in range(6):
        cx = 0.085 + 0.074 * k
        cy = -0.070 + 0.010 * k
        sz = 0.078 - 0.005 * k
        scale = [(cx - sz * 0.62, cy + sz * 0.30, 1), (cx, cy + sz * 0.46), (cx + sz * 0.62, cy + sz * 0.30, 1),
                 (cx + sz * 0.46, cy - sz * 0.30), (cx + sz * 0.10, cy - sz * 0.80, 1), (cx - sz * 0.34, cy - sz * 0.42)]
        lift = Surface(lambda x, y, k=k: bend.fn(x, y) + np.array([0.0, 0.0, T - 0.006 + 0.0022 * k]))
        loop = outline(scale)
        vein = spline([(cx, cy + sz * 0.28), (cx + sz * 0.05, cy - sz * 0.15), (cx + sz * 0.10, cy - sz * 0.62)], False, 10)
        geos.append(chased_plate(lift, loop, 0.007, [(vein, 0.0020, 0.0026)], bevel=0.0026, step=0.0022,
                                 slot='gold' if k % 2 else 'trim'))
        geos.append(plate_rim(lift, loop, 0.0045, 0.0014, 0.0015, 0.0064, 'pale'))
    geos.append(bend.wrap(ribbon(spiral(0.08, 0.005, 0.032, 0.006, 1.3, start=math.pi, sign=1), 0.003, 0.003, z0=T - 0.0008, taper=0.12, slot='pale')))
    geos.append(studs(bend, spline([(0.16, 0.022), (0.32, 0.030), (0.48, 0.034)], False, 8), every=0.04, z=T - 0.0006, closed=False))
    # Underside of the hinge beam, visible as the feathers fan out in Object mode.
    underside = Surface(lambda x, y: np.stack([x, -y, -0.12 * x * x + 0.001], axis=1))
    shield = [(0.025, 0, 1), (0.104, -0.039), (0.277, -0.041), (0.415, -0.023), (0.528, -0.017, 1),
              (0.435, 0.012), (0.319, 0.020), (0.126, 0.021)]
    geos.append(chased_plate(underside, outline(shield), 0.007, [], bevel=0.0026, step=0.0036, panel=0.012))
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
