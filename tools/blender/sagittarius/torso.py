"""Peitoral (chest + abdominal bands), Dorsal (back plate with wing sockets) and Saiote/Cinturão."""
import math

import numpy as np

from armorkit.kit import M, Geo, gem_on, lathe, offset, orient, resample, ribbon, slab, spiral, spline, studs, tube
from .common import back_surface, bump, chest_surface, interp, outline, sym, torso_w

T = 0.0065  # plate thickness


def _border(loop_ctrl, surf, inset=0.0065, w=0.0028, h=0.0022, z=T, slot='trim'):
    loop = orient(resample(outline(loop_ctrl), 0.003), True)
    path = offset(loop, inset)
    return surf.wrap(ribbon(path, w, h, z0=z - 0.0006, closed=True, slot=slot))


def _rivets(loop_ctrl, surf, inset=0.02, z=T, every=0.032, r=0.0038):
    loop = orient(resample(outline(loop_ctrl), 0.003), True)
    return studs(surf, offset(loop, inset), every=every, z=z - 0.0005, r=r, h=r * 0.8)


def _double(loop_ctrl, surf, z=T, inset=0.0125):
    return _border(loop_ctrl, surf, inset=inset, w=0.0017, h=0.0016, z=z, slot='pale')


def _relief(path, surf, w=0.0026, h=0.0024, z=T, slot='trim', taper=0.3):
    return surf.wrap(ribbon(np.asarray(path), w, h, z0=z - 0.0006, taper=taper, slot=slot))


def _pec_surface():
    base = chest_surface(pecs=False)
    def fn(x, y):
        P = base.fn(x, y)
        ax = np.abs(P[:, 0])
        P[:, 2] = P[:, 2] + bump(ax, y, 0.09, 0.06, 0.1, 0.085, 0.012, 1.2)
        return P
    from armorkit.kit import Surface
    return Surface(fn)


def chest():
    surf = chest_surface(pecs=False)
    half = [
        (0.0, -0.045), (0.06, -0.032), (0.13, -0.018), (0.2, 0.0), (0.262, 0.034),
        (0.292, 0.09), (0.278, 0.142), (0.222, 0.168), (0.168, 0.212, 1), (0.112, 0.2),
        (0.074, 0.166), (0.036, 0.14), (0.0, 0.132),
    ]
    ctrl = sym(half)
    geos = [surf.wrap(slab(outline(ctrl), t=T, bevel=0.0022, step=0.0045, slot='gold'))]
    geos.append(_border(ctrl, surf))
    geos.append(_double(ctrl, surf))
    # pectoral underline and the winged emblem on the sternum
    psurf = _pec_surface()
    for s in (1, -1):
        pec_ctrl = [(0.022 * s, 0.004), (0.08 * s, -0.012), (0.148 * s, -0.002), (0.188 * s, 0.036), (0.192 * s, 0.084),
                    (0.162 * s, 0.112), (0.112 * s, 0.118, 1), (0.066 * s, 0.096), (0.03 * s, 0.07)]
        if s < 0:
            pec_ctrl = pec_ctrl[::-1]
        pl = slab(outline(pec_ctrl), t=0.0065, bevel=0.0026, step=0.0045, slot='gold').xform(M((0, 0, T - 0.0015)))
        geos.append(psurf.wrap(pl))
        ploop = orient(resample(outline(pec_ctrl), 0.003), True)
        geos.append(psurf.wrap(ribbon(offset(ploop, 0.006), 0.0026, 0.0024, z0=T + 0.0044, closed=True, slot='trim')))
        geos.append(psurf.wrap(ribbon(spline([(0.05 * s, 0.03), (0.1 * s, 0.018), (0.15 * s, 0.035), (0.17 * s, 0.07)], False, 10), 0.0024, 0.0022, z0=T + 0.0044, slot='trim')))
        wing = spline([(0.008 * s, 0.098), (0.04 * s, 0.084), (0.078 * s, 0.098), (0.104 * s, 0.125), (0.112 * s, 0.152), (0.098 * s, 0.158)], False, 12)
        geos.append(_relief(wing, surf, w=0.0034, h=0.003))
        wing2 = spline([(0.03 * s, 0.112), (0.062 * s, 0.108), (0.086 * s, 0.128), (0.09 * s, 0.142)], False, 10)
        geos.append(_relief(wing2, surf, w=0.0024))
        sw = spiral(0.228 * s, 0.09, 0.022, 0.006, 1.25, start=-math.pi / 2 if s > 0 else -math.pi / 2, sign=s)
        geos.append(_relief(sw, surf, w=0.0024, taper=0.15))
    gem = [(0.0, 0.074, 1), (0.024, 0.1), (0.0, 0.13, 1), (-0.024, 0.1)]
    gsurf = chest_surface(pecs=False)
    geos.append(gsurf.wrap(slab(outline(gem, 4), t=T + 0.004, bevel=0.0025, step=0.003, slot='trim')))
    geos += gem_on(gsurf, 0.0, 0.1, T + 0.0035, r=0.0125, h=0.009, rot=45)
    geos.append(studs(gsurf, np.array([(-0.13, 0.17), (-0.065, 0.152), (0.0, 0.146), (0.065, 0.152), (0.13, 0.17)]), every=0.065, z=T - 0.0005, closed=False, r=0.0045, h=0.0036))
    # abdominal bands
    for k, (y0, y1, hw) in enumerate([(-0.085, -0.04, 0.128), (-0.14, -0.094, 0.118), (-0.195, -0.149, 0.11)]):
        band = [
            (0.0, y0 - 0.008), (hw * 0.5, y0 - 0.002), (hw, y0 + 0.006), (hw + 0.008, (y0 + y1) / 2),
            (hw - 0.004, y1, 1), (hw * 0.5, y1 + 0.004), (0.0, y1 + 0.002),
        ]
        bctrl = sym(band)
        bs = chest_surface(pecs=False)
        geos.append(bs.wrap(slab(outline(bctrl), t=T - 0.001, bevel=0.002, step=0.0045, slot='gold' if k != 1 else 'pale')))
        geos.append(_border(bctrl, bs, inset=0.005, w=0.0022, h=0.0018, z=T - 0.001))
        for sx in (-1, 1):
            geos.append(studs(bs, np.array([(sx * (hw - 0.012), (y0 + y1) / 2), (sx * (hw - 0.0121), (y0 + y1) / 2 + 0.0001)]), every=0.05, z=T - 0.0015, closed=False, r=0.004, h=0.003))
        geos.append(_relief([(0.0, y0 + 0.006), (0.0, y1 - 0.006)], bs, w=0.0026, z=T - 0.001, taper=0.4))
    return geos


def back():
    surf = back_surface()
    half = [
        (0.0, -0.13), (0.08, -0.12), (0.16, -0.1), (0.235, -0.04), (0.27, 0.05),
        (0.262, 0.13), (0.2, 0.172), (0.15, 0.21, 1), (0.1, 0.19), (0.05, 0.172), (0.0, 0.168),
    ]
    ctrl = sym(half)
    geos = [surf.wrap(slab(outline(ctrl), t=T, bevel=0.0022, step=0.0045, slot='gold')), _border(ctrl, surf), _double(ctrl, surf), _rivets(ctrl, surf, inset=0.022)]
    geos.append(_relief([(0.0, -0.11), (0.0, 0.15)], surf, w=0.005, h=0.004, taper=0.12))
    for s in (1, -1):
        blade = spline([(0.02 * s, 0.155), (0.12 * s, 0.14), (0.2 * s, 0.08), (0.2 * s, 0.0), (0.12 * s, -0.04), (0.04 * s, -0.06)], False, 12)
        geos.append(_relief(blade, surf, w=0.003))
        geos.append(_relief(spiral(0.14 * s, -0.08, 0.03, 0.008, 1.1, start=math.pi, sign=-s), surf, w=0.0024, taper=0.15))
    # wing sockets: bosses that reach back to the wing roots at (±0.09, 0.08, -0.15)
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
        from armorkit.kit import Surface
        def fn(x, y):
            th = x / 0.16
            r = r_fn(y)
            return np.stack([r * np.sin(th), y, r * 0.7 * np.cos(th)], axis=1)
        return Surface(fn)
    rs = ring_surface(lambda y: 0.163 + 0.0 * y)
    band = [(-0.497, -0.034, 1), (0.497, -0.034, 1), (0.497, 0.034, 1), (-0.497, 0.034, 1)]
    geos.append(rs.wrap(slab(outline(band, 2), t=0.007, bevel=0.0025, step=0.006, slot='gold')))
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
    geos += gem_on(rs, 0.0, 0.0, 0.0205, r=0.019, h=0.012, seg=6, rot=30)
    geos.append(studs(rs, np.array([(-0.47, 0.0), (-0.08, 0.0)]), every=0.065, z=0.0065, closed=False, r=0.004, h=0.003))
    geos.append(studs(rs, np.array([(0.08, 0.0), (0.47, 0.0)]), every=0.065, z=0.0065, closed=False, r=0.004, h=0.003))
    for s in (1, -1):
        geos.append(lathe([(0.0, 0.0), (0.018, 0.0), (0.02, 0.006), (0.012, 0.014), (0.0, 0.016)], seg=20, slot='pale').xform(M((0.163 * s * 0.98, 0, 0.0), (0, 0, -90 * s))))
    return geos


def skirt():
    """Saiote: big front shield with the trident relief, side tassets and a back flap."""
    from armorkit.kit import Surface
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
    geos.append(front.wrap(slab(outline(ctrl), t=0.0075, bevel=0.0025, step=0.0045, slot='pale')))
    geos.append(_border(ctrl, front, inset=0.007, w=0.003, h=0.0026, z=0.0075, slot='trim'))
    # trident / fleur relief
    stem = [(0.0, -0.035), (0.0, -0.27)]
    geos.append(_relief(stem, front, w=0.0045, h=0.0035, z=0.0075, taper=0.25))
    for s in (1, -1):
        arm = spline([(0.0, -0.08), (0.03 * s, -0.07), (0.062 * s, -0.09), (0.075 * s, -0.13), (0.06 * s, -0.17), (0.04 * s, -0.165)], False, 12)
        geos.append(_relief(arm, front, w=0.0036, h=0.003, z=0.0075))
        tip = spline([(0.012 * s, -0.04), (0.05 * s, -0.035), (0.085 * s, -0.05)], False, 8)
        geos.append(_relief(tip, front, w=0.0028, z=0.0075))
        geos.append(_relief(spiral(0.07 * s, -0.215, 0.022, 0.005, 1.2, start=math.pi * 0.5, sign=s), front, w=0.0026, z=0.0075, taper=0.12))
    head = [(0.0, -0.092, 1), (0.024, -0.122), (0.0, -0.155, 1), (-0.024, -0.122)]
    geos.append(front.wrap(slab(outline(head, 4), t=0.012, bevel=0.003, step=0.003, slot='trim')))
    geos += gem_on(front, 0.0, -0.122, 0.0115, r=0.013, h=0.009, rot=45)
    geos.append(_rivets(ctrl, front, inset=0.02, z=0.0075, every=0.035))
    geos.append(_double(ctrl, front, z=0.0075, inset=0.013))
    # side tassets
    side = hip_surface(0.185, 0.78, 0.2)
    tass = [(0.0, -0.2, 1), (0.05, -0.17), (0.07, -0.08), (0.066, 0.0, 1), (-0.066, 0.0, 1), (-0.07, -0.08), (-0.05, -0.17)]
    for s in (1, -1):
        g = slab(outline(tass), t=0.006, bevel=0.002, step=0.0045, slot='gold')
        geos.append(side.wrap(g.copy().xform(M((0.24 * s, -0.012, 0)))))
        geos.append(side.wrap(ribbon(offset(orient(resample(outline(tass), 0.003), True), 0.006) + np.array([0.24 * s, -0.012]), 0.0024, 0.002, z0=0.0055, closed=True, slot='trim')))
        geos.append(side.wrap(ribbon(spiral(0.24 * s, -0.08, 0.03, 0.006, 1.3, start=0, sign=s), 0.0024, 0.0022, z0=0.0055, taper=0.12, slot='trim')))
    back = hip_surface(0.17, 0.7, 0.12)
    bflap = [(0.0, -0.16, 1), (0.08, -0.12), (0.1, -0.02), (0.09, 0.0, 1), (-0.09, 0.0, 1), (-0.1, -0.02), (-0.08, -0.12)]
    g = slab(outline(bflap), t=0.006, bevel=0.002, step=0.0045, slot='gold').xform(M((0.5345, 0, 0)))
    geos.append(back.wrap(g))
    return geos
