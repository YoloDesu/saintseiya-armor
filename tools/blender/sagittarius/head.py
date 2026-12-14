"""Open golden tiara as on the Sagittarius figure: a kite-shaped crest with a lyre of scrolls
pointing down between the eyes, straight brow bars with a curl each, and at each side one long
piece: a tall notched horn above the brow and the cheek guard below, ending in a lobe at the jaw."""
import numpy as np

from armorkit.kit import FLAT, M, Surface, lathe, ribbon, slab, spiral, spline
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


def _horn():
    """The tall horn above the brow at each side, notched on its inner edge where it meets the
    brow bar. Local frame: x across (outward), y up, origin at the joint."""
    ctrl = [(0.002, 0.158, 1), (0.018, 0.118), (0.021, 0.060), (0.022, 0.004, 1), (-0.012, 0.004, 1),
            (-0.004, 0.016, 1), (-0.010, 0.034, 1), (-0.006, 0.090), (-0.002, 0.132)]
    return _blade(ctrl, keel=spline([(0.007, 0.140), (0.008, 0.080), (0.007, 0.036)], False, 10))


def _cheek():
    """The cheek guard below the joint, ending in a rounded lobe at the jaw."""
    ctrl = [(0.020, 0.004, 1), (0.019, -0.045), (0.016, -0.080), (0.015, -0.100), (0.006, -0.114),
            (-0.009, -0.114), (-0.018, -0.100), (-0.015, -0.080), (-0.012, -0.040), (-0.012, 0.004, 1)]
    lobe = [(0.0, -0.111, 1), (0.011, -0.103), (0.011, -0.088), (0.0, -0.080, 1), (-0.011, -0.088), (-0.011, -0.103)]
    return _blade(ctrl, T=0.010, lobe=lobe)


def helmet():
    surf = head_surface()
    t = 0.010
    # brow bars: a straight band across the forehead to the temples, rising a little outward
    half = [(0, 0.036), (0.060, 0.038), (0.110, 0.042), (0.132, 0.046, 1), (0.134, 0.080, 1),
            (0.110, 0.077), (0.060, 0.072), (0, 0.071)]
    contour = outline(sym(half))
    geos = [chased_plate(surf, contour, t, [], step=0.0016, bevel=0.0030, inner='inner', panel=0.008),
            plate_rim(surf, contour, 0.0050, 0.0022, 0.0020, t - 0.0008)]
    for side in (-1, 1):
        # a raised curl on each bar, its tail running in under the crest
        curl = spiral(0.090 * side, 0.058, 0.0015, 0.0105, 1.15, start=-np.pi / 2, sign=-side, n=46)
        tail = spline([tuple(curl[-1]), (0.070 * side, 0.050), (0.050 * side, 0.052), (0.036 * side, 0.056)], False, 12)
        geos.append(_relief(surf, np.vstack([curl, tail[1:]]), 0.0040, 0.0038, t - 0.0006, taper=0.14))
    geos += _crest()
    band = outline([(0.126, 0.042, 1), (0.264, 0.036), (0.315, 0.030), (0.373, 0.036),
                    (0.439, 0.040, 1), (0.439, 0.072, 1), (0.315, 0.066), (0.126, 0.078, 1)])
    geos.append(chased_plate(surf, band, 0.008, [], bevel=0.0027, step=0.0024, inner='inner', panel=0.009))
    geos.append(plate_rim(surf, band, 0.006, 0.0017, 0.0019, 0.007))
    for s in (-1, 1):
        mirror = M(s=(s, 1, 1))
        joint = M((0.084, 0.058, 0.044), (0, 56, 0))
        # the horns flare out into a V; the cheek guards turn in toward the jaw
        geos.extend(g.xform(mirror @ joint @ M(r=(0, 0, -19))) for g in _horn())
        geos.extend(g.xform(mirror @ joint @ M(r=(0, 4, -13))) for g in _cheek())
        # the block where bar, horn and cheek guard meet
        block = outline([(-0.014, -0.017, 1), (0.014, -0.017, 1), (0.016, 0.017, 1), (-0.012, 0.017, 1)])
        geos.append(FLAT.wrap(slab(block, t=0.017, bevel=0.003, step=0.0012, slot='trim')).xform(
            mirror @ joint @ M((0.002, 0, -0.006))))
    return geos
