"""Elmo: an open-top tiara (as on the Sagittarius cloth) with a tall central crest, winged horns,
cheek guards and ear bosses. Origin at the head centre, face toward +z."""
import math

import numpy as np

from armorkit.kit import M, Surface, gem_on, lathe, offset, orient, resample, ribbon, slab, spiral, spline, studs
from .common import outline, sym
from .wings import feather

RX, RY, RZ = 0.098, 0.124, 0.112  # helmet surface (head plus padding)


def head_surface(grow=0.0):
    def fn(x, y):
        th = x / 0.1
        yy = np.clip(y / (RY + grow), -0.98, 0.98)
        r = np.sqrt(1 - yy * yy)
        return np.stack([(RX + grow) * r * np.sin(th), y, (RZ + grow) * r * np.cos(th)], axis=1)
    return Surface(fn)


def helmet():
    surf = head_surface()
    T = 0.0075
    half = [
        (0.0, -0.026, 1), (0.018, -0.006), (0.05, 0.004), (0.095, 0.012), (0.14, 0.014),
        (0.19, 0.0), (0.215, 0.012, 1), (0.21, 0.048), (0.17, 0.058), (0.11, 0.06), (0.06, 0.07), (0.02, 0.09), (0.0, 0.098, 1),
    ]
    ctrl = sym(half)
    geos = [surf.wrap(slab(outline(ctrl), t=T, bevel=0.0026, step=0.004, slot='gold'))]
    loop = orient(resample(outline(ctrl), 0.003), True)
    geos.append(surf.wrap(ribbon(offset(loop, 0.0065), 0.0026, 0.0024, z0=T - 0.0006, closed=True, slot='trim')))
    for s in (1, -1):
        geos.append(surf.wrap(ribbon(spiral(0.1 * s, 0.034, 0.02, 0.005, 1.25, start=math.pi, sign=-s), 0.0026, 0.0026, z0=T - 0.0006, taper=0.12, slot='trim')))
        geos.append(surf.wrap(ribbon(spline([(0.012 * s, 0.0), (0.035 * s, 0.03), (0.04 * s, 0.062)], False, 8), 0.0026, 0.0026, z0=T - 0.0006, slot='trim')))
    # forehead jewel
    gem = [(0.0, 0.012, 1), (0.02, 0.036), (0.0, 0.064, 1), (-0.02, 0.036)]
    geos.append(surf.wrap(slab(outline(gem, 4), t=T + 0.004, bevel=0.0025, step=0.003, slot='trim')))
    geos += gem_on(surf, 0.0, 0.037, T + 0.0035, r=0.0115, h=0.008, rot=45)
    geos.append(studs(surf, offset(loop, 0.016), every=0.028, z=T - 0.0005, r=0.0032, h=0.0026))
    # back band closing the tiara behind the head
    band = [(0.19, 0.012, 1), (0.437, 0.012, 1), (0.437, 0.046, 1), (0.19, 0.046, 1)]
    geos.append(surf.wrap(slab(outline(band, 2), t=0.006, bevel=0.0022, step=0.005, slot='gold')))
    geos.append(surf.wrap(ribbon(np.array([(0.2, 0.029), (0.427, 0.029)]), 0.0026, 0.0024, z0=0.0055, taper=0.05, slot='trim')))
    geos.append(studs(surf, np.array([(0.24, 0.029), (0.39, 0.029)]), every=0.05, z=0.0055, closed=False, r=0.0034, h=0.0028))

    # central crest: tall flame-shaped blade rising from the brow, curving backwards
    crest = [
        (0.0, 0.0, 1), (0.04, 0.0), (0.05, 0.04), (0.034, 0.1), (0.022, 0.16), (0.012, 0.21), (0.0, 0.25, 1),
        (-0.012, 0.21), (-0.022, 0.16), (-0.034, 0.1), (-0.05, 0.04), (-0.04, 0.0),
    ]
    bend = Surface(lambda x, y: np.stack([x, y, -0.9 * y * y - 0.8 * x * x], axis=1))
    CT = 0.014
    cg = [bend.wrap(slab(outline(crest), t=CT, bevel=0.005, step=0.004, slot='trim'))]
    cl = orient(resample(outline(crest), 0.003), True)
    cg.append(bend.wrap(ribbon(offset(cl, 0.007), 0.0026, 0.0024, z0=CT - 0.0006, closed=True, slot='pale')))
    cg.append(bend.wrap(ribbon(np.array([[0.0, 0.03], [0.0, 0.2]]), 0.0034, 0.003, z0=CT - 0.0006, taper=0.3, slot='pale')))
    for s in (1, -1):
        cg.append(bend.wrap(ribbon(spiral(0.016 * s, 0.05, 0.016, 0.004, 1.1, start=0, sign=s), 0.0024, 0.0024, z0=CT - 0.0006, taper=0.15, slot='pale')))
    for g in cg:
        geos.append(g.xform(M((0.0, 0.07, 0.098), (-14, 0, 0))))

    # winged horns at the temples: three feathers fanning up and out, plus a base plate
    for s in (1, -1):
        base = (0.083 * s, 0.05, 0.055)
        for k, (L, ang, tilt) in enumerate([(0.2, 26, -28), (0.16, 46, -40), (0.12, 66, -52)]):
            for g in feather(L, 0.06, curl=0.18, slot='trim' if k == 0 else ('pale' if k == 1 else 'gold'), rib=True):
                g.xform(M(r=(0, 0, -ang)))  # lean outward (toward +x)
                g.xform(M(r=(tilt, 0, 0)))  # sweep back
                g.xform(M(r=(0, 25, 0)))  # turn the face slightly outward
                if s < 0:
                    g.mirror_x()
                geos.append(g.xform(M(base)))
        boss = lathe([(0.0, 0.0), (0.028, 0.0), (0.032, 0.006), (0.026, 0.014), (0.012, 0.02), (0.0, 0.021)], seg=28, slot='trim')
        geos.append(boss.xform(M((0.09 * s, 0.0, -0.005), (0, 0, -90 * s))))
        ring = lathe([(0.032, -0.003), (0.04, 0.0), (0.032, 0.004), (0.028, 0.0)], seg=32, closed_profile=True, slot='pale')
        geos.append(ring.xform(M((0.088 * s, 0.0, -0.005), (0, 0, -90 * s))))
        # cheek guard
        cheek = [(0.0, 0.0, 1), (0.034, 0.0), (0.04, -0.04), (0.03, -0.08), (0.012, -0.11, 1), (-0.006, -0.07), (-0.008, -0.03)]
        cs = head_surface(0.004)
        pts = cheek if s > 0 else [(-p[0], p[1]) + tuple(p[2:]) for p in cheek]
        g = slab(outline(pts), t=0.006, bevel=0.002, step=0.004, slot='gold').xform(M((0.115 * s, 0.006, 0)))
        geos.append(cs.wrap(g))
    return geos
