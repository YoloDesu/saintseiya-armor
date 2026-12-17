"""Estrutura de objeto: the frame that gives the centaur its horse body in the object form
(like the "object frame" of the collectible figure), dressed in gold barding as in the anime's
totem: shingled lames over a dark hollow core, flame guards on the flanks, a domed crupper with
the rump medallion, a segmented waist, the archer's back plate, leg plates with claw spurs and
feathered hooves. There is no mannequin inside: the empty armour shows dark through its gaps.
Built directly in the object pose's world coordinates (facing +x, ground at y=0). Leg joints
match the poses in src/app/cloths/sagittarius/model/sagittarius.model.ts."""
import math

import numpy as np

from armorkit.kit import (
    M, Surface, aim_matrix, ellipse, ellipsoid, gem_on, lathe, offset, orient, resample, ribbon, slab, spiral,
    spline, studs, tube,
)
from .common import bump, chased_plate, cylinder, interp, outline, plate_rim, plate_rivets, sym
from .wings import feather

BODY_Y = 1.03
# The archer's torso turns on the waist so the chest faces the viewer and the bow shoulder the
# target. Same angle as TWIST in src/app/cloths/sagittarius/model/sagittarius.model.ts.
TWIST = 70
FRONT_KNEE_L = (0.64, 0.97, -0.17)
FRONT_HOOF_L = (0.49, 0.60, -0.19)
FRONT_KNEE_R = (0.37, 0.59, 0.19)
FRONT_HOOF_R = (0.40, 0.04, 0.21)
HIND_HIP_L = (-0.64, 1.0, -0.13)
HIND_HOCK_L = (-0.92, 0.43, -0.17)
HIND_HIP_R = (-0.58, 1.0, 0.13)
HIND_HOCK_R = (-0.73, 0.45, 0.16)

BARREL_X = [-0.88, -0.86, -0.8, -0.68, -0.5, -0.28, -0.08, 0.1, 0.22, 0.32, 0.37, 0.39]
BARREL_R = [0.0, 0.09, 0.16, 0.2, 0.215, 0.21, 0.2, 0.205, 0.2, 0.16, 0.09, 0.0]


def barrel_r(x):
    return interp(x, BARREL_X, BARREL_R)


def _barrel():
    """Hollow-looking core: dark inner metal seen only between the lames and under the belly."""
    xs = np.linspace(BARREL_X[0], BARREL_X[-1], 44)
    prof = [(r * 0.97, x) for x, r in zip(xs, barrel_r(xs))]
    g = lathe(prof, seg=36, rz=0.86, slot='inner')
    return g.xform(M((0.0, BODY_Y, 0.0), (0, 0, -90)))


def _barding():
    """Shingled lames over the barrel, from the croup forward. Each front lame rides over the one
    behind it; they wrap the back and both flanks and leave the belly open."""
    geos = []
    vc = 0.2 * math.pi / 2  # sheet v of the spine
    vlo, vhi = -0.105, 2 * vc + 0.105
    edges = np.linspace(-0.66, 0.24, 7)
    for i, (x0, x1) in enumerate(zip(edges[:-1], edges[1:])):
        surf = flank_surface(lift=0.004 + 0.004 * i)
        a, b = x0 - 0.018, x1 + 0.006
        ctrl = [(a, vlo + 0.035), ((a + b) / 2, vlo - 0.004, 1), (b, vlo + 0.035),
                (b - 0.004, vc - 0.13), (b + 0.026, vc, 1), (b - 0.004, vc + 0.13),
                (b, vhi - 0.035), ((a + b) / 2, vhi + 0.004, 1), (a, vhi - 0.035),
                (a - 0.002, vc + 0.13), (a + 0.026, vc, 1), (a - 0.002, vc - 0.13)]
        loop = outline(ctrl)
        T = 0.0085
        marks = []
        for sgn in (-1, 1):
            flame = spline([(b - 0.02, vc + sgn * 0.035), (b - 0.045, vc + sgn * 0.12),
                            ((a + b) / 2, vc + sgn * 0.25), (a + 0.035, vc + sgn * 0.33),
                            ((a + b) / 2 + 0.01, vc + sgn * 0.39)], False, 16)
            marks.append((flame, 0.0034, 0.0042))
        marks.append((spline([(a + 0.04, vc), (b - 0.015, vc)], False, 6), 0.0026, 0.0032))
        geos.append(chased_plate(surf, loop, T, marks, bevel=0.0034, step=0.0034, inner='inner', panel=0.026))
        geos.append(plate_rim(surf, loop, 0.0085, 0.0026, 0.0024, T - 0.0006, 'trim'))
        geos.append(plate_rivets(surf, loop, 0.0165, 0.05, T - 0.001, r=0.0032, slot='trim'))
    return geos


def _waist():
    """Segmented waist joining the horse to the human torso: dark core and three gold lames."""
    path = np.array([(0.19, 1.09, 0), (0.25, 1.19, 0), (0.29, 1.27, 0), (0.3, 1.33, 0), (0.3, 1.46, 0)])
    radii = [0.166, 0.151, 0.134, 0.124, 0.118]
    geos = [tube(path, [r * 0.94 for r in radii], sides=28, ellip=(0.85, 1), caps=False, slot='inner')]
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    for k, t in enumerate((0.16, 0.38, 0.6)):
        d = t * L[-1]
        c = np.array([np.interp(d, L, path[:, j]) for j in range(3)])
        r = float(np.interp(d, L, radii)) * 0.98
        tan = path[min(len(path) - 1, int(np.searchsorted(L, d)))] - path[max(0, int(np.searchsorted(L, d)) - 1)]
        F = aim_matrix(c, c - tan, front=(1, 0, 0))
        band = lathe([(r - 0.006, -0.03), (r + 0.004, -0.028), (r + 0.011, -0.010), (r + 0.012, 0.016),
                      (r + 0.006, 0.030), (r - 0.006, 0.030)], seg=48, closed_profile=True, rz=0.88, slot='gold')
        geos.append(band.xform(F))
        rim = lathe([(r + 0.010, 0.020), (r + 0.016, 0.024), (r + 0.012, 0.031), (r + 0.006, 0.028)],
                    seg=48, closed_profile=True, rz=0.88, slot='trim')
        geos.append(rim.xform(F))
    return geos


def _human_back():
    """The object frame closes the archer's torso with a cast back plate under the wing roots,
    turned on the waist with the chest (the archer's stance)."""
    from .torso import back, back_sockets
    return [g.xform(M((0.3, 1.56, 0.0), (0, 90 - TWIST, 0))) for g in back() + back_sockets()]


def flank_surface(lift=0.034):
    """Right flank (+z), seen from +z: sheet x runs toward the head, y upward."""
    def fn(u, v):
        r = barrel_r(u) + lift
        phi = v / 0.2
        return np.stack([u, BODY_Y + r * np.sin(phi), r * 0.86 * np.cos(phi)], axis=1)
    return Surface(fn)


def _flank():
    """Flame-shaped guard on the lower flank, below the saddle, sweeping back from the girth."""
    surf = flank_surface(lift=0.026)
    ctrl = [(0.20, -0.012, 1), (0.13, -0.088), (-0.02, -0.132), (-0.22, -0.142), (-0.42, -0.118),
            (-0.56, -0.062, 1), (-0.45, -0.060), (-0.50, -0.020, 1), (-0.36, -0.034), (-0.30, 0.004, 1),
            (-0.16, -0.014), (0.02, 0.006), (0.14, 0.012)]
    loop = outline(ctrl)
    marks = [(spiral(0.06, -0.064, 0.048, 0.007, 1.35, start=math.pi * 0.9, sign=1, n=110), 0.0042, 0.0058),
             (spline([(0.0, -0.118), (-0.18, -0.122), (-0.36, -0.098), (-0.49, -0.064)], False, 18), 0.0036, 0.0052),
             (spline([(-0.03, -0.030), (-0.17, -0.044), (-0.29, -0.030)], False, 12), 0.0030, 0.0044)]
    t = 0.013
    geos = [chased_plate(surf, loop, t, marks, bevel=0.0045, step=0.0032, inner='inner', panel=0.028),
            plate_rim(surf, loop, 0.0095, 0.0028, 0.0027, t - 0.0008, 'trim'),
            plate_rivets(surf, loop, 0.019, 0.055, t - 0.001, r=0.0034, slot='trim')]
    boss = gem_on(surf, 0.06, -0.064, t + 0.026 - 0.026, r=0.014, h=0.010)
    geos += boss
    return geos


def crupper_surface(lift=0.0, cx=-0.700, R=0.224):
    """Dome over the hindquarters (seen from behind): sheet x runs toward +z, y upward. Squashed
    across like the barrel, so its rim meets the last lame of the barding."""
    def fn(x, y):
        d = np.sqrt(np.maximum((R + lift) ** 2 - x * x - y * y, 1e-6))
        return np.stack([cx - d, BODY_Y + y, 0.88 * x], axis=1)
    return Surface(fn)


def _rump():
    """Crupper: a cast dome over the croup with radiating flames, a rim of rivets, the rump
    medallion and its gem at the centre, and a socket for the tail."""
    surf = crupper_surface(lift=0.004)
    T = 0.009
    outer = ellipse(0.0, 0.0, 0.212, 0.206, n=96)
    marks = []
    for k in range(8):
        a0 = math.pi / 4 * k + math.pi / 8
        flame = np.array([(r * math.cos(a0 + 0.35 * math.sin(r * 18)), r * math.sin(a0 + 0.35 * math.sin(r * 18)))
                          for r in np.linspace(0.105, 0.19, 14)])
        marks.append((flame, 0.0034, 0.0046))
    geos = [chased_plate(surf, outer, T, marks, bevel=0.0035, step=0.0036, inner='inner', panel=0.034),
            plate_rim(surf, outer, 0.0095, 0.0030, 0.0028, T - 0.0006, 'trim'),
            plate_rivets(surf, outer, 0.022, 0.05, T - 0.001, r=0.0036, slot='trim')]
    # raised medallion
    msurf = crupper_surface(lift=0.004 + T - 0.002)
    disc = ellipse(0.0, 0.0, 0.092, 0.09, n=72)
    spirals = [(spiral(0.046 * math.cos(a), 0.046 * math.sin(a), 0.022, 0.004, 1.25, start=a + math.pi, sign=1, n=60), 0.0026, 0.0036)
               for a in (math.pi / 4, 3 * math.pi / 4, 5 * math.pi / 4, 7 * math.pi / 4)]
    geos.append(chased_plate(msurf, disc, 0.010, spirals, bevel=0.0035, step=0.0024, slot='trim'))
    geos.append(plate_rim(msurf, disc, 0.006, 0.0022, 0.0022, 0.0095, 'gold'))
    geos += gem_on(msurf, 0.0, 0.0, 0.0095, r=0.024, h=0.015, seg=8)
    return geos


def peytral_surface(lift=0.0, xc=0.192, R=0.212):
    """Dome over the horse's chest, seen from the front (+x): sheet x runs toward -z, y upward."""
    def fn(x, y):
        d = np.sqrt(np.maximum((R + lift) ** 2 - x * x - y * y, 1e-6))
        return np.stack([xc + d, BODY_Y + y, -0.88 * x], axis=1)
    return Surface(fn)


def _peytral():
    """Breastplate between the forelegs: a pointed shield with the wing motif and a medallion."""
    surf = peytral_surface(lift=0.006)
    ctrl = [(0, -0.198, 1), (0.10, -0.158), (0.158, -0.070), (0.170, 0.030), (0.125, 0.092, 1),
            (0.05, 0.070), (0, 0.084, 1), (-0.05, 0.070), (-0.125, 0.092, 1), (-0.170, 0.030), (-0.158, -0.070), (-0.10, -0.158)]
    loop = outline(ctrl)
    marks = [(spline([(0, -0.17), (0, -0.07)], False, 6), 0.0028, 0.0036)]
    for sgn in (1, -1):
        base = np.array([0.03 * sgn, -0.02])
        for k, (tx, ty) in enumerate(((0.145, -0.050), (0.140, 0.020), (0.105, 0.065))):
            tip = np.array([tx * sgn, ty])
            axis = tip - base
            side = np.array([-axis[1], axis[0]]) / np.linalg.norm(axis) * sgn
            leaf = spline([tuple(base), tuple(base + axis * 0.4 + side * 0.016), tuple(tip),
                           tuple(base + axis * 0.45 - side * 0.010)], True, 14)
            marks.append((leaf, 0.0024, 0.0034, True))
        marks.append((spline([(0.02 * sgn, -0.09), (0.07 * sgn, -0.115), (0.115 * sgn, -0.10)], False, 10), 0.0024, 0.0032))
    T = 0.011
    geos = [chased_plate(surf, loop, T, marks, bevel=0.0038, step=0.0032, inner='inner', panel=0.016),
            plate_rim(surf, loop, 0.0075, 0.0028, 0.0026, T - 0.0006, 'trim'),
            plate_rivets(surf, loop, 0.012, 0.05, T - 0.001, r=0.0032, slot='trim')]
    msurf = peytral_surface(lift=0.006 + T - 0.002)
    disc = ellipse(0.0, -0.02, 0.034, 0.034, n=64)
    geos.append(chased_plate(msurf, disc, 0.010, [(spiral(0, -0.02, 0.024, 0.004, 1.2, start=0, sign=1, n=60), 0.0022, 0.0030)],
                             bevel=0.0032, step=0.0022, slot='trim'))
    geos.append(plate_rim(msurf, disc, 0.005, 0.0018, 0.0018, 0.0095, 'gold'))
    geos += gem_on(msurf, 0.0, -0.02, 0.0095, r=0.013, h=0.009, seg=8)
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


def _leg_plate(a, b, r0, r1, cover=200, slot='gold', top_pad=0.02, bottom_pad=0.02, outside=1):
    """Shell around a leg segment (local -y from a to b), centred on the front (+x)."""
    L = float(np.linalg.norm(np.asarray(b, float) - np.asarray(a, float)))
    R = (r0 + r1) / 2 + 0.01
    surf = cylinder(lambda y: interp(y, [-L, 0.0], [r1 + 0.011, r0 + 0.011]), rz=1.0, R=R)
    d = lambda deg: math.radians(deg) * R
    T = 0.0065
    half = cover / 2
    ctrl = [(d(-half), -top_pad - 0.02), (d(0), -top_pad + 0.012, 1), (d(half), -top_pad - 0.02),
            (d(half), -L + bottom_pad + 0.02), (d(0), -L + bottom_pad - 0.014, 1), (d(-half), -L + bottom_pad + 0.02)]
    t = T + 0.004
    loop = outline(ctrl)
    geos = [chased_plate(surf, loop, t, [], bevel=0.0036, step=0.0034, slot=slot, inner='inner', panel=0.02),
            plate_rim(surf, loop, 0.009, 0.0020, 0.0020, t - 0.0008, 'trim')]
    y0, y1 = -top_pad - 0.012, -L + bottom_pad + 0.012
    span = y0 - y1
    cape = outline([(d(0), y0, 1), (d(35), y0 - span * 0.18), (d(48), y0 - span * 0.51),
                    (d(34), y1 + span * 0.15), (d(-7), y1, 1), (d(-39), y1 + span * 0.29),
                    (d(-40), y0 - span * 0.23)])
    groove = spline([(d(4), y0 - span * 0.10), (d(24), y0 - span * 0.34),
                     (d(21), y0 - span * 0.59), (d(0), y1 + span * 0.1)], False, 19)
    geos.append(chased_plate(surf, cape, 0.012, [(groove, 0.0030, 0.0045)], bevel=0.0037,
                             step=0.0031, lift=t - 0.003, slot='trim'))
    # The outward face gets a substantial guard, not a cylindrical continuation of the shin.
    wing = outline([(d(30 * outside), y0 - 0.015, 1), (d(74 * outside), y0 - 0.008),
                    (d(117 * outside), y0 - span * 0.23, 1), (d(103 * outside), y0 - span * 0.56),
                    (d(90 * outside), y1 + span * 0.18), (d(60 * outside), y1 - 0.003, 1),
                    (d(43 * outside), y1 + span * 0.25), (d(64 * outside), y0 - span * 0.42)])
    vein = spline([(d(66 * outside), y1 + 0.014), (d(81 * outside), y0 - span * 0.60),
                   (d(94 * outside), y0 - span * 0.31), (d(68 * outside), y0 - span * 0.17)], False, 17)

    def shield_surface(x, y):
        p = surf.fn(x, y)
        swell = bump(x, y, d(84 * outside), y0 - span * 0.39, R * 0.90, span * 0.51, 0.019, 1.15)
        p[:, 0] += np.sin(x / R) * swell
        p[:, 2] += np.cos(x / R) * swell
        return p

    shield = Surface(shield_surface)
    geos.append(chased_plate(shield, wing, 0.015, [(vein, 0.0032, 0.0055)], bevel=0.0042,
                             step=0.0032, lift=t - 0.007, slot='gold'))
    geos.append(plate_rim(shield, wing, 0.0076, 0.0022, 0.0022, t + 0.006, 'trim'))
    F = aim_matrix(a, b, front=(1, 0, 0))
    return [g.xform(F) for g in geos]


def _leg(a, b, ra, rb, slot='inner'):
    """Leg core: dark inner tube wrapped in segmented gold lames (seen behind the leg plates)
    and a jointed ball at the lower end."""
    a, b = np.array(a, float), np.array(b, float)
    pts = [a + (b - a) * t for t in np.linspace(0, 1, 24)]
    radii = np.interp(np.linspace(0, 1, 24), [0, 0.3, 1], [ra, ra * 1.08, rb])
    geos = [tube(pts, radii, sides=24, slot=slot), ellipsoid(tuple(b), (rb * 1.25,) * 3, seg=24, rings=16, slot='trim')]
    F = aim_matrix(a, b, front=(1, 0, 0))
    L = float(np.linalg.norm(b - a))
    for t in np.linspace(0.16, 0.84, 5):
        r = float(np.interp(t, [0, 0.3, 1], [ra, ra * 1.08, rb]))
        band = lathe([(r * 0.98, -0.022), (r + 0.004, -0.020), (r + 0.008, -0.006), (r + 0.008, 0.012),
                      (r + 0.004, 0.022), (r * 0.98, 0.022)], seg=48, closed_profile=True, slot='gold')
        rim = lathe([(r + 0.006, 0.014), (r + 0.010, 0.017), (r + 0.008, 0.023), (r + 0.004, 0.021)],
                    seg=48, closed_profile=True, slot='trim')
        at = F @ M((0, -t * L, 0))
        geos += [band.xform(at), rim.xform(at)]
    return geos


def _hoof(p, feathered=True):
    g = lathe([(0, 0), (0.052, 0), (0.056, 0.008), (0.055, 0.022), (0.047, 0.053), (0.035, 0.075), (0, 0.08)],
              seg=42, rz=0.76, slot='gold')
    g.V[:, 0] += (1 - g.V[:, 1] / 0.08) * 0.029
    out = [g.xform(M(p))]
    for y, r in ((0.013, 0.056), (0.052, 0.049)):
        band = lathe([(r - 0.006, -0.004), (r, 0.0), (r - 0.003, 0.004), (r - 0.009, 0.0)],
                     seg=42, rz=0.76, closed_profile=True, slot='trim')
        out.append(band.xform(M((p[0] + (1 - y / 0.08) * 0.029, p[1] + y, p[2]))))
    prow = outline(sym([(0, 0.005, 1), (0.027, 0.014), (0.026, 0.045), (0.016, 0.066), (0, 0.082, 1)]))
    toe = Surface(lambda x, y: np.stack([0.068 - 0.50 * y - 5.7 * x * x, y, -x], axis=1))
    relief = spline([(-0.016, 0.034), (-0.012, 0.058), (0, 0.063), (0.015, 0.049), (0.01, 0.031)], False, 16)
    out.append(chased_plate(toe, prow, 0.013, [(relief, 0.0022, 0.0037)], bevel=0.0035,
                            step=0.0024, slot='trim').xform(M(p)))
    if feathered:
        for k, ang in enumerate((-150, -125)):
            for fg in feather(0.09 - 0.015 * k, 0.04, curl=0.15, slot='pale', barbs=False, tier='small'):
                out.append(fg.xform(M((p[0] - 0.03, p[1] + 0.08, p[2] + (k - 0.5) * 0.02), (0, 0, ang - 90))))
    return out


def _hock_medallion(p, side):
    # Armoured disc on the outer hinge, with a shallow spiral in its cast face.
    contour = outline([(-0.041, -0.017), (-0.029, -0.040), (0.003, -0.045), (0.034, -0.030),
                       (0.044, 0.007), (0.027, 0.034), (-0.005, 0.046), (-0.042, 0.028)])
    surface = Surface(lambda x, y: np.stack([x, y, 0.007 - 4.8 * x * x - 3.5 * y * y], axis=1))
    scroll = spiral(0, 0.002, 0.031, 0.0045, 1.43, start=0.25 * math.pi, sign=side)
    cover = chased_plate(surface, contour, 0.013, [(scroll, 0.0026, 0.0047)], bevel=0.0043, step=0.002)
    rim = plate_rim(surface, contour, 0.0074, 0.0021, 0.0019, 0.0121)
    trans = M((p[0], p[1], p[2] + side * 0.046), (0, 0 if side > 0 else 180, 17 * side))
    return [item.xform(trans) for item in (cover, rim)]


def parts():
    body = [_barrel()] + _barding() + _waist() + _human_back() + _peytral()
    # gold barding: flank plates on both sides and the domed rump disc
    flank = _flank()
    body += flank
    body += [g.copy().xform(np.diag([1.0, 1.0, -1.0, 1.0])) for g in flank]
    body += _rump()
    # belly lames
    for k, x in enumerate((-0.45, -0.25, -0.05)):
        r = float(barrel_r(x)) + 0.002
        band = lathe([(r, -0.034), (r + 0.008, -0.03), (r + 0.010, 0.0), (r + 0.008, 0.03), (r, 0.034)], seg=48, a0=math.radians(40), a1=math.radians(140), rz=0.86, slot='gold' if k % 2 else 'trim')
        body.append(band.xform(M((x, BODY_Y, 0.0), (0, 0, -90))))

    legs = []
    legs += _leg((0.26, 1.0, -0.13), FRONT_KNEE_L, 0.06, 0.045)
    legs += _leg(FRONT_KNEE_L, FRONT_HOOF_L, 0.042, 0.034)
    legs += _leg_plate(FRONT_KNEE_L, FRONT_HOOF_L, 0.042, 0.034, top_pad=0.03, bottom_pad=0.03, outside=1)
    legs += _hoof(FRONT_HOOF_L)
    legs += _spur(FRONT_KNEE_L, size=0.85)
    legs += _leg((0.24, 1.0, 0.13), FRONT_KNEE_R, 0.06, 0.045)
    legs += _leg(FRONT_KNEE_R, FRONT_HOOF_R, 0.042, 0.034)
    legs += _leg_plate(FRONT_KNEE_R, FRONT_HOOF_R, 0.042, 0.034, top_pad=0.03, bottom_pad=0.065, outside=-1)
    legs += _hoof((FRONT_HOOF_R[0], 0.0, FRONT_HOOF_R[2]))
    legs += _spur(FRONT_KNEE_R, size=0.85)
    for hip, hock in ((HIND_HIP_L, HIND_HOCK_L), (HIND_HIP_R, HIND_HOCK_R)):
        legs += _leg(hip, hock, 0.1, 0.05)
        side = 1 if hip[2] > 0 else -1
        legs += _leg_plate(hip, hock, 0.1, 0.05, cover=230, top_pad=0.07, bottom_pad=0.04, outside=-side)
        legs += _hock_medallion(hock, side)
        legs += _spur(hock, size=1.15)
        legs.append(ellipsoid(hip, (0.1, 0.11, 0.07), seg=24, rings=14, slot='inner'))

    tail = []
    plumes = [(0.60, -148, 0.0), (0.52, -134, -0.022), (0.50, -160, 0.022), (0.42, -124, 0.03),
              (0.40, -170, -0.03), (0.33, -116, -0.012), (0.31, -178, 0.012)]
    for k, (L, ang, z) in enumerate(plumes):
        for g in feather(L, 0.078 - 0.003 * k, curl=0.2, slot='pale' if k % 2 == 0 else 'gold', tier='small'):
            tail.append(g.xform(M((-0.90, 1.17 - k * 0.012, z), (0, 0, ang - 90))))
    tail.append(lathe([(0.0, -0.03), (0.04, -0.025), (0.045, 0.0), (0.035, 0.025), (0.0, 0.03)], seg=24, slot='trim').xform(M((-0.905, 1.17, 0.0), (0, 0, 90))))
    return {'corpo': body, 'pernas': legs, 'cauda': tail}
