"""Peitoral (chest + abdominal bands), Dorsal (back plate with wing sockets) and Saiote/Cinturão."""
import math

import numpy as np

from armorkit.kit import M, Surface, lathe, ribbon, slab, spiral, spline, star, studs, stroke
from .common import back_surface, bump, chased_plate, chest_surface, outline, plate_rim, plate_rivets, sym

T = 0.0065  # plate thickness


def _border(loop_ctrl, surf, inset=0.0065, w=0.0028, h=0.0022, z=T, slot='trim'):
    return plate_rim(surf, outline(loop_ctrl), inset, w, h, z - 0.0007, slot)


def _rivets(loop_ctrl, surf, inset=0.02, z=T, every=0.032, r=0.0038):
    return plate_rivets(surf, outline(loop_ctrl), inset, every, z - 0.0013, r)


def _double(loop_ctrl, surf, z=T, inset=0.0125):
    return _border(loop_ctrl, surf, inset=inset, w=0.0017, h=0.0016, z=z, slot='pale')


def _relief(path, surf, w=0.0026, h=0.0024, z=T, slot='trim', taper=0.3):
    return surf.wrap(ribbon(np.asarray(path), w, h, z0=z - 0.0006, taper=taper, slot=slot))


def _pec_surface():
    base = chest_surface(pecs=False)
    def fn(x, y):
        P = base.fn(x, y)
        ax = np.abs(x)
        ridge = 0.075 - 0.17 * (ax - 0.09)
        P[:, 2] += bump(ax, y - ridge, 0.108, 0, 0.11, 0.086, 0.014, 1.3)
        P[:, 2] += bump(ax, y - ridge, 0.105, 0, 0.088, 0.041, 0.009, 1.65)
        return P
    return Surface(fn)


def chest():
    surf = chest_surface(pecs=False)
    half = [
        (0.0, -0.045), (0.06, -0.032), (0.13, -0.018), (0.2, 0.0), (0.262, 0.034),
        (0.292, 0.09), (0.278, 0.142), (0.222, 0.168), (0.168, 0.212, 1), (0.112, 0.2),
        (0.074, 0.166), (0.036, 0.14), (0.0, 0.132),
    ]
    ctrl = sym(half)
    side_marks = []
    for s in (1, -1):
        side_marks.append((spline([(0.236 * s, 0.012), (0.266 * s, 0.062), (0.258 * s, 0.112), (0.222 * s, 0.146)], False, 14), 0.0022, 0.0026))
        side_marks.append((spline([(0.214 * s, 0.000), (0.240 * s, 0.050), (0.236 * s, 0.098)], False, 10), 0.0018, 0.0022))
    geos = [chased_plate(surf, outline(ctrl), T, side_marks, bevel=0.0022, step=0.0034, inner='inner', panel=0.021)]
    geos.append(_border(ctrl, surf))
    geos.append(_double(ctrl, surf))
    # Separate cast lobes with chased flame patterns and a narrow cut at the breastbone.
    psurf = _pec_surface()
    for s in (1, -1):
        pec_ctrl = [(0.013 * s, 0.041, 1), (0.058 * s, 0.012), (0.116 * s, 0.017), (0.180 * s, 0.037),
                    (0.219 * s, 0.071), (0.222 * s, 0.12), (0.168 * s, 0.170, 1),
                    (0.114 * s, 0.121), (0.051 * s, 0.087), (0.017 * s, 0.071)]
        # Sagittarius' wing on each pectoral: four cast feathers fanning out from a volute.
        marks = [(spiral(0.050 * s, 0.060, 0.016, 0.0025, 1.25, start=-math.pi / 2, sign=s, n=80), 0.0024, 0.0034)]
        pivot = np.array([0.060 * s, 0.062])
        for k, (tip, bulge) in enumerate((((0.200, 0.058), 0.010), ((0.199, 0.094), 0.012),
                                          ((0.176, 0.124), 0.012), ((0.140, 0.146), 0.010))):
            tip = np.array([tip[0] * s, tip[1]])
            axis = tip - pivot
            side = np.array([-axis[1], axis[0]]) / np.linalg.norm(axis)
            start = pivot + axis * 0.10
            leaf = spline([tuple(start), tuple(start + axis * 0.35 + side * bulge),
                           tuple(start + axis * 0.82 + side * bulge * 0.55), tuple(tip),
                           tuple(start + axis * 0.80 - side * bulge * 0.45), tuple(start + axis * 0.32 - side * bulge * 0.8)], True, 14)
            marks.append((leaf, 0.0021, 0.0030, True))
            marks.append((spline([tuple(start + axis * 0.08), tuple(start + axis * 0.5 + side * bulge * 0.12),
                                  tuple(start + axis * 0.86)], False, 12), 0.0013, 0.0018))
        marks.append((spline([(0.032 * s, 0.046), (0.07 * s, 0.032), (0.12 * s, 0.036), (0.17 * s, 0.046)], False, 14), 0.0022, 0.0034))
        geos.append(chased_plate(psurf, outline(pec_ctrl), 0.015, marks, bevel=0.0042, step=0.0020, lift=0.001, panel=0.016))
        geos.append(_border(pec_ctrl, psurf, inset=0.0075, w=0.0024, z=0.0155))
        # Swept collar flange: a real edge break between pectoral and shoulder, visible in profile.
        collar = [(0.030 * s, 0.094, 1), (0.086 * s, 0.111), (0.143 * s, 0.161), (0.169 * s, 0.208, 1),
                  (0.143 * s, 0.201), (0.094 * s, 0.145), (0.038 * s, 0.125)]
        geos.append(chased_plate(psurf, outline(collar), 0.013, [], bevel=0.004, step=0.0032, lift=0.004, slot='trim'))
        flame = spline([(0.201 * s, 0.031), (0.252 * s, 0.056), (0.266 * s, 0.099), (0.231 * s, 0.124)], False, 13)
        geos.append(_relief(flame, surf, w=0.0044, h=0.0052))
    badge = outline(sym([(0, 0.032, 1), (0.022, 0.063), (0.042, 0.103, 1),
                         (0.022, 0.108), (0, 0.133, 1)]))
    geos.append(surf.wrap(slab(badge, t=0.020, bevel=0.005, step=0.0027, slot='trim')))
    geos.append(plate_rim(surf, badge, 0.0065, 0.0016, 0.0017, 0.0187, 'gold'))
    emblem = slab(outline(star(0, 0.083, 0.026, 0.010, 4), 2), t=0.007, bevel=0.0022, step=0.0018, slot='pale')
    geos.append(surf.wrap(emblem.xform(M((0, 0, 0.017)))))
    # Overlapping abdominal lames: each one rides over the next, so no undersuit is needed and
    # the hollow inside shows through the open sides and the back.
    for k, (y0, y1, hw) in enumerate([(-0.093, -0.028, 0.132), (-0.150, -0.082, 0.123), (-0.207, -0.139, 0.114)]):
        lift = 0.0045 * (2 - k)
        band = [
            (0.0, y0 - 0.008), (hw * 0.5, y0 - 0.002), (hw, y0 + 0.006), (hw + 0.008, (y0 + y1) / 2),
            (hw - 0.004, y1 + 0.005, 1), (hw * 0.5, y1 + 0.012), (0.0, y1 + 0.009),
        ]
        bctrl = sym(band)
        band_t = 0.0085 - k * 0.0008
        paths = []
        for sx in (-1, 1):
            path = spline([(sx * 0.030, y0 + 0.004), (sx * hw * 0.52, y0 + 0.010),
                           (sx * hw * 0.80, y0 + 0.024), (sx * hw * 0.74, y1 - 0.004)], False, 12)
            paths.append((path, 0.0019, 0.0026))
            paths.append((spline([(sx * hw * 0.30, y1 - 0.004), (sx * hw * 0.55, y1 - 0.012),
                                  (sx * hw * 0.70, (y0 + y1) / 2)], False, 10), 0.0015, 0.0018))
        geos.append(chased_plate(surf, outline(bctrl), band_t, paths, bevel=0.0026, step=0.0020,
                                 lift=lift, inner='inner', panel=0.012))
        geos.append(_border(bctrl, surf, inset=0.0055, w=0.0016, h=0.0018, z=band_t + lift))
        keel = outline(sym([(0, y0 + 0.001, 1), (0.019, y0 + 0.011), (0.024, y1 - 0.009),
                            (0.013, y1 + 0.002), (0, y1 + 0.006, 1)]))
        geos.append(surf.wrap(slab(keel, t=0.006, bevel=0.0024, step=0.0022, slot='trim')
                              .xform(M((0, 0, band_t + lift - 0.002)))))
        geos.append(plate_rivets(surf, outline(bctrl), 0.012, 0.09, band_t + lift - 0.001, r=0.0026))
    return geos


def back():
    surf = back_surface()
    half = [
        (0.0, -0.13), (0.08, -0.12), (0.16, -0.1), (0.235, -0.04), (0.27, 0.05),
        (0.262, 0.13), (0.2, 0.172), (0.15, 0.21, 1), (0.1, 0.19), (0.05, 0.172), (0.0, 0.168),
    ]
    ctrl = sym(half)
    low = []
    for s in (1, -1):
        low.append((spline([(0.05 * s, -0.112), (0.13 * s, -0.098), (0.205 * s, -0.052), (0.236 * s, 0.02)], False, 16), 0.0024, 0.0028))
        low.append((spline([(0.21 * s, 0.13), (0.17 * s, 0.168), (0.11 * s, 0.176)], False, 10), 0.0020, 0.0024))
    geos = [chased_plate(surf, outline(ctrl), T, low, bevel=0.0022, step=0.0034, inner='inner', panel=0.032),
            _border(ctrl, surf), _double(ctrl, surf), _rivets(ctrl, surf, inset=0.022)]
    geos.append(_relief([(0.0, -0.11), (0.0, 0.15)], surf, w=0.005, h=0.004, taper=0.12))
    for s in (1, -1):
        blade = spline([(0.02 * s, 0.155), (0.12 * s, 0.14), (0.2 * s, 0.08), (0.2 * s, 0.0), (0.12 * s, -0.04), (0.04 * s, -0.06)], False, 12)
        surround = stroke(blade, [0.007, 0.031, 0.041, 0.037, 0.024, 0.003])
        geos.append(chased_plate(surf, surround, 0.011, [(blade, 0.003, 0.0044)], bevel=0.003, step=0.0023, lift=T - 0.003, slot='gold'))
        geos.append(_relief(spiral(0.14 * s, -0.08, 0.03, 0.008, 1.1, start=math.pi, sign=-s), surf, w=0.0024, taper=0.15))
    return geos


def back_sockets():
    """Wing sockets: bosses that reach back to the wing roots at (±0.09, 0.08, -0.15). A separate
    node, hidden when the back plate becomes the centaur's saddle in the object form."""
    geos = []
    for s in (1, -1):
        prof = [(0.0, 0.0), (0.032, 0.0), (0.036, 0.008), (0.03, 0.024), (0.024, 0.036), (0.0, 0.04)]
        boss = lathe(prof, seg=28, slot='trim').xform(M((0.09 * s, 0.08, -0.098), (-90, 0, 0)))
        geos.append(boss)
        ring = lathe([(0.036, 0.0), (0.044, 0.004), (0.042, 0.01), (0.034, 0.012), (0.036, 0.0)], seg=32, closed_profile=True, slot='pale')
        geos.append(ring.xform(M((0.09 * s, 0.08, -0.1), (-90, 0, 0))))
    return geos


def belt():
    """Cinturão: segmented waist band with the hexagonal centre plate."""
    geos = []
    def ring_surface(r_fn):
        def fn(x, y):
            th = x / 0.16
            r = r_fn(y)
            return np.stack([r * np.sin(th), y, r * 0.7 * np.cos(th)], axis=1)
        return Surface(fn)
    rs = ring_surface(lambda y: 0.163 + 0.0 * y)
    # wraps the full waist (2*pi*0.16 = 1.005) with the ends overlapping slightly at the back
    band = [(-0.507, -0.034, 1), (0.507, -0.034, 1), (0.507, 0.034, 1), (-0.507, 0.034, 1)]
    geos.append(rs.wrap(slab(outline(band, 2), t=0.007, bevel=0.0025, step=0.006, slot='gold', inner='inner')))
    for y in (-0.024, 0.024):
        geos.append(rs.wrap(ribbon(np.array([[-0.49, y], [0.49, y]]), 0.0035, 0.003, z0=0.0065, taper=0.02, slot='trim')))
    for x in np.linspace(-0.45, 0.45, 7):
        if abs(x) < 0.05:
            continue
        geos.append(rs.wrap(ribbon(np.array([[x, -0.016], [x, 0.016]]), 0.0025, 0.0022, z0=0.0065, taper=0.3, slot='trim')))
    hexa = [(0.0, -0.05, 1), (0.046, -0.026, 1), (0.046, 0.026, 1), (0.0, 0.05, 1), (-0.046, 0.026, 1), (-0.046, -0.026, 1)]
    geos.append(rs.wrap(slab(outline(hexa, 2), t=0.016, bevel=0.004, step=0.004, slot='trim')))
    inner = [(x * 0.62, y * 0.62) + tuple(r) for (x, y, *r) in hexa]
    geos.append(rs.wrap(slab(outline(inner, 2), t=0.005, bevel=0.002, step=0.003, slot='pale').xform(M((0, 0, 0.0155)))))
    crown = star(0, 0, 0.024, 0.008, 4)
    geos.append(rs.wrap(slab(outline(crown, 2), t=0.007, bevel=0.0022, step=0.0018, slot='trim')
                        .xform(M((0, 0, 0.0195)))))
    geos.append(studs(rs, np.array([(-0.47, 0.0), (-0.08, 0.0)]), every=0.065, z=0.0065, closed=False, r=0.004, h=0.003))
    geos.append(studs(rs, np.array([(0.08, 0.0), (0.47, 0.0)]), every=0.065, z=0.0065, closed=False, r=0.004, h=0.003))
    for s in (1, -1):
        geos.append(lathe([(0.0, 0.0), (0.018, 0.0), (0.02, 0.006), (0.012, 0.014), (0.0, 0.016)], seg=20, slot='pale').xform(M((0.163 * s * 0.98, 0, 0.0), (0, 0, -90 * s))))
    return geos


def skirt():
    """Saiote: big front shield with the trident relief, side tassets and a back flap."""
    def hip_surface(r=0.2, rz=0.72, tilt=0.12):
        def fn(x, y):
            th = x / r
            rr = r + (-y) * tilt
            return np.stack([rr * np.sin(th), y, rr * rz * np.cos(th)], axis=1)
        return Surface(fn)
    geos = []
    front = hip_surface(0.172, 0.74, 0.16)
    half = [(0.0, -0.32, 1), (0.05, -0.262), (0.096, -0.19), (0.118, -0.1), (0.122, -0.03), (0.112, 0.0, 1), (0.0, 0.0)]
    ctrl = sym(half)
    marks = []
    for s in (1, -1):
        vine = spline([(0.015 * s, -0.263), (0.057 * s, -0.221), (0.068 * s, -0.175),
                        (0.039 * s, -0.126), (0.044 * s, -0.078), (0.086 * s, -0.057),
                        (0.082 * s, -0.103), (0.063 * s, -0.105)], False, 18)
        marks.append((vine, 0.0033, 0.0058))
        marks.append((spiral(0.069 * s, -0.176, 0.019, 0.003, 1.16, start=math.pi * 0.5, sign=s), 0.0026, 0.0044))
    geos.append(chased_plate(front, outline(ctrl), 0.013, marks, bevel=0.0044, step=0.0025, inner='inner', panel=0.02))
    geos.append(_border(ctrl, front, inset=0.009, w=0.003, h=0.0026, z=0.013, slot='trim'))
    spear = outline(sym([(0, -0.292, 1), (0.019, -0.241), (0.023, -0.197), (0.014, -0.147),
                          (0.031, -0.103, 1), (0.014, -0.078), (0, -0.045, 1)]))
    shaft = spline([(0, -0.265), (0, -0.18), (0, -0.093), (0, -0.068)], False, 12)
    geos.append(chased_plate(front, spear, 0.010, [(shaft, 0.0024, 0.0037)], bevel=0.0034, step=0.0024, lift=0.010, slot='trim'))
    # side tassets
    side = hip_surface(0.185, 0.78, 0.2)
    for s in (1, -1):
        for i in range(2):
            x = s * (0.227 + 0.095 * i)
            y = -0.019 - 0.019 * i
            tasset = outline([(x, y - 0.223 + i * 0.048, 1), (x + s * 0.051, y - 0.16),
                              (x + s * 0.067, y - 0.046), (x + s * 0.051, y + 0.010, 1),
                              (x - s * 0.064, y + 0.003), (x - s * 0.064, y - 0.112)])
            cut = spiral(x, y - 0.092, 0.037, 0.004, 1.23, start=math.pi / 2, sign=s)
            geos.append(chased_plate(side, tasset, 0.012, [(cut, 0.0026, 0.0046)], step=0.0028,
                                     bevel=0.004, lift=i * -0.004, slot='gold', inner='inner', panel=0.015))
            geos.append(plate_rim(side, tasset, 0.007, 0.002, 0.0022, 0.011 - i * 0.004, 'trim'))
    back = hip_surface(0.17, 0.7, 0.12)
    bflap = [(0.0, -0.16, 1), (0.08, -0.12), (0.1, -0.02), (0.09, 0.0, 1), (-0.09, 0.0, 1), (-0.1, -0.02), (-0.08, -0.12)]
    shifted = [(x + 0.5345, y) + tuple(r) for x, y, *r in bflap]
    geos.append(chased_plate(back, outline(shifted), 0.006, [], bevel=0.002, step=0.0034, inner='inner', panel=0.013))
    return geos
