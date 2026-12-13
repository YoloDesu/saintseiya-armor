"""Bracelete, Manopla, Coxal (with knee guard) and Perneira (greave, ankle wings and boot).
All built for the left side; the viewer mirrors them for the right."""
import math

import numpy as np

from armorkit.kit import FLAT, M, Surface, aim_matrix, ellipsoid, gem_on, lathe, ribbon, slab, spiral, spline, tube
from .common import bump, cylinder, interp, outline, plate_rim, plate_rivets
from .wings import feather


def _deco(surf, ctrl, T, inset=0.0055, w=0.0024, h=0.0022, slot='trim'):
    return plate_rim(surf, outline(ctrl), inset, w, h, T - 0.0007, slot)


def _extras(surf, ctrl, T, inset=0.019, every=0.03):
    loop = outline(ctrl)
    return [plate_rim(surf, loop, 0.011, 0.0016, 0.0015, T - 0.0008, 'pale'),
            plate_rivets(surf, loop, inset, every, T - 0.0013, r=0.0034)]


def _line(surf, pts, T, w=0.0024, h=0.0022, slot='trim', taper=0.25, closed=False):
    return surf.wrap(ribbon(np.asarray(pts), w, h, z0=T - 0.0006, taper=taper, closed=closed, slot=slot))


def bracer():
    """Forearm guard: origin at the elbow, wrist at y=-0.26, outer side +x, high flared fin."""
    R = 0.052
    surf = cylinder(lambda y: interp(y, [-0.27, -0.2, -0.1, 0.0, 0.1], [0.045, 0.048, 0.056, 0.058, 0.062]), rz=0.92, R=R)
    d = lambda deg: math.radians(deg) * R
    T = 0.0065
    ctrl = [
        (d(-48), -0.258, 1), (d(228), -0.258, 1), (d(228), -0.005), (d(180), 0.0), (d(140), 0.025),
        (d(108), 0.075), (d(92), 0.105, 1), (d(70), 0.06), (d(40), 0.022), (d(0), 0.0), (d(-48), -0.004),
    ]
    geos = [surf.wrap(slab(outline(ctrl), t=T, bevel=0.0024, step=0.0045, slot='gold')), _deco(surf, ctrl, T)] + _extras(surf, ctrl, T)
    geos += gem_on(surf, d(98), 0.035, T - 0.0005, r=0.0095, h=0.007)
    ridge = [(d(90), 0.017, 1), (d(115), -0.055), (d(110), -0.16), (d(91), -0.212, 1),
             (d(73), -0.159), (d(69), -0.067)]
    geos.append(surf.wrap(slab(outline(ridge), t=0.012, bevel=0.0045, step=0.004, slot='trim').xform(M((0, 0, T - 0.007)))))
    for side in (-1, 1):
        geos.append(_line(surf, spline([(d(91), -0.202), (d(91 + side * 8), -0.139),
                                        (d(91 + side * 12), -0.064), (d(91), -0.013)], False, 10), T + 0.005, w=0.0018))
    geos.append(_line(surf, spiral(d(104), 0.03, 0.02, 0.004, 1.2, start=-math.pi / 2, sign=-1), T, taper=0.15))
    for y in (-0.222, -0.238):
        geos.append(_line(surf, [(d(-40), y), (d(220), y)], T, w=0.0026, taper=0.05, slot='pale'))
    cop = lathe([(0.0, 0.0), (0.04, 0.0), (0.041, 0.008), (0.034, 0.024), (0.018, 0.036), (0.0, 0.04)], seg=28, slot='trim')
    geos.append(cop.xform(M((0.0, -0.012, -0.048), (-90, 0, 0))))
    geos.append(lathe([(0.0, 0.0), (0.012, 0.0), (0.01, 0.012), (0.0, 0.016)], seg=16, slot='pale').xform(M((0.0, -0.012, -0.088), (-90, 0, 0))))
    return geos


def _finger(base, lengths, r, curl):
    geos = []
    p = np.array(base, float)
    ang = 0.0
    for k, L in enumerate(lengths):
        ang += curl[k]
        dvec = np.array([-math.sin(math.radians(ang)), -math.cos(math.radians(ang)), 0.0])
        q = p + dvec * L
        rr = r * (1 - 0.08 * k)
        geos.append(tube([p, q], [rr * 0.81, rr * 0.73], sides=16, ellip=(1.0, 1.06), up=(1, 0, 0), slot='dark'))
        geos.append(ellipsoid(tuple(p), (rr * 1.05, rr * 1.05, rr * 1.08), seg=18, rings=12, slot='trim'))
        cover = [(0, -L * 0.99, 1), (rr * 0.73, -L * 0.82), (rr * 0.92, -L * 0.36),
                 (rr * 0.60, -L * 0.15), (-rr * 0.60, -L * 0.15), (-rr * 0.92, -L * 0.36), (-rr * 0.73, -L * 0.82)]
        arch = Surface(lambda x, y: np.stack([x, y, rr * (0.66 - 0.40 * (x / rr) ** 2)], axis=1))
        geos.append(arch.wrap(slab(outline(cover), t=rr * 0.52, bevel=rr * 0.22, step=0.0018, slot='gold'))
                    .xform(aim_matrix(p, q, (1, 0, 0))))
        p = q
    geos.append(ellipsoid(tuple(p), (r * 0.79, r * 0.79, r * 0.84), seg=16, rings=10, slot='gold'))
    return geos


def gauntlet():
    """Hand: origin at the wrist, fingers toward -y, back of the hand on +x, thumb toward +z."""
    geos = []
    geos.append(lathe([(0.044, -0.034), (0.048, -0.03), (0.049, -0.004), (0.046, 0.0), (0.04, 0.0), (0.04, -0.034)], seg=32, closed_profile=True, slot='trim'))
    for y in (-0.008, -0.026):
        geos.append(lathe([(0.049, y - 0.003), (0.053, y), (0.049, y + 0.003), (0.047, y)], seg=32, closed_profile=True, slot='pale'))
    R = 0.042
    surf = cylinder(lambda y: interp(y, [-0.11, -0.07, -0.03, 0.0], [0.042, 0.047, 0.046, 0.04]), rz=1.2, R=R, theta0=0.0)
    d = lambda deg: math.radians(deg) * R
    T = 0.006
    ctrl = [(d(28), -0.032, 1), (d(152), -0.032, 1), (d(150), -0.1), (d(120), -0.112), (d(90), -0.108), (d(60), -0.114), (d(30), -0.1)]
    geos += [surf.wrap(slab(outline(ctrl), t=T, bevel=0.0022, step=0.004, slot='gold')), _deco(surf, ctrl, T, inset=0.005)]
    palm = [(d(-65), -0.023), (d(245), -0.023), (d(221), -0.108), (d(172), -0.119),
            (d(89), -0.117), (d(12), -0.112), (d(-50), -0.104)]
    geos.append(surf.wrap(slab(outline(palm), t=0.004, bevel=0.0018, step=0.004, slot='dark').xform(M((0, 0, -0.008)))))
    geos += gem_on(surf, d(90), -0.062, T - 0.0005, r=0.0095, h=0.007)
    geos.append(_line(surf, [(d(90), -0.04), (d(90), -0.1)], T, w=0.003))
    for k, z in enumerate([0.027, 0.009, -0.009, -0.027]):
        L = [0.042, 0.03, 0.024] if k in (1, 2) else [0.036, 0.026, 0.02]
        geos += _finger((0.014, -0.114, z), L, 0.0105 - 0.0008 * abs(k - 1.5), [6, 14, 18])
    thumb = _finger((0.006, 0.0, 0.0), [0.034, 0.028], 0.0115, [0, 18])
    for g in thumb:
        geos.append(g.xform(M((0.004, -0.045, 0.036), (-28, 0, 8))))
    return geos


def thigh():
    """Thigh guard: origin at the hip, knee at y=-0.42; front and outer side covered."""
    R = 0.075
    surf = cylinder(lambda y: interp(y, [-0.43, -0.38, -0.25, -0.1, 0.0, 0.05], [0.06, 0.063, 0.075, 0.086, 0.088, 0.09]), rz=1.0, R=R)
    d = lambda deg: math.radians(deg) * R
    T = 0.0065
    ctrl = [
        (d(-65), -0.05), (d(-30), -0.025), (d(30), 0.0), (d(70), 0.03), (d(92), 0.06, 1), (d(118), 0.0),
        (d(158), -0.07, 1), (d(150), -0.3), (d(110), -0.37), (d(40), -0.375), (d(0), -0.398, 1), (d(-40), -0.375), (d(-65), -0.34, 1),
    ]
    geos = [surf.wrap(slab(outline(ctrl), t=T, bevel=0.0024, step=0.005, slot='gold')), _deco(surf, ctrl, T)] + _extras(surf, ctrl, T, every=0.034)
    oval = spline([(d(0), -0.08), (d(22), -0.15), (d(14), -0.28), (d(0), -0.33), (d(-14), -0.28), (d(-22), -0.15)], True, 10)
    geos.append(_line(surf, oval, T, w=0.003, h=0.0028, closed=True, taper=0))
    geos.append(_line(surf, spiral(d(0), -0.2, 0.024, 0.005, 1.2, start=math.pi / 2, sign=1), T, taper=0.15))
    geos.append(_line(surf, spline([(d(92), 0.03), (d(100), -0.1), (d(95), -0.26)], False, 10), T))
    # knee guard
    knee = lathe([(0.0, 0.0), (0.062, 0.0), (0.064, 0.01), (0.056, 0.03), (0.036, 0.048), (0.0, 0.056)], seg=32, rz=0.85, slot='trim')
    geos.append(knee.xform(M((0.0, -0.432, 0.028), (90, 0, 0))))
    geos += [g.xform(M((0.0, -0.432, 0.075))) for g in gem_on(FLAT, 0, 0, 0.0, r=0.016, h=0.011)]
    flare = [(0.0, 0.0, 1), (0.034, 0.0), (0.03, 0.04), (0.012, 0.08), (0.0, 0.1, 1), (-0.012, 0.08), (-0.03, 0.04), (-0.034, 0.0)]
    bend = Surface(lambda x, y: np.stack([x, y, -0.8 * x * x - 0.4 * y * y], axis=1))
    for g in [bend.wrap(slab(outline(flare), t=0.008, bevel=0.003, step=0.004, slot='pale')),
              bend.wrap(ribbon(np.array([[0.0, 0.01], [0.0, 0.085]]), 0.0026, 0.0024, z0=0.0074, taper=0.3, slot='trim'))]:
        geos.append(g.xform(M((0.0, -0.405, 0.082), (-12, 0, 0))))
    for s in (1, -1):
        pivot = M((0.048 * s, -0.432, 0.013), (0, 0, -90 * s))
        geos.append(lathe([(0, 0), (0.024, 0), (0.026, 0.004), (0.026, 0.011), (0.019, 0.015), (0, 0.015)],
                          seg=32, slot='gold').xform(pivot))
        geos.append(lathe([(0.024, 0.010), (0.024, 0.016), (0.019, 0.018), (0.016, 0.015)],
                          seg=32, closed_profile=True, slot='dark').xform(pivot))
        geos.append(lathe([(0, 0.014), (0.012, 0.014), (0.014, 0.020), (0.01, 0.025), (0, 0.025)],
                          seg=12, slot='trim').xform(pivot))
    return geos


def greave():
    """Greave and boot: origin at the knee, ankle at y=-0.42, sole near y=-0.49, toe toward +z."""
    R = 0.056
    surf = cylinder(lambda y: interp(y, [-0.43, -0.4, -0.3, -0.18, -0.08, 0.0, 0.08], [0.048, 0.049, 0.054, 0.064, 0.064, 0.06, 0.058]), rz=0.96, R=R)
    d = lambda deg: math.radians(deg) * R
    T = 0.0065
    ctrl = [
        (d(0), 0.085, 1), (d(14), 0.04), (d(40), -0.01), (d(80), -0.02), (d(120), -0.04), (d(150), -0.06, 1),
        (d(150), -0.38, 1), (d(90), -0.405), (d(30), -0.41), (d(0), -0.44, 1), (d(-30), -0.41), (d(-90), -0.405),
        (d(-150), -0.38, 1), (d(-150), -0.06, 1), (d(-120), -0.04), (d(-80), -0.02), (d(-40), -0.01), (d(-14), 0.04),
    ]
    geos = [surf.wrap(slab(outline(ctrl), t=T, bevel=0.0024, step=0.005, slot='gold')), _deco(surf, ctrl, T)] + _extras(surf, ctrl, T, every=0.034)
    shin = [(0, 0.060, 1), (0.026, -0.027), (0.039, -0.091), (0.036, -0.20), (0.019, -0.331),
            (0, -0.419, 1), (-0.019, -0.331), (-0.036, -0.20), (-0.039, -0.091), (-0.026, -0.027)]
    def keeled(x, y):
        P = surf.fn(x, y)
        P[:, 2] += bump(x, y, 0, -0.157, 0.038, 0.23, 0.013, 1.1)
        return P
    keel = Surface(keeled)
    geos.append(keel.wrap(slab(outline(shin), t=0.015, bevel=0.004, step=0.004, slot='trim').xform(M((0, 0, -0.005)))))
    geos.append(_deco(keel, shin, 0.010, inset=0.007, w=0.0018, h=0.0019, slot='gold'))
    geos += gem_on(keel, 0, -0.16, 0.0095, r=0.010, h=0.008, rot=45)
    for y0, y1 in ((-0.141, 0.035), (-0.18, -0.392)):
        geos.append(_line(keel, [(0, y0), (0, y1)], 0.010, w=0.0032, h=0.003, taper=0.21, slot='pale'))
    for s in (1, -1):
        geos.append(_line(surf, spiral(d(70 * s), -0.13, 0.026, 0.005, 1.2, start=math.pi / 2, sign=s), T, taper=0.15))
        geos.append(_line(surf, spline([(d(10 * s), 0.05), (d(40 * s), 0.0), (d(70 * s), -0.01)], False, 8), T))
    # ankle wings on the outer side, sweeping back
    for k, (L, ang) in enumerate([(0.13, 20), (0.105, 42), (0.08, 64)]):
        for g in feather(L, 0.05, curl=0.12, slot='trim' if k == 0 else 'pale'):
            g.xform(M(r=(0, 90, 0)))  # face outward (+x)
            g.xform(M(r=(-(58 + k * 12), 0, 0)))  # point backward and up
            geos.append(g.xform(M((0.05, -0.34 + k * 0.018, -0.005))))
    # boot
    geos.append(ellipsoid((0.0, -0.468, 0.048), (0.056, 0.062, 0.128), seg=32, rings=20, top_only=True, slot='gold'))
    foot = [(0.0, -0.06, 1), (0.05, -0.05), (0.058, 0.04), (0.045, 0.13), (0.0, 0.19, 1), (-0.045, 0.13), (-0.058, 0.04), (-0.05, -0.05)]
    sole = FLAT.wrap(slab(outline(foot), t=0.018, bevel=0.005, step=0.006, slot='dark')).xform(M((0.0, -0.468, 0.0), (90, 0, 0)))
    geos.append(sole)
    def instep(x, z):
        height = 0.062 * np.sqrt(np.clip(1 - (x / 0.056) ** 2 - ((z - 0.048) / 0.128) ** 2, 0.008, 1))
        return np.stack([-x, -0.468 + height, z], axis=1)

    instep_surface = Surface(instep)
    # Sliding metal sabaton with overlapping steps and an independent toe cap.
    for i in range(4):
        z = 0.028 + i * 0.024
        w = 0.049 - i * 0.003
        lame = [(-w, z, 1), (0, z - 0.014), (w, z, 1), (w * 0.87, z + 0.021),
                (0, z + 0.031, 1), (-w * 0.87, z + 0.021)]
        loop = outline(lame)
        height = 0.011 - i * 0.0012
        geos.append(instep_surface.wrap(slab(loop, t=height, bevel=0.0028, step=0.0035, slot='gold')))
        geos.append(plate_rim(instep_surface, loop, 0.0055, 0.0014, 0.0015, height - 0.0008))
    cap = [(-0.036, 0.107), (0, 0.121, 1), (0.036, 0.107), (0.027, 0.143),
           (0.014, 0.160), (0, 0.165, 1), (-0.014, 0.160), (-0.027, 0.143)]
    geos.append(instep_surface.wrap(slab(outline(cap), t=0.006, bevel=0.0027, step=0.0034, slot='trim')))
    for g in feather(0.07, 0.04, curl=0.1, slot='trim'):
        geos.append(g.xform(M((0.0, -0.44, -0.075), (-60, 0, 0))))
    return geos
