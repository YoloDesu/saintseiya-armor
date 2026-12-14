"""The classic Sagittarius Gold Cloth: the original anime design, as on the life-size statue and
the game model used as references before the Myth Cloth EX pass. Only the pieces whose shape
differs between the two versions live here; build_sagittarius.py picks them when
--variant classic is given (see variant.py). Smaller differences are switched inline."""
import numpy as np

from armorkit import kit
from armorkit.kit import M, Surface, lathe, ribbon, slab, spiral, spline
from .common import bump, chased_plate, outline, plate_rim, plate_rivets, sym
from .head import _relief, head_surface
from .chasing import leaf
from .wings import _pad_surface, _rings


# ---------------------------------------------------------------- helmet: tall spike, upswept wings

def _diadem():
    """Statue crest. Follow the brow down to the point, then sweep back
    above the head. All the relief sits on the same continuous keel."""
    contour = outline(sym([(0, -0.045, 1), (0.030, -0.005), (0.045, 0.032, 1),
                           (0.034, 0.083), (0.026, 0.14), (0.015, 0.207),
                           (0.006, 0.268), (0, 0.301, 1)]))

    def profile(x, y):
        z = 0.114 - 2.7 * x**2 - 1.76 * (y - 0.012)**2
        z += 0.006 * np.exp(-(x / 0.010)**2)
        return np.stack([x, y, z], axis=1)

    surf = Surface(profile)
    # Two inward-facing hooks at the crown, each returning as a smaller bell.
    # The widths vary with the turn, leaving a clear throat at the centre.
    crown = [(9, 111, .45, .6), (2, 132, 6, 5), (18, 138, 6, 7), (18, 116, 4.8, 6),
             (18, 95, 5, 6), (7, 88, 3, 4), (7, 73, 3.3, 4),
             (7, 57, 4, 6), (25, 53, 7, 6), (23, 69, 4.7, 5),
             (22, 77, 3, 3), (17, 76, 2, 2), (16, 71, .45, .6)]
    bell = [(14, 48, .4, .6), (4, 50, 6, 6), (6, 33, 5, 6), (14, 34, 3.5, 4),
            (22, 35, 3, 4), (22, 45, 4, 4), (32, 43, 4.4, 5),
            (40, 41.4, 4, 5), (35, 29, 5, 5), (28, 32, .5, .8)]
    foot = [(6, 6, .4, .6), (6, 24, 4, 4), (17, 28, 5, 5), (22, 22, 3.5, 4),
            (27, 16, 4, 4), (19, 10, 4, 4), (15, 16, .4, .6)]
    parts = [chased_plate(surf, contour, .012, [], bevel=.003, step=.0016, inner='inner'),
             leaf(surf, .012, [(0, -30, .6, .5), (0, 15, 4, 5), (0, 67, 2, 4), (0, 84, 2, 3),
                              (0, 121, 2, 3), (0, 174, 3, 4), (0, 246, .48, .6)], slot='pale')]
    for s in (-1, 1):
        parts += [leaf(surf, .012, pattern, s) for pattern in (crown, bell, foot)]
    return parts


def _crest():
    if kit.PREMIUM:
        return _diadem()
    contour = outline(sym([(0, -0.026, 1), (0.031, -0.002), (0.034, 0.030), (0.027, 0.090),
                           (0.017, 0.150), (0.007, 0.205), (0.0, 0.240, 1)]))

    def profile(x, y):
        blade = 0.008 * np.exp(-(x / 0.020) ** 2 - ((y - 0.080) / 0.120) ** 2)
        return np.stack([x, y, blade - 0.95 * y * y - 0.58 * x * x], axis=1)

    surf = Surface(profile)
    T = 0.014
    geos = [chased_plate(surf, contour, T, [], bevel=0.0030, step=0.0015, slot='gold'),
            plate_rim(surf, contour, 0.0055, 0.0021, 0.0022, T - 0.0008, 'trim')]
    # the lyre: two S-lines rising from curls at the base and meeting in a heart near the top
    for side in (-1, 1):
        curl = spiral(0.015 * side, 0.020, 0.0018, 0.0095, 1.15, start=0.0 if side > 0 else np.pi, sign=side, n=50)
        rise = spline([tuple(curl[-1]), (0.020 * side, 0.040), (0.011 * side, 0.066), (0.015 * side, 0.094),
                       (0.016 * side, 0.118), (0.009 * side, 0.140), (0.0025 * side, 0.130)], False, 16)
        geos.append(_relief(surf, np.vstack([curl, rise[1:]]), 0.0046, 0.0045, T - 0.0006, taper=0.1))
        geos.append(_relief(surf, spiral(0.011 * side, 0.165, 0.0015, 0.0060, 1.0, start=np.pi / 2, sign=-side, n=36),
                            0.0034, 0.0034, T - 0.0006, taper=0.2))
    position = M((0, 0.071, 0.090), (-14, 0, 0))
    return [g.xform(position) for g in geos]


def _temple():
    # Tall upswept wing at each temple, rising past the crest with a slight outward sweep.
    surf = Surface(lambda x, y: np.stack([x, y, 0.010 - 1.2 * x * x - 0.22 * y * y +
                                         bump(x, y, 0.024, 0.120, 0.040, 0.150, 0.010, 2.5 if kit.PREMIUM else 1.2)], axis=1))
    contour = outline([(-0.030, -0.012, 1), (0.030, -0.010), (0.062, 0.040), (0.082, 0.110),
                       (0.098, 0.190), (0.112, 0.262), (0.110, 0.300, 1), (0.078, 0.236),
                       (0.050, 0.166), (0.024, 0.098), (-0.004, 0.040), (-0.032, 0.006)])
    marks = []
    for i in range(2):
        p = spline([(0.004 + i * 0.020, 0.010), (0.028 + i * 0.018, 0.080),
                    (0.050 + i * 0.014, 0.160), (0.078 + i * 0.008, 0.250)], False, 16)
        marks.append((p, 0.0024, 0.0030))
    geos = [chased_plate(surf, contour, 0.012, [] if kit.PREMIUM else marks, bevel=0.0024,
                         step=0.0017, slot='gold', panel=None if kit.PREMIUM else 0.011),
            plate_rim(surf, contour, 0.0060, 0.0016, 0.0017, 0.011, 'trim')]
    blade = outline([(0.026, -0.002, 1), (0.056, 0.050), (0.074, 0.125), (0.088, 0.205, 1),
                     (0.062, 0.140), (0.040, 0.070), (0.010, 0.012)])
    if kit.PREMIUM:
        blade = outline([(0.024, 0.012, 1), (0.052, 0.060), (0.071, 0.125),
                         (0.089, 0.201, 1), (0.060, 0.129), (0.036, 0.068)])
    geos.append(chased_plate(surf, blade, 0.007, [], lift=0.007, step=0.0015, bevel=0.0026, slot='trim'))
    return geos


def helmet():
    surf = head_surface()
    fine = kit.PREMIUM
    t = 0.009
    half = [(0, -0.050, 1), (0.026, -0.023), (0.057, -0.004), (0.091, 0.000), (0.139, 0.011),
            (0.184, 0.006), (0.218, 0.031, 1), (0.191, 0.060), (0.133, 0.065),
            (0.081, 0.072), (0.043, 0.093), (0, 0.092)]
    if fine:
        half[8:11] = [(.133, .065), (.093, .063), (.067, .085, 1), (.039, .065)]
    contour = outline(sym(half))
    geos = [chased_plate(surf, contour, t, [], step=0.0018, inner='inner', panel=None if fine else 0.024),
            plate_rim(surf, contour, 0.0067, 0.0022, 0.002, t - 0.001)]
    if not fine:
        geos.append(plate_rivets(surf, contour, 0.016, 0.049, t - 0.0018, r=0.0026))
    # the figure's brow: a chain of raised scrolls running from the point over the nose to the temples
    for side in (-1, 1):
        if fine:
            for path in ([(45, 21, .5, .6), (60, 35, 7, 6), (76, 26, 7, 7), (73, 18, 4, 4),
                          (70, 10, 5, 5), (60, 14, 4, 4), (61, 19, .4, .6)],
                         [(43, 46, .5, .6), (56, 33, 5, 5), (75, 53, 6, 6), (83, 40, 4, 4),
                          (91, 27, 7, 6), (77, 28, 3, 3), (78, 35, .5, .6)],
                         [(56, 51, .5, .6), (55, 65, 6, 6), (71, 66, 6, 6), (72, 55, .5, .6)]):
                geos.append(leaf(surf, t, path, side))
            continue
        sweep = spline([(0.006 * side, -0.030), (0.020 * side, -0.006), (0.044 * side, 0.016),
                        (0.080 * side, 0.026), (0.124 * side, 0.024), (0.168 * side, 0.034)], False, 20)
        geos.append(_relief(surf, sweep, 0.0042, 0.0040, t - 0.0006, taper=0.12))
        for cx, cy, r in ((0.046, 0.036, 0.016), (0.098, 0.042, 0.015), (0.146, 0.045, 0.013)):
            geos.append(_relief(surf, spiral(cx * side, cy, 0.0020, r, 1.2, start=-np.pi / 2, sign=-side, n=50),
                                0.0040, 0.0038, t - 0.0006, taper=0.16))
    geos += _crest()
    band = outline([(0.193, 0.011, 1), (0.264, 0.007), (0.315, -0.004), (0.373, 0.007),
                    (0.439, 0.014, 1), (0.439, 0.050, 1), (0.315, 0.042), (0.193, 0.049, 1)])
    seat = 0.0025 if fine else 0
    geos.append(chased_plate(surf, band, 0.008 - seat, [], lift=seat, bevel=0.0023 if fine else 0.0027,
                             step=0.0024, inner='inner', panel=None if fine else 0.011))
    # Stop the rear bead short of the brow's overlapping ends.
    clear = [(np.array([[x, 0], [x, 0.06]]), 0.019) for x in (0.209, 0.419)] if fine else None
    geos.append(plate_rim(surf, band, 0.006, 0.0017, 0.0019, 0.007, clear=clear))

    for s in (-1, 1):
        crest = _temple()
        turn = M(r=(-8, 32, 0))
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
        tail = spline([((0.225 if fine else 0.216) * s, 0.027), (0.27 * s, 0.026), (0.299 * s, 0.018)], False, 14)
        geos.append(surf.wrap(ribbon(tail, 0.0026, 0.0024, z0=0.0074, step=0.0024, taper=0.32)))
    return geos


# ---------------------------------------------------------------- pauldron: wide flat crescent with lames

def shoulder():
    fine = kit.PREMIUM
    surf = _pad_surface()
    ctrl = [
        (-0.118, 0.0, 1), (-0.1, 0.045), (-0.05, 0.088), (0.03, 0.118), (0.11, 0.108), (0.175, 0.072),
        (0.222, 0.03), (0.252, 0.004, 1), (0.215, -0.04), (0.15, -0.092), (0.06, -0.122),
        (-0.03, -0.1), (-0.09, -0.06),
    ]
    T = 0.0075
    geos = [chased_plate(surf, outline(ctrl), T, [], bevel=0.0026, step=0.0036, inner='inner',
                         panel=None if fine else 0.032)]
    if fine:
        # The statue has a polished lip and uninterrupted crescent faces.
        geos += _rings(surf, ctrl, T, insets=(0.007,), w=(0.003,))
    else:
        geos += _rings(surf, ctrl, T)
        geos.append(plate_rivets(surf, outline(ctrl), 0.022, 0.038, T - 0.0015, r=0.0032))
    # raised top layer: a second, smaller plate following the same curve
    top = [(-0.095, 0.0, 1), (-0.044, 0.053), (0.048, 0.081), (0.134, 0.063), (0.227, 0.011, 1),
           (0.135, -0.050), (0.049, -0.084), (-0.047, -0.054)]
    up = _pad_surface(lift=T - 0.001)
    if fine:
        # All three layers share a normal field, even on the upturned end.
        # A vertical translation buries the lip along the sloping sides.
        up = surf
        top[4] = (0.220, 0.008, 1)
        geos.append(chased_plate(up, outline(top), 0.010, [], bevel=0.0038, step=0.0023,
                                 lift=T - 0.001, slot='gold'))
        geos += _rings(up, top, T + 0.009, insets=(0.008,), w=(0.0025,), slot='trim')
        crown = [(-0.062, 0, 1), (-0.016, 0.028), (0.058, 0.047), (0.124, 0.036),
                 (0.183, 0.006, 1), (0.118, -0.024), (0.055, -0.036), (-0.014, -0.023)]
        geos.append(chased_plate(up, outline(crown), 0.0085, [], bevel=0.0032, step=0.0022,
                                 lift=T + 0.0075, slot='gold'))
        geos += _rings(up, crown, T + 0.016, insets=(0.006,), w=(0.0021,), slot='trim')
        return geos
    # the figure's pauldrons are smooth crescents: layered plates and rims, no engraving
    geos.append(chased_plate(up, outline(top), 0.010, [], bevel=0.0038, step=0.0023, slot='gold'))
    geos += _rings(up, top, 0.010, insets=(0.009,), w=(0.0025,), slot='trim')
    flange = [(0.018, -0.016, 1), (0.050, -0.033), (0.128, -0.022), (0.225, 0.01, 1),
              (0.141, 0.001), (0.073, -0.011)]
    geos.append(chased_plate(up, outline(flange), 0.009, [], bevel=0.0035, step=0.0029, lift=0.007, slot='trim'))
    # Third tier: a pointed ridge plate riding the crown of the pauldron, out to the upturned tip.
    top2 = _pad_surface(lift=T + 0.0075)
    ridge = [(-0.070, 0.0, 1), (-0.030, 0.030), (0.060, 0.044), (0.150, 0.034), (0.238, 0.006, 1),
             (0.150, -0.022), (0.060, -0.034), (-0.030, -0.026)]
    geos.append(chased_plate(top2, outline(ridge), 0.0085, [], bevel=0.0032, step=0.0022, slot='gold', panel=0.010))
    geos.append(plate_rim(top2, outline(ridge), 0.0055, 0.0017, 0.0018, 0.0078, 'trim'))
    geos.append(plate_rivets(top2, outline(ridge), 0.014, 0.045, 0.0072, r=0.0028))
    return geos


def shoulder_lames():
    # Scalloped upper-arm lames descend from the underside of the pauldron.
    geos = []
    for k in range(4):
        top_y = 0.023 - k * 0.046
        r = 0.083 - k * 0.0068
        arm = Surface(lambda x, y: np.stack([r * np.cos(x / r), y, -0.9 * r * np.sin(x / r)], axis=1))
        w = 0.116 - k * 0.011
        lame = [(-w, top_y + 0.006, 1), (0.0, top_y + 0.014), (w, top_y + 0.006, 1),
                (0.91 * w, top_y - 0.035), (0.46 * w, top_y - 0.047), (0.0, top_y - 0.064, 1),
                (-0.46 * w, top_y - 0.047), (-0.91 * w, top_y - 0.035)]
        loop = outline(lame)
        place = M((0.034, 0.0, 0.0), (0, 0, 18))
        if kit.PREMIUM:
            # At the narrow axis the 6.8 mm radial pitch gives only 6.12 mm
            # of clearance. Leave room for the raised lip of the next lame.
            geos.append(chased_plate(arm, loop, 0.0046, [], bevel=0.0019, step=0.0032, inner='inner').xform(place))
            geos.append(plate_rim(arm, loop, 0.006, 0.0017, 0.0016, 0.0037, 'trim').xform(place))
            continue
        geos.append(chased_plate(arm, loop, 0.007, [], bevel=0.0025, step=0.0032, inner='inner', panel=0.011).xform(place))
        geos.append(plate_rim(arm, loop, 0.006, 0.0017, 0.0019, 0.006, 'trim').xform(place))
        geos.append(plate_rivets(arm, loop, 0.016, 0.052, 0.0054, r=0.0028).xform(place))
    return geos
