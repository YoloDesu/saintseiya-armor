"""Arco de Ouro and Flecha de Ouro.
Bow: origin at the grip, limbs along ±y, back of the bow toward +z, string side toward -z.
The string ends must stay at (0, ±0.62, -0.16) to match the web viewer's string.
Arrow: origin at the nock, shaft along +z."""
import math

import numpy as np

from armorkit.kit import FLAT, M, Surface, gem_geo, lathe, offset, orient, resample, ribbon, slab, spiral, spline, tube
from .common import outline
from .wings import feather

TIP = (0.62, -0.16)


def _limb_path(sy):
    ctrl = [(0.06, 0.014), (0.16, 0.042), (0.28, 0.052), (0.4, 0.036), (0.5, -0.004), (0.57, -0.07), (0.605, -0.125), (TIP[0], TIP[1])]
    P = spline([(y, z) for y, z in ctrl], False, 10)
    return np.stack([np.zeros(len(P)), P[:, 0] * sy, P[:, 1]], axis=1)


def bow():
    geos = []
    for sy in (1, -1):
        P = _limb_path(sy)
        n = len(P)
        r = np.linspace(0.0155, 0.0085, n)
        geos.append(tube(P, r, sides=14, ellip=(1.45, 1.0), up=(1, 0, 0), slot='pale'))
        # flame curl beyond the string nock
        curl = spline([(TIP[0] - 0.01, TIP[1] + 0.005), (TIP[0] + 0.03, TIP[1] - 0.012), (TIP[0] + 0.065, TIP[1] + 0.01), (TIP[0] + 0.08, TIP[1] + 0.055), (TIP[0] + 0.07, TIP[1] + 0.09)], False, 10)
        C = np.stack([np.zeros(len(curl)), curl[:, 0] * sy, curl[:, 1]], axis=1)
        geos.append(tube(C, np.linspace(0.0075, 0.0018, len(C)), sides=10, ellip=(1.4, 1.0), up=(1, 0, 0), slot='trim'))
        geos.append(lathe([(0.0, -0.012), (0.011, -0.008), (0.012, 0.0), (0.011, 0.008), (0.0, 0.012)], seg=16, slot='trim').xform(M((0.0, TIP[0] * sy, TIP[1]))))
        # ornament fins on the belly of each limb (in the bow's plane)
        for k, (yy, L, ang) in enumerate([(0.12, 0.17, 40), (0.26, 0.135, 30), (0.4, 0.1, 18)]):
            for g in feather(L, 0.062, curl=0.14, slot='gold' if k else 'trim', rib=True):
                g.xform(M(r=(0, 90, 0)))  # plane of the bow (yz), faces +x
                g.xform(M(r=((ang if sy > 0 else 180 - ang), 0, 0)))
                geos.append(g.xform(M((0.0, yy * sy, 0.03 + 0.01 * (1 - k * 0.4)))))
        # swirl reliefs on both faces of the limb
        for sx in (1, -1):
            for (cy, cz, rr) in [(0.2, 0.046, 0.026), (0.45, 0.02, 0.018)]:
                sp = spiral(cy, cz, rr, 0.005, 1.3, start=0, sign=1, n=70)
                S = np.stack([np.full(len(sp), 0.023 * sx), sp[:, 0] * sy, sp[:, 1]], axis=1)
                geos.append(tube(S, np.linspace(0.0034, 0.002, len(S)), sides=8, slot='trim'))
    # grip
    geos.append(tube([(0.0, -0.075, 0.0), (0.0, 0.075, 0.0)], 0.0185, sides=20, slot='trim'))
    for y in (-0.072, -0.04, 0.04, 0.072):
        geos.append(lathe([(0.019, -0.005), (0.024, 0.0), (0.019, 0.005), (0.017, 0.0)], seg=24, closed_profile=True, slot='pale').xform(M((0.0, y, 0.0))))
    for sx in (1, -1):
        disc = slab(outline([(0.0, -0.045, 1), (0.03, 0.0), (0.0, 0.045, 1), (-0.03, 0.0)], 6), t=0.008, bevel=0.003, step=0.004, slot='pale')
        disc = disc.xform(M((0.0, 0.0, 0.0), (0, 90 * sx, 0))).xform(M((0.019 * sx, 0.0, 0.004)))
        geos.append(disc)
        for g in gem_geo(0.011, 0.008, seg=8):
            geos.append(g.xform(M((0.027 * sx, 0.0, 0.004), (0, 90 * sx, 0))))
    return geos


def arrow():
    geos = [tube([(0, 0, 0.018), (0, 0, 0.83)], 0.0066, sides=12, slot='trim')]
    head = [(0.0, 0.0, 1), (0.016, 0.018), (0.034, 0.03), (0.05, 0.026, 1), (0.03, 0.06), (0.012, 0.12), (0.0, 0.17, 1),
            (-0.012, 0.12), (-0.03, 0.06), (-0.05, 0.026, 1), (-0.034, 0.03), (-0.016, 0.018)]
    for rz in (0, 90):
        g = slab(outline(head, 8), t=0.007, bevel=0.0028, step=0.004, slot='pale')
        loop = orient(resample(outline(head, 8), 0.003), True)
        r = ribbon(np.array([[0.0, 0.01], [0.0, 0.15]]), 0.0024, 0.002, z0=0.0065, taper=0.3, slot='trim')
        for x in (g, r):
            x.xform(M((0, 0, -0.0035))).xform(M(r=(90, 0, 0))).xform(M((0, 0, 0.82), (0, 0, rz)))
            geos.append(x)
    geos.append(lathe([(0.0, -0.02), (0.012, -0.016), (0.014, -0.004), (0.011, 0.006), (0.008, 0.012), (0.0, 0.014)], seg=20, slot='gold').xform(M((0, 0, 0.81), (90, 0, 0))))
    for z in (0.74, 0.77):
        geos.append(lathe([(0.0075, -0.003), (0.011, 0.0), (0.0075, 0.003), (0.006, 0.0)], seg=18, closed_profile=True, slot='pale').xform(M((0, 0, z), (90, 0, 0))))
    for k in range(3):
        for g in feather(0.13, 0.042, curl=0.05, slot='gold', rib=True):
            g.xform(M((0.004, 0, 0), (0, 90, 0))).xform(M(r=(90, 0, 0))).xform(M((0, 0, 0.03), (0, 0, k * 120)))
            geos.append(g)
    geos.append(lathe([(0.0, -0.012), (0.009, -0.01), (0.01, 0.006), (0.006, 0.014), (0.0, 0.016)], seg=16, slot='trim').xform(M((0, 0, 0.004), (90, 0, 0))))
    return geos
