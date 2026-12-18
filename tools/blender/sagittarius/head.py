"""Head helpers shared by the classic helmet (classic.py): the head surface, raised reliefs and
the kite-shaped crest blade."""
import numpy as np

from armorkit.kit import M, Surface, ribbon, slab, spiral, spline
from .common import bump, chased_plate, outline, plate_rim, plate_rivets, sym

RX, RY, RZ = 0.098, 0.124, 0.112


def head_surface(grow=0.0):
    def fn(x, y):
        th = x / 0.1
        yy = np.clip(y / (RY + grow), -0.98, 0.98)
        r = np.sqrt(1 - yy * yy)
        return np.stack([(RX + grow) * r * np.sin(th), y, (RZ + grow) * r * np.cos(th)], axis=1)
    return Surface(fn)


def _relief(surf, path, w, h, z, taper=0.12, slot='trim'):
    return surf.wrap(ribbon(np.asarray(path), w, h, z0=z, taper=taper, slot=slot))


def _crest():
    """The figure's crest: a kite-shaped blade with a keel down the middle, widest at the brow,
    rising about ten centimetres above it and dropping to a point between the eyes, with a lyre
    of mirrored scrolls in its face."""
    contour = outline(sym([(0, -0.052, 1), (0.011, -0.026), (0.024, 0.008), (0.031, 0.034, 1),
                           (0.025, 0.070), (0.014, 0.112), (0.0, 0.160, 1)]))

    def profile(x, y):
        keel = 0.007 * np.maximum(0, 1 - np.abs(x) / 0.030) ** 1.5
        return np.stack([x, y, keel - 0.85 * np.maximum(y, 0) ** 2 - 0.9 * x * x], axis=1)

    surf = Surface(profile)
    T = 0.012
    geos = [chased_plate(surf, contour, T, [], bevel=0.0030, step=0.0014, slot='gold'),
            plate_rim(surf, contour, 0.0050, 0.0020, 0.0021, T - 0.0008, 'trim')]
    for side in (-1, 1):
        curl = spiral(0.010 * side, -0.004, 0.0015, 0.0075, 1.1, start=0.0 if side > 0 else np.pi, sign=side, n=44)
        rise = spline([tuple(curl[-1]), (0.015 * side, 0.014), (0.008 * side, 0.034), (0.012 * side, 0.056),
                       (0.010 * side, 0.074), (0.004 * side, 0.086), (0.0012 * side, 0.080)], False, 16)
        geos.append(_relief(surf, np.vstack([curl, rise[1:]]), 0.0036, 0.0036, T - 0.0006, taper=0.1))
    position = M((0, 0.050, 0.104), (-6, 0, 0))
    return [g.xform(position) for g in geos]


def _blade(ctrl, T=0.011, keel=None, lobe=None):
    surf = Surface(lambda x, y: np.stack([x, y, 0.006 - 2.6 * x * x], axis=1))
    loop = outline(ctrl)
    marks = [(keel, 0.0024, 0.0020)] if keel is not None else []
    geos = [chased_plate(surf, loop, T, marks, bevel=0.0030, step=0.0014, slot='gold', inner='inner'),
            plate_rim(surf, loop, 0.0048, 0.0017, 0.0018, T - 0.0008, 'trim')]
    if lobe is not None:
        geos.append(surf.wrap(slab(outline(lobe), t=0.005, bevel=0.002, step=0.0012, slot='trim').xform(M((0, 0, T - 0.001)))))
    return geos
