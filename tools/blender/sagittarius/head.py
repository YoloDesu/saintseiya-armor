"""Open golden diadem with a central blade, swept temple crests and layered cheek guards."""
import numpy as np

from armorkit.kit import M, Surface, lathe, ribbon, slab, spiral, spline
from .common import bump, chased_plate, outline, plate_rim, plate_rivets, sym

RX, RY, RZ = 0.098, 0.124, 0.112


def head_surface(grow=0.0):
    def fn(x, y):
        th = x / 0.1
        yy = np.clip(y / (RY + grow), -0.98, 0.98)
        r = np.sqrt(1 - yy * yy)
        return np.stack([(RX + grow) * r * np.sin(th), y, (RZ + grow) * r * np.cos(th)], axis=1)
    return Surface(fn)


def _crest():
    contour = outline(sym([(0, -0.026, 1), (0.029, 0.001), (0.044, 0.045), (0.036, 0.092),
                           (0.024, 0.135), (0.009, 0.173), (0.0, 0.206, 1)]))

    def profile(x, y):
        blade = 0.010 * np.exp(-(x / 0.016) ** 2 - ((y - 0.071) / 0.105) ** 2)
        return np.stack([x, y, blade - 1.25 * y * y - 0.58 * x * x], axis=1)

    surf = Surface(profile)
    marks = []
    for s in (-1, 1):
        side = spline([(0.008 * s, 0.008), (0.028 * s, 0.042), (0.022 * s, 0.082),
                       (0.012 * s, 0.126), (0.0048 * s, 0.168)], False, 16)
        flourish = spiral(0.020 * s, 0.037, 0.010, 0.0016, 1.2, sign=s)
        marks += [(side, 0.0022, 0.0040), (flourish, 0.0016, 0.0024)]
    geos = [chased_plate(surf, contour, 0.016, marks, bevel=0.0032, step=0.0015, slot='gold'),
            plate_rim(surf, contour, 0.008, 0.0023, 0.0024, 0.0148, 'trim')]
    spine = outline(sym([(0, -0.006, 1), (0.020, 0.040), (0.011, 0.090), (0.005, 0.137), (0, 0.174, 1)]))
    geos.append(surf.wrap(slab(spine, t=0.008, bevel=0.0034, step=0.0021, slot='trim').xform(M((0, 0, 0.013)))))
    position = M((0, 0.071, 0.090), (-18, 0, 0))
    return [g.xform(position) for g in geos]


def _temple():
    # Each long crest is a hollow-like swept blade with its own folded leading flange.
    surf = Surface(lambda x, y: np.stack([x, y, 0.012 - 1.55 * x * x - 0.86 * y * y +
                                         bump(x, y, 0.028, 0.076, 0.041, 0.091, 0.018, 1.2)], axis=1))
    contour = outline([(-0.024, -0.014, 1), (0.019, -0.011), (0.065, 0.015), (0.10, 0.069),
                       (0.132, 0.155), (0.159, 0.216, 1), (0.104, 0.18), (0.068, 0.138),
                       (0.050, 0.096), (0.021, 0.062), (0.003, 0.037), (-0.025, 0.000)])
    marks = []
    for i in range(3):
        p = spline([(-0.006 + i * 0.011, 0.004), (0.033 + i * 0.012, 0.049),
                    (0.067 + i * 0.010, 0.092), (0.120 + i * 0.007, 0.172 + 0.012 * i)], False, 16)
        marks.append((p, 0.0026, 0.0034))
    geos = [chased_plate(surf, contour, 0.012, marks, bevel=0.0024, step=0.0017, slot='gold', panel=0.013),
            plate_rim(surf, contour, 0.0065, 0.0016, 0.0017, 0.011, 'trim')]
    blade = outline([(0.020, -0.001, 1), (0.060, 0.013), (0.103, 0.039), (0.134, 0.082, 1),
                     (0.102, 0.066), (0.074, 0.054), (0.039, 0.031)])
    geos.append(chased_plate(surf, blade, 0.008, [(spline([(0.038, 0.011), (0.089, 0.040),
                                                         (0.122, 0.07)], False, 10), 0.0023, 0.0022)],
                             lift=0.007, step=0.0015, bevel=0.0028, slot='trim'))
    return geos


def helmet():
    surf = head_surface()
    t = 0.009
    half = [(0, -0.050, 1), (0.026, -0.023), (0.057, -0.004), (0.091, 0.000), (0.139, 0.011),
            (0.184, 0.006), (0.218, 0.031, 1), (0.191, 0.060), (0.133, 0.065),
            (0.081, 0.072), (0.043, 0.093), (0, 0.092)]
    contour = outline(sym(half))
    marks = []
    for s in (-1, 1):
        brow = spline([(0.013 * s, -0.017), (0.050 * s, 0.025), (0.088 * s, 0.035),
                       (0.127 * s, 0.023), (0.171 * s, 0.039)], False, 16)
        marks += [(brow, 0.0025, 0.004), (spiral(0.100 * s, 0.034, 0.014, 0.002, 1.2, sign=s), 0.0018, 0.0028)]
    geos = [chased_plate(surf, contour, t, marks, step=0.0018, inner='inner', panel=0.024),
            plate_rim(surf, contour, 0.0067, 0.0022, 0.002, t - 0.001),
            plate_rivets(surf, contour, 0.016, 0.049, t - 0.0018, r=0.0026)]
    brow = outline(sym([(0, -0.034, 1), (0.014, -0.004), (0.030, 0.025), (0.055, 0.045, 1),
                        (0.024, 0.048), (0, 0.061, 1)]))
    line = spline([(0, -0.023), (0, 0.006), (0, 0.042)], False, 12)
    geos.append(chased_plate(surf, brow, 0.011, [(line, 0.0022, 0.0043)], bevel=0.0036,
                             step=0.0018, lift=t - 0.0025, slot='trim'))
    geos += _crest()
    band = outline([(0.193, 0.011, 1), (0.264, 0.007), (0.315, -0.004), (0.373, 0.007),
                    (0.439, 0.014, 1), (0.439, 0.050, 1), (0.315, 0.042), (0.193, 0.049, 1)])
    geos.append(chased_plate(surf, band, 0.008, [], bevel=0.0027, step=0.0024, inner='inner', panel=0.011))
    geos.append(plate_rim(surf, band, 0.006, 0.0017, 0.0019, 0.007))

    for s in (-1, 1):
        crest = _temple()
        turn = M(r=(-29, 39, 0))
        mirror = M(s=(s, 1, 1))
        base = M((0.075 * s, 0.021, 0.052)) @ mirror @ turn
        geos.extend(g.xform(base) for g in crest)
        boss = M((0.085 * s, -0.011, -0.012), (0, 0, -90 * s))
        for profile, slot, closed in [
            ([(0, 0), (0.033, 0), (0.036, 0.006), (0.033, 0.013), (0.023, 0.018), (0, 0.019)], 'gold', False),
            ([(0.026, 0.014), (0.029, 0.017), (0.025, 0.020), (0.022, 0.019)], 'dark', True),
            ([(0, 0.017), (0.016, 0.018), (0.017, 0.020), (0.012, 0.025), (0, 0.026)], 'trim', False),
        ]:
            geos.append(lathe(profile, seg=44, slot=slot, closed_profile=closed).xform(boss))
        cheek_ctrl = [(0.084, -0.007), (0.128, 0.009), (0.161, -0.014), (0.154, -0.053),
                      (0.123, -0.090), (0.090, -0.119, 1), (0.093, -0.079), (0.084, -0.040)]
        cheek = outline([(x * s, y, *corner) for x, y, *corner in cheek_ctrl])
        ch = head_surface(0.009)
        scroll = spline([(0.102 * s, -0.082), (0.131 * s, -0.050), (0.136 * s, -0.026),
                         (0.122 * s, -0.017), (0.113 * s, -0.035)], False, 16)
        geos.append(chased_plate(ch, cheek, 0.010, [(scroll, 0.0019, 0.0032)], bevel=0.0036, step=0.0015, inner='inner'))
        geos.append(plate_rim(ch, cheek, 0.006, 0.0015, 0.0018, 0.0091))
        tail = spline([(0.216 * s, 0.027), (0.27 * s, 0.026), (0.299 * s, 0.018)], False, 14)
        geos.append(surf.wrap(ribbon(tail, 0.0026, 0.0024, z0=0.0074, step=0.0024, taper=0.32)))
    return geos
