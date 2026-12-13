"""Estrutura de objeto: the internal frame that holds the centaur together in the object form
(like the "object frame" parts of the collectible figure). Built directly in the object pose's
world coordinates (facing +x, ground at y=0). Leg joints match the poses in
src/app/cloths/sagittarius/model/sagittarius.model.ts."""
import math

import numpy as np

from armorkit.kit import M, ellipsoid, lathe, ribbon, spline, tube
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


def _barrel():
    prof = [(0.0, -0.88), (0.09, -0.86), (0.16, -0.8), (0.2, -0.68), (0.215, -0.5), (0.21, -0.28), (0.2, -0.08),
            (0.205, 0.1), (0.2, 0.22), (0.16, 0.32), (0.09, 0.37), (0.0, 0.39)]
    g = lathe(prof, seg=40, rz=0.86, slot='dark')
    return g.xform(M((0.0, BODY_Y, 0.0), (0, 0, -90)))


def _hoof(p, d=(0, -1, 0)):
    g = lathe([(0.0, 0.0), (0.048, 0.0), (0.05, 0.012), (0.044, 0.05), (0.034, 0.075), (0.0, 0.08)], seg=24, slot='trim')
    rim = lathe([(0.05, 0.004), (0.056, 0.012), (0.05, 0.02), (0.046, 0.012)], seg=28, closed_profile=True, slot='pale')
    out = []
    for x in (g, rim):
        x.xform(M((0, 0, 0)))
        out.append(x.xform(M(p)))
    return out


def _leg(a, b, ra, rb, slot='dark'):
    a, b = np.array(a, float), np.array(b, float)
    mid = (a + b) / 2 + np.array([0.012, 0, 0])
    P = spline([(0, 0), (0.5, 0.012), (1, 0)], False, 8)
    pts = [a + (b - a) * t for t in np.linspace(0, 1, 12)]
    radii = np.interp(np.linspace(0, 1, 12), [0, 0.3, 1], [ra, ra * 1.08, rb])
    return [tube(pts, radii, sides=18, slot=slot), ellipsoid(tuple(b), (rb * 1.25,) * 3, seg=18, rings=12, slot='trim')]


def parts():
    body = [_barrel()]
    for x in (-0.62, -0.32, 0.12):
        r = 0.2 if x > -0.5 else 0.19
        ring = lathe([(r + 0.004, -0.008), (r + 0.012, 0.0), (r + 0.004, 0.008), (r - 0.004, 0.0)], seg=48, closed_profile=True, rz=0.86, slot='trim')
        body.append(ring.xform(M((x, BODY_Y, 0.0), (0, 0, -90))))
    # withers rising to the human waist
    body.append(tube([(0.2, 1.12, 0), (0.25, 1.22, 0), (0.29, 1.32, 0), (0.3, 1.4, 0)], [0.15, 0.135, 0.12, 0.11], sides=28, slot='dark'))
    body.append(lathe([(0.122, -0.01), (0.13, 0.0), (0.122, 0.01), (0.114, 0.0)], seg=40, closed_profile=True, slot='trim').xform(M((0.29, 1.32, 0))))

    legs = []
    legs += _leg((0.26, 1.0, -0.13), FRONT_KNEE_L, 0.06, 0.045)
    legs += _leg(FRONT_KNEE_L, FRONT_HOOF_L, 0.042, 0.034)
    legs += _hoof(FRONT_HOOF_L)
    legs += _leg((0.24, 1.0, 0.13), FRONT_KNEE_R, 0.06, 0.045)
    legs += _leg(FRONT_KNEE_R, FRONT_HOOF_R, 0.042, 0.034)
    legs += _hoof((FRONT_HOOF_R[0], 0.0, FRONT_HOOF_R[2]))
    legs += _leg(HIND_HIP_L, HIND_HOCK_L, 0.1, 0.05)
    legs += _leg(HIND_HIP_R, HIND_HOCK_R, 0.1, 0.05)
    for hip in (HIND_HIP_L, HIND_HIP_R):
        legs.append(ellipsoid(hip, (0.1, 0.11, 0.07), seg=24, rings=14, slot='dark'))

    tail = []
    for k, (L, ang) in enumerate([(0.5, -150), (0.42, -135), (0.34, -165)]):
        for g in feather(L, 0.07, curl=0.2, slot='pale' if k == 0 else 'gold'):
            tail.append(g.xform(M((-0.84, 1.1 - k * 0.02, (k - 1) * 0.02), (0, 0, ang - 90))))
    return {'corpo': body, 'pernas': legs, 'cauda': tail}
