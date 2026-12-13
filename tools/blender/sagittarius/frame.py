"""Estrutura de objeto: the frame that gives the centaur its horse body in the object form
(like the "object frame" of the collectible figure), dressed in gold barding as in the anime's
totem: flank plates, a domed rump disc, leg plates with claw spurs and feathered hooves.
Built directly in the object pose's world coordinates (facing +x, ground at y=0). Leg joints
match the poses in src/app/cloths/sagittarius/model/sagittarius.model.ts."""
import math

import numpy as np

from armorkit.kit import (
    M, Surface, aim_matrix, ellipse, ellipsoid, gem_on, lathe, offset, orient, resample, ribbon, slab, spiral,
    spline, studs, tube,
)
from .common import cylinder, interp, outline
from .wings import feather

BODY_Y = 1.03
FRONT_KNEE_L = (0.55, 0.72, -0.13)
FRONT_HOOF_L = (0.63, 0.44, -0.13)
FRONT_KNEE_R = (0.27, 0.56, 0.13)
FRONT_HOOF_R = (0.29, 0.03, 0.13)
HIND_HIP_L = (-0.64, 1.0, -0.13)
HIND_HOCK_L = (-0.72, 0.5, -0.13)
HIND_HIP_R = (-0.58, 1.0, 0.13)
HIND_HOCK_R = (-0.62, 0.5, 0.13)

BARREL_X = [-0.88, -0.86, -0.8, -0.68, -0.5, -0.28, -0.08, 0.1, 0.22, 0.32, 0.37, 0.39]
BARREL_R = [0.0, 0.09, 0.16, 0.2, 0.215, 0.21, 0.2, 0.205, 0.2, 0.16, 0.09, 0.0]


def barrel_r(x):
    return interp(x, BARREL_X, BARREL_R)


def _barrel():
    prof = [(r, x) for x, r in zip(BARREL_X, BARREL_R)]
    g = lathe(prof, seg=48, rz=0.86, slot='dark')
    return g.xform(M((0.0, BODY_Y, 0.0), (0, 0, -90)))


def flank_surface(lift=0.012):
    """Right flank (+z), seen from +z: sheet x runs toward the head, y upward."""
    def fn(u, v):
        r = barrel_r(u) + lift
        phi = v / 0.2
        return np.stack([u, BODY_Y + r * np.sin(phi), r * 0.86 * np.cos(phi)], axis=1)
    return Surface(fn)


def rump_surface(cx=-0.74, R=0.42, bulge=0.06):
    """Dome over the rump, seen from behind (-x): sheet x runs toward +z, y upward."""
    def fn(x, y):
        d = np.sqrt(np.maximum(R * R - x * x - y * y, 1e-6))
        return np.stack([cx - (d - (R - bulge)), BODY_Y + y, x], axis=1)
    return Surface(fn)


def _flank():
    surf = flank_surface()
    T = 0.007
    ctrl = [(-0.6, -0.02, 1), (-0.5, -0.09), (-0.3, -0.11), (-0.1, -0.105), (0.1, -0.11), (0.21, -0.07), (0.25, 0.02, 1),
            (0.2, 0.12), (0.05, 0.15), (-0.2, 0.155), (-0.45, 0.14), (-0.58, 0.08)]
    geos = [surf.wrap(slab(outline(ctrl), t=T, bevel=0.0026, step=0.007, slot='gold'))]
    loop = orient(resample(outline(ctrl), 0.004), True)
    for inset, w, slot in ((0.01, 0.0032, 'trim'), (0.018, 0.0018, 'pale')):
        geos.append(surf.wrap(ribbon(offset(loop, inset), w, w * 0.9, z0=T - 0.0006, closed=True, slot=slot)))
    geos.append(studs(surf, offset(loop, 0.03), every=0.045, z=T - 0.0005, r=0.0045, h=0.0036))
    geos.append(surf.wrap(ribbon(spiral(0.09, 0.02, 0.07, 0.01, 1.6, start=math.pi, sign=1, n=100), 0.0042, 0.004, z0=T - 0.0006, taper=0.1, slot='trim')))
    geos.append(surf.wrap(ribbon(spiral(-0.42, 0.03, 0.06, 0.01, 1.5, start=0, sign=-1, n=90), 0.0042, 0.004, z0=T - 0.0006, taper=0.1, slot='trim')))
    geos.append(surf.wrap(ribbon(spline([(-0.35, 0.03), (-0.2, 0.07), (-0.05, 0.05), (0.02, 0.03)], False, 10), 0.0036, 0.0034, z0=T - 0.0006, slot='trim')))
    geos.append(surf.wrap(ribbon(spline([(-0.5, -0.06), (-0.2, -0.075), (0.15, -0.075)], False, 10), 0.0028, 0.0026, z0=T - 0.0006, slot='pale')))
    geos += gem_on(surf, -0.16, 0.04, T - 0.0005, r=0.018, h=0.012)
    return geos


def _rump():
    surf = rump_surface()
    T = 0.008
    disc = ellipse(0.0, 0.0, 0.17, 0.165, n=72)
    geos = [surf.wrap(slab(disc, t=T, bevel=0.003, step=0.007, slot='gold'))]
    loop = orient(resample(disc, 0.004), True)
    for inset, w, slot in ((0.01, 0.0036, 'trim'), (0.02, 0.002, 'pale'), (0.11, 0.0034, 'trim')):
        geos.append(surf.wrap(ribbon(offset(loop, inset), w, w * 0.9, z0=T - 0.0006, closed=True, slot=slot)))
    geos.append(studs(surf, offset(loop, 0.034), every=0.04, z=T - 0.0005, r=0.0048, h=0.0038))
    for k in range(4):
        a = math.pi / 2 * k + math.pi / 4
        geos.append(surf.wrap(ribbon(spiral(0.085 * math.cos(a), 0.085 * math.sin(a), 0.032, 0.006, 1.3, start=a + math.pi, sign=1), 0.0032, 0.003, z0=T - 0.0006, taper=0.12, slot='trim')))
    geos += gem_on(surf, 0.0, 0.0, T - 0.0005, r=0.026, h=0.016, seg=8)
    return geos


def _spur(at, back=1.0, up=1.0, size=1.0, slot='trim'):
    """Curved claw blade in the horse's sagittal plane, pointing back and up from a joint."""
    claw = [(0.0, 0.0, 1), (0.03, -0.006), (0.07, 0.012), (0.1, 0.05), (0.12, 0.11, 1), (0.085, 0.07), (0.05, 0.04), (0.02, 0.026), (0.0, 0.02)]
    g = slab(outline(claw, 8), t=0.012, bevel=0.004, step=0.004, slot=slot).xform(M((0, 0, -0.006)))
    r = ribbon(spline([(0.012, 0.012), (0.05, 0.022), (0.085, 0.05), (0.108, 0.095)], False, 8), 0.0022, 0.002, z0=0.0055, taper=0.3, slot='pale')
    out = []
    for x in (g, r):
        x.xform(M(s=(size * back * -1, size * up, 1)))  # sheet x -> world -x (backward)
        out.append(x.xform(M(tuple(at))))
    return out


def _leg_plate(a, b, r0, r1, cover=200, slot='gold', top_pad=0.02, bottom_pad=0.02):
    """Shell around a leg segment (local -y from a to b), centred on the front (+x)."""
    L = float(np.linalg.norm(np.asarray(b, float) - np.asarray(a, float)))
    R = (r0 + r1) / 2 + 0.01
    surf = cylinder(lambda y: interp(y, [-L, 0.0], [r1 + 0.011, r0 + 0.011]), rz=1.0, R=R)
    d = lambda deg: math.radians(deg) * R
    T = 0.0065
    half = cover / 2
    ctrl = [(d(-half), -top_pad - 0.02), (d(0), -top_pad + 0.012, 1), (d(half), -top_pad - 0.02),
            (d(half), -L + bottom_pad + 0.02), (d(0), -L + bottom_pad - 0.014, 1), (d(-half), -L + bottom_pad + 0.02)]
    geos = [surf.wrap(slab(outline(ctrl, 8), t=T, bevel=0.0024, step=0.006, slot=slot))]
    loop = orient(resample(outline(ctrl, 8), 0.004), True)
    geos.append(surf.wrap(ribbon(offset(loop, 0.008), 0.0028, 0.0026, z0=T - 0.0006, closed=True, slot='trim')))
    geos.append(studs(surf, offset(loop, 0.018), every=0.035, z=T - 0.0005, r=0.0034, h=0.0027))
    geos.append(surf.wrap(ribbon(spline([(d(0), -top_pad - 0.03), (d(10), -L * 0.5), (d(0), -L + bottom_pad + 0.03)], False, 10), 0.0034, 0.003, z0=T - 0.0006, taper=0.2, slot='pale')))
    F = aim_matrix(a, b, front=(1, 0, 0))
    return [g.xform(F) for g in geos]


def _leg(a, b, ra, rb, slot='dark'):
    a, b = np.array(a, float), np.array(b, float)
    pts = [a + (b - a) * t for t in np.linspace(0, 1, 12)]
    radii = np.interp(np.linspace(0, 1, 12), [0, 0.3, 1], [ra, ra * 1.08, rb])
    return [tube(pts, radii, sides=20, slot=slot), ellipsoid(tuple(b), (rb * 1.25,) * 3, seg=18, rings=12, slot='trim')]


def _hoof(p, feathered=True):
    g = lathe([(0.0, 0.0), (0.05, 0.0), (0.052, 0.012), (0.046, 0.05), (0.036, 0.075), (0.0, 0.08)], seg=28, slot='gold')
    out = [g.xform(M(p))]
    for (y, r) in ((0.006, 0.056), (0.05, 0.05)):
        out.append(lathe([(r - 0.006, -0.004), (r, 0.0), (r - 0.006, 0.004), (r - 0.01, 0.0)], seg=32, closed_profile=True, slot='trim').xform(M((p[0], p[1] + y, p[2]))))
    if feathered:
        for k, ang in enumerate((-150, -125)):
            for fg in feather(0.09 - 0.015 * k, 0.04, curl=0.15, slot='pale', barbs=False):
                out.append(fg.xform(M((p[0] - 0.03, p[1] + 0.08, p[2] + (k - 0.5) * 0.02), (0, 0, ang - 90))))
    return out


def parts():
    body = [_barrel()]
    for x in (-0.66, 0.16):
        r = float(barrel_r(x))
        ring = lathe([(r + 0.012, -0.012), (r + 0.024, 0.0), (r + 0.012, 0.012), (r + 0.002, 0.0)], seg=56, closed_profile=True, rz=0.86, slot='trim')
        body.append(ring.xform(M((x, BODY_Y, 0.0), (0, 0, -90))))
    body.append(tube([(0.2, 1.12, 0), (0.25, 1.22, 0), (0.29, 1.32, 0), (0.3, 1.4, 0)], [0.15, 0.135, 0.12, 0.11], sides=32, slot='dark'))
    body.append(lathe([(0.122, -0.01), (0.13, 0.0), (0.122, 0.01), (0.114, 0.0)], seg=40, closed_profile=True, slot='trim').xform(M((0.29, 1.32, 0))))
    # gold barding: flank plates on both sides and the domed rump disc
    flank = _flank()
    body += flank
    body += [g.copy().xform(np.diag([1.0, 1.0, -1.0, 1.0])) for g in flank]
    body += _rump()
    # belly lames
    for k, x in enumerate((-0.45, -0.25, -0.05)):
        r = float(barrel_r(x)) + 0.008
        band = lathe([(r, -0.03), (r + 0.006, -0.026), (r + 0.006, 0.026), (r, 0.03)], seg=40, a0=math.radians(35), a1=math.radians(145), rz=0.86, slot='gold' if k % 2 else 'trim')
        body.append(band.xform(M((x, BODY_Y, 0.0), (0, 0, -90))))

    legs = []
    legs += _leg((0.26, 1.0, -0.13), FRONT_KNEE_L, 0.06, 0.045)
    legs += _leg(FRONT_KNEE_L, FRONT_HOOF_L, 0.042, 0.034)
    legs += _leg_plate(FRONT_KNEE_L, FRONT_HOOF_L, 0.042, 0.034, top_pad=0.03, bottom_pad=0.03)
    legs += _hoof(FRONT_HOOF_L)
    legs += _spur(FRONT_KNEE_L, size=0.85)
    legs += _leg((0.24, 1.0, 0.13), FRONT_KNEE_R, 0.06, 0.045)
    legs += _leg(FRONT_KNEE_R, FRONT_HOOF_R, 0.042, 0.034)
    legs += _leg_plate(FRONT_KNEE_R, FRONT_HOOF_R, 0.042, 0.034, top_pad=0.03, bottom_pad=0.09)
    legs += _hoof((FRONT_HOOF_R[0], 0.0, FRONT_HOOF_R[2]))
    legs += _spur(FRONT_KNEE_R, size=0.85)
    for hip, hock in ((HIND_HIP_L, HIND_HOCK_L), (HIND_HIP_R, HIND_HOCK_R)):
        legs += _leg(hip, hock, 0.1, 0.05)
        legs += _leg_plate(hip, hock, 0.1, 0.05, cover=230, top_pad=0.07, bottom_pad=0.04)
        legs += _spur(hock, size=1.15)
        legs.append(ellipsoid(hip, (0.1, 0.11, 0.07), seg=24, rings=14, slot='dark'))

    tail = []
    for k, (L, ang) in enumerate([(0.55, -150), (0.46, -135), (0.38, -165), (0.3, -122)]):
        for g in feather(L, 0.07, curl=0.2, slot='pale' if k % 2 == 0 else 'gold'):
            tail.append(g.xform(M((-0.86, 1.1 - k * 0.02, (k - 1.5) * 0.018), (0, 0, ang - 90))))
    tail.append(lathe([(0.0, -0.03), (0.04, -0.025), (0.045, 0.0), (0.035, 0.025), (0.0, 0.03)], seg=24, slot='trim').xform(M((-0.86, 1.1, 0.0), (0, 0, 90))))
    return {'corpo': body, 'pernas': legs, 'cauda': tail}
