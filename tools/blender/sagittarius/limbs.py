"""Bracelete, Manopla, Coxal (with knee guard) and Perneira (greave, ankle wings and boot).
All built for the left side; the viewer mirrors them for the right."""
import math

import numpy as np

from armorkit.kit import FLAT, M, Surface, ellipsoid, gem_on, lathe, offset, orient, resample, ribbon, slab, spiral, spline, studs, tube
from .common import cylinder, interp, outline
from .wings import feather


def _deco(surf, ctrl, T, inset=0.0055, w=0.0024, h=0.0022, slot='trim'):
    loop = orient(resample(outline(ctrl), 0.003), True)
    return surf.wrap(ribbon(offset(loop, inset), w, h, z0=T - 0.0006, closed=True, slot=slot))


def _extras(surf, ctrl, T, inset=0.019, every=0.03):
    loop = orient(resample(outline(ctrl), 0.003), True)
    return [surf.wrap(ribbon(offset(loop, 0.011), 0.0016, 0.0015, z0=T - 0.0006, closed=True, slot='pale')),
            studs(surf, offset(loop, inset), every=every, z=T - 0.0005, r=0.0034, h=0.0027)]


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
    geos.append(_line(surf, spline([(d(92), -0.04), (d(104), -0.12), (d(92), -0.2), (d(80), -0.12)], True, 10), T, closed=True, taper=0))
    geos.append(_line(surf, spiral(d(92), -0.12, 0.022, 0.005, 1.1, start=math.pi / 2, sign=1), T, taper=0.15))
    geos.append(_line(surf, spiral(d(104), 0.03, 0.02, 0.004, 1.2, start=-math.pi / 2, sign=-1), T, taper=0.15))
    for y in (-0.222, -0.238):
        geos.append(_line(surf, [(d(-40), y), (d(220), y)], T, w=0.0026, taper=0.05, slot='pale'))
    cop = lathe([(0.0, 0.0), (0.04, 0.0), (0.041, 0.008), (0.034, 0.024), (0.018, 0.036), (0.0, 0.04)], seg=28, slot='trim')
    geos.append(cop.xform(M((0.0, -0.012, -0.048), (-90, 0, 0))))
    geos.append(lathe([(0.0, 0.0), (0.012, 0.0), (0.01, 0.012), (0.0, 0.016)], seg=16, slot='pale').xform(M((0.0, -0.012, -0.088), (-90, 0, 0))))
    return geos


def _finger(base, lengths, r, curl, side_z, slot='gold'):
    geos = []
    p = np.array(base, float)
    ang = 0.0
    for k, L in enumerate(lengths):
        ang += curl[k]
        dvec = np.array([-math.sin(math.radians(ang)), -math.cos(math.radians(ang)), 0.0])
        q = p + dvec * L
        rr = r * (1 - 0.08 * k)
        geos.append(tube([p + dvec * rr * 0.3, q], [rr, rr * 0.92], sides=10, ellip=(1.0, 1.15), up=(1, 0, 0), slot=slot))
        geos.append(ellipsoid(tuple(p), (rr * 1.05, rr * 1.05, rr * 1.15), seg=12, rings=8, slot='trim'))
        p = q
    geos.append(ellipsoid(tuple(p), (r * 0.85, r * 0.85, r * 0.95), seg=10, rings=6, slot=slot))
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
    geos += gem_on(surf, d(90), -0.062, T - 0.0005, r=0.0095, h=0.007)
    geos.append(_line(surf, [(d(90), -0.04), (d(90), -0.1)], T, w=0.003))
    for k, z in enumerate([0.027, 0.009, -0.009, -0.027]):
        L = [0.042, 0.03, 0.024] if k in (1, 2) else [0.036, 0.026, 0.02]
        geos += _finger((0.014, -0.114, z), L, 0.0105 - 0.0008 * abs(k - 1.5), [6, 14, 18], z)
    thumb = _finger((0.006, 0.0, 0.0), [0.034, 0.028], 0.0115, [0, 18], 0)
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
        geos.append(lathe([(0.0, 0.0), (0.016, 0.0), (0.017, 0.006), (0.01, 0.012), (0.0, 0.013)], seg=20, slot='pale').xform(M((0.056 * s, -0.432, 0.0), (0, 0, -90 * s))))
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
    geos += gem_on(surf, d(0), -0.2, T + 0.0015, r=0.011, h=0.008, rot=45)
    geos.append(_line(surf, [(d(0), 0.07), (d(0), -0.4)], T, w=0.0032, h=0.003, taper=0.15, slot='pale'))
    diamond = [(d(0), -0.1), (d(18), -0.2), (d(0), -0.3), (d(-18), -0.2)]
    geos.append(_line(surf, np.array(diamond), T, w=0.0026, closed=True, taper=0))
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
    toe = [(0.0, 0.0, 1), (0.04, 0.02), (0.044, 0.07), (0.0, 0.12, 1), (-0.044, 0.07), (-0.04, 0.02)]
    tsurf = Surface(lambda x, y: np.stack([-x, 0.0 * y + 0.052 * np.sqrt(np.clip(1 - (x / 0.058) ** 2 - ((y - 0.02) / 0.15) ** 2, 0.02, 1)), y], axis=1))
    geos.append(tsurf.wrap(slab(outline(toe), t=0.007, bevel=0.0026, step=0.004, slot='trim')).xform(M((0.0, -0.468, 0.04))))
    geos.append(tube([(0.0, -0.416, 0.035), (0.0, -0.418, 0.09), (0.0, -0.432, 0.14), (0.0, -0.45, 0.17)], 0.004, sides=8, slot='pale'))
    for g in feather(0.07, 0.04, curl=0.1, slot='trim'):
        geos.append(g.xform(M((0.0, -0.44, -0.075), (-60, 0, 0))))
    return geos
