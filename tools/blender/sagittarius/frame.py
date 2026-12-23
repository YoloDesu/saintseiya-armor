"""Estrutura de objeto: the frame that gives the centaur its horse body in the object form
(like the "object frame" of the collectible figure), dressed in gold barding as in the anime's
totem: shingled lames over a dark hollow core, flame guards on the flanks, a domed crupper with
the rump medallion, a segmented waist, the archer's back plate, leg plates with claw spurs and
feathered hooves. There is no mannequin inside: the empty armour shows dark through its gaps.
Built directly in the object pose's world coordinates (facing +x, ground at y=0). The stance (turn
and lean of the waist, leg joints) comes from src/app/cloths/sagittarius/model/stance.json, which the
site's poses read too."""
import json
import math
from pathlib import Path

import numpy as np

from armorkit.kit import (
    Geo, M, Surface, aim_matrix, ellipse, ellipsoid, gem_on, lathe, offset, orient, resample, ribbon, slab, spiral,
    spline, studs, tube,
)
from .common import chased_plate, cylinder, interp, outline, plate_rim, plate_rivets, sym
from .wings import feather

BODY_Y = 1.03
STANCE = json.loads((Path(__file__).resolve().parents[3]
                     / 'src/app/cloths/sagittarius/model/stance.json').read_text(encoding='utf-8'))
WAIST = np.array(STANCE['waist'], float)
FORE_L, FORE_R, HIND_L, HIND_R = (STANCE['legs'][k] for k in ('foreL', 'foreR', 'hindL', 'hindR'))

# The croup stays full up to the crupper dome, so the last lame meets the dome's rim.
BARREL_X = [-0.90, -0.885, -0.85, -0.78, -0.68, -0.5, -0.28, -0.08, 0.1, 0.22, 0.32, 0.37, 0.39]
BARREL_R = [0.0, 0.08, 0.155, 0.202, 0.212, 0.215, 0.21, 0.2, 0.205, 0.2, 0.16, 0.09, 0.0]


def about_waist(turn, lean):
    """Turn round the spine, then lean back in the arrow's plane, about the waist (degrees). Same as
    aboutWaist in sagittarius.model.ts."""
    a, t = math.radians(STANCE['aimYaw']), math.radians(lean)
    n = np.array([math.sin(a), 0.0, math.cos(a)])
    K = np.array([[0, -n[2], n[1]], [n[2], 0, -n[0]], [-n[1], n[0], 0]])
    R = np.eye(4)
    R[:3, :3] = np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K
    return M(tuple(WAIST)) @ R @ M(r=(0, -turn, 0)) @ M(tuple(-WAIST))


def barrel_r(x):
    return interp(x, BARREL_X, BARREL_R)


def tuck(x):
    """How much the belly rises, as a share of the barrel's radius: drawn up toward the flank like a
    horse's, and below zero at the girth, where the chest is deepest and the strap has to lie."""
    x = np.asarray(x, float)
    t = np.clip((-0.08 - x) / 0.58, 0.0, 1.0)
    return 0.20 * t * t * (3 - 2 * t) - 0.12 * np.exp(-((x - 0.09) / 0.17) ** 2)


def _tucked(g):
    """Draws a part built round the barrel's axis up along the belly line."""
    y = g.V[:, 1] - BODY_Y
    g.V[:, 1] = BODY_Y + np.where(y < 0, y * (1 - tuck(g.V[:, 0])), y)
    return g


def _barrel():
    """Hollow-looking core: dark inner metal seen only between the lames and under the belly."""
    xs = np.linspace(BARREL_X[0], BARREL_X[-1], 44)
    prof = [(r * 0.97, x) for x, r in zip(xs, barrel_r(xs))]
    g = lathe(prof, seg=36, rz=0.86, slot='inner')
    return _tucked(g.xform(M((0.0, BODY_Y, 0.0), (0, 0, -90))))


def _barding():
    """Shingled lames over the barrel, from the croup forward. Each front lame rides over the one
    behind it; they wrap the back and both flanks and leave the belly open."""
    geos = []
    vc = 0.2 * math.pi / 2  # sheet v of the spine
    vlo, vhi = -0.105, 2 * vc + 0.105
    edges = np.linspace(-0.795, 0.24, 8)
    for i, (x0, x1) in enumerate(zip(edges[:-1], edges[1:])):
        surf = flank_surface(lift=0.004 + 0.0034 * i)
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


def _sleeve(path, radii, wall=0.004, **kw):
    """Open-ended tube with a wall: dark inside and out, solid at the rims, never a flat cap."""
    out, inn = (tube(path, [r - w for r in radii], caps=False, **kw) for w in (0.0, wall))
    n = len(out.V)
    sides = n // len(path)
    rims = []
    for ring, flip in ((0, False), (n - sides, True)):
        for j in range(sides):
            a, b = ring + j, ring + (j + 1) % sides
            quad = (a, b, n + b, n + a)
            rims.append(quad if flip else quad[::-1])
    F = [tuple(f) for f in out.F] + [tuple(n + i for i in reversed(f)) for f in inn.F] + rims
    return Geo(np.vstack([out.V, inn.V]), F, kw.get('slot', 'gold'))


def _lip(inner, outer, top, height):
    """Rolled upper edge of a lame, as profile points from its outer face over to the inner one. A
    flat edge is a ring of one single normal: it mirrors the light above all at once and glares."""
    c, w = (inner + outer) / 2, (outer - inner) / 2
    return [(c + w * math.cos(a), top - height + height * math.sin(a)) for a in np.linspace(0, math.pi, 9)]


def _waist():
    """Segmented waist joining the horse to the human torso: a dark core and gold lames that follow
    the spine as it leans back, the upper ones open in front, behind the chest's abdomen plate."""
    lean = about_waist(0, STANCE['lean'])
    path = np.array([(0.19, 1.09, 0), (0.25, 1.19, 0), (0.29, 1.27, 0), (0.3, 1.33, 0), (0.3, 1.46, 0)])
    path[3:] = path[3:] @ lean[:3, :3].T + lean[:3, 3]
    radii = [0.166, 0.151, 0.134, 0.124, 0.118]
    core = [0.154, 0.140, 0.108, 0.084, 0.076]  # slim above, clear of the abdomen plate
    geos = [_sleeve(path, core, sides=28, ellip=(0.85, 1), slot='inner')]
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    chest = about_waist(STANCE['twist'], STANCE['lean'])[:3, :3] @ np.array([1.0, 0, 0])
    for t, back in ((0.16, False), (0.38, False), (0.6, False), (0.76, True), (0.9, True)):
        d = t * L[-1]
        c = np.array([np.interp(d, L, path[:, j]) for j in range(3)])
        r = float(np.interp(d, L, radii)) * 0.98
        k = min(len(path) - 1, max(1, int(np.searchsorted(L, d))))
        F = aim_matrix(c, c - (path[k] - path[k - 1]), front=tuple(chest) if back else (1, 0, 0))
        # the bead stops short of the band, or their end caps would share a plane
        arc, bead = (dict(a0=math.radians(180 - h), a1=math.radians(180 + h), ends=True) if back else {} for h in (102, 100))
        low = 1.0 if back else 1.5  # the lower lames reach under one another
        band = lathe([(r - 0.006, -0.03 * low), (r + 0.004, -0.028 * low), (r + 0.011, -0.010 * low)]
                     + _lip(r - 0.006, r + 0.012, 0.030, 0.011), seg=48, closed_profile=True, rz=0.88, slot='gold', **arc)
        rim = lathe([(r + 0.009, 0.008), (r + 0.0155, 0.0105), (r + 0.0155, 0.0155), (r + 0.009, 0.018)],
                    seg=48, closed_profile=True, rz=0.88, slot='trim', **bead)
        geos += [band.xform(F), rim.xform(F)]
    # the hip ring the skirt hangs from, turned with the hips
    F = about_waist(STANCE['hipTwist'], 0) @ M(tuple(WAIST), (0, 90, 0))
    ring = lathe([(0.157, -0.070), (0.165, -0.069), (0.170, -0.060)] + _lip(0.157, 0.171, -0.018, 0.009),
                 seg=72, closed_profile=True, rz=0.70, slot='gold')
    beads = [lathe([(0.168, y - 0.0045), (0.1735, y - 0.0025), (0.1735, y + 0.0025), (0.168, y + 0.0045)],
                   seg=72, closed_profile=True, rz=0.70, slot='trim') for y in (-0.060, -0.033)]
    return geos + [g.xform(F) for g in [ring] + beads]


def _human_back():
    """The object frame closes the archer's torso with a cast back plate under the wing roots,
    turned and leaned on the waist with the chest."""
    from .torso import back, back_sockets
    F = about_waist(STANCE['twist'], STANCE['lean']) @ M((WAIST[0], WAIST[1] + 0.26, WAIST[2]), (0, 90, 0))
    return [g.xform(F) for g in back() + back_sockets()]


def flank_surface(lift=0.034):
    """Right flank (+z), seen from +z: sheet x runs toward the head, y upward."""
    def fn(u, v):
        r = barrel_r(u) + lift
        phi = v / 0.2
        s = np.sin(phi)
        return np.stack([u, BODY_Y + r * np.where(s < 0, s * (1 - tuck(u)), s), r * 0.86 * np.cos(phi)], axis=1)
    return Surface(fn)


def _flank():
    """Flame-shaped guard on the lower flank, below the saddle, sweeping back from the girth."""
    surf = flank_surface(lift=0.034)  # rides over every barding lame
    ctrl = [(0.20, -0.012, 1), (0.13, -0.088), (-0.02, -0.132), (-0.22, -0.142), (-0.42, -0.118),
            (-0.56, -0.062, 1), (-0.45, -0.060), (-0.50, -0.020, 1), (-0.36, -0.034), (-0.30, 0.004, 1),
            (-0.16, -0.014), (0.02, 0.006), (0.14, 0.012)]
    loop = outline(ctrl)
    marks = [(spiral(0.06, -0.064, 0.048, 0.007, 1.35, start=math.pi * 0.9, sign=1, n=110), 0.0042, 0.0058),
             (spline([(0.0, -0.118), (-0.18, -0.122), (-0.36, -0.098), (-0.49, -0.064)], False, 18), 0.0036, 0.0052),
             (spline([(-0.03, -0.030), (-0.17, -0.044), (-0.29, -0.030)], False, 12), 0.0030, 0.0044)]
    t = 0.011
    geos = [chased_plate(surf, loop, t, marks, bevel=0.0042, step=0.0032, inner='inner', panel=0.028),
            plate_rim(surf, loop, 0.0095, 0.0028, 0.0027, t - 0.0008, 'trim'),
            plate_rivets(surf, loop, 0.019, 0.055, t - 0.001, r=0.0034, slot='trim')]
    boss = gem_on(surf, 0.06, -0.064, t - 0.002, r=0.014, h=0.010)
    geos += boss
    return geos


def crupper_surface(lift=0.0, cx=-0.700, R=0.224):
    """Dome over the hindquarters (seen from behind): sheet x runs toward +z, y upward. Squashed
    across like the barrel, so its rim meets the last lame of the barding."""
    def fn(x, y):
        d = np.sqrt(np.maximum((R + lift) ** 2 - x * x - y * y, 1e-6))
        return np.stack([cx - d, BODY_Y + np.where(y < 0, y * (1 - tuck(cx)), y), 0.88 * x], axis=1)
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
        # a crease-free swell: a sharp-edged one folds the thick plate over itself at its foot
        q = np.clip(((x - d(84 * outside)) / (R * 1.25)) ** 2 + ((y - (y0 - span * 0.39)) / (span * 0.72)) ** 2, 0, 1)
        swell = 0.019 * (1 - q) ** 3
        p[:, 0] += np.sin(x / R) * swell
        p[:, 2] += np.cos(x / R) * swell
        return p

    shield = Surface(shield_surface)
    geos.append(chased_plate(shield, wing, 0.015, [(vein, 0.0032, 0.0055)], bevel=0.0042,
                             step=0.0032, lift=t - 0.007, slot='gold'))
    geos.append(plate_rim(shield, wing, 0.0076, 0.0022, 0.0022, t + 0.006, 'trim'))
    F = aim_matrix(a, b, front=(1, 0, 0))
    return [g.xform(F) for g in geos]


def _leg(a, b, ra, rb, slot='inner', ball=1.25, swell=1.08):
    """Leg core: dark inner tube wrapped in segmented gold lames (seen behind the leg plates)
    and a jointed ball at the lower end, `ball` times the leg's radius there. `swell` rounds the
    muscle out; a leg under a plate keeps it at 1, or its lames would press through the plate."""
    a, b = np.array(a, float), np.array(b, float)
    pts = [a + (b - a) * t for t in np.linspace(0, 1, 24)]
    bulge = lambda t: np.interp(t, [0, 0.3, 1], [ra, (ra + 0.3 * (rb - ra)) * swell, rb])
    radii = bulge(np.linspace(0, 1, 24))
    geos = [tube(pts, radii, sides=24, slot=slot), ellipsoid(tuple(b), (rb * ball,) * 3, seg=24, rings=16, slot='trim')]
    F = aim_matrix(a, b, front=(1, 0, 0))
    L = float(np.linalg.norm(b - a))
    for t in np.linspace(0.16, 0.84, 5):
        r = float(bulge(t))
        band = lathe([(r - 0.006, -0.022), (r + 0.004, -0.020), (r + 0.008, -0.006)] + _lip(r - 0.006, r + 0.008, 0.022, 0.009),
                     seg=48, closed_profile=True, slot='gold')
        rim = lathe([(r + 0.006, 0.004), (r + 0.0105, 0.006), (r + 0.0105, 0.010), (r + 0.006, 0.012)],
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


def _raised_hoof(fetlock, tilt):
    """Hoof hanging from a lifted leg: folded back about the fetlock, the sole turned to the rear."""
    F = M(tuple(fetlock)) @ M(r=(0, 0, tilt)) @ M((0, -0.08, 0))
    return [g.xform(F) for g in _hoof((0.0, 0.0, 0.0))]


def _haunch(hip, stifle):
    """Cast guard over the thigh of the right hind leg, a swollen drop from the croup to the stifle."""
    hip, stifle = np.asarray(hip, float), np.asarray(stifle, float)
    d = stifle - hip
    c = hip + d * 0.40
    # the top and rear edges come down onto the barrel, the point runs out under the gaskin plate
    surf = Surface(lambda x, y: np.stack([x, y, 0.060 - np.where(x < 0, 2.2, 1.2) * x * x
                                          - np.where(y > 0, 3.2, 2.7) * y * y], axis=1))
    loop = outline([(-0.178, 0.016), (-0.128, 0.104), (0.006, 0.130), (0.128, 0.084), (0.222, 0.0, 1),
                    (0.128, -0.078), (-0.004, -0.114), (-0.130, -0.082)])
    T = 0.011
    geos = [chased_plate(surf, loop, T, [], bevel=0.0040, step=0.0034, inner='inner'),
            plate_rim(surf, loop, 0.0085, 0.0028, 0.0026, T - 0.0008, 'trim'),
            plate_rivets(surf, loop, 0.0185, 0.055, T - 0.001, r=0.0032, slot='trim')]
    # second casting: a flame that licks back from the stifle over the croup
    flame = outline([(0.176, -0.001, 1), (0.096, 0.046), (-0.006, 0.092), (-0.112, 0.074, 1), (-0.064, 0.040),
                     (-0.142, 0.010, 1), (-0.070, -0.012), (-0.112, -0.052, 1), (-0.018, -0.066), (0.090, -0.044)])
    veins = [(spline([(0.140, 0.002), (0.056, 0.034), (-0.028, 0.060), (-0.090, 0.066)], False, 18), 0.0034, 0.0050),
             (spline([(0.128, -0.006), (0.036, 0.004), (-0.050, 0.012), (-0.116, 0.010)], False, 18), 0.0034, 0.0050),
             (spline([(0.110, -0.016), (0.030, -0.034), (-0.040, -0.044), (-0.090, -0.047)], False, 18), 0.0034, 0.0050)]
    geos += [chased_plate(surf, flame, 0.0125, veins, bevel=0.0040, step=0.0030, lift=T - 0.003),
             plate_rim(surf, flame, 0.0070, 0.0020, 0.0020, T + 0.0088, 'trim')]
    F = M((c[0], c[1], c[2] + 0.050), (0, 0, math.degrees(math.atan2(d[1], d[0]))))
    return [g.xform(F) for g in geos]


def _unit(q):
    return q / np.linalg.norm(q)


def _stifle_cop(hip, stifle, hock):
    """Fluted cop over the front of the right stifle, the match of the shells on the fore knees. It
    runs under the point of the haunch guard and into the mouth of the gaskin plate, which without
    it opens like a funnel round a bare joint."""
    hip, stifle, hock = (np.asarray(p, float) for p in (hip, stifle, hock))
    front = _unit((_unit(stifle - hip) - _unit(hock - stifle)) * (1, 1, 0))  # where the joint points
    R = 0.08
    surf = Surface(lambda u, v: np.stack([0.084 * np.cos(v / R) * np.cos(u / R), 0.086 * np.sin(v / R),
                                          -0.054 * np.cos(v / R) * np.sin(u / R)], axis=1))
    half = [(0.034, 0.064), (0.074, 0.041), (0.089, 0.006), (0.068, -0.024), (0.030, -0.040)]
    loop = outline([(0.0, 0.092, 1)] + half + [(0.0, -0.044)] + [(-u, v) for u, v in half[::-1]])
    flutes = [(spline([(k * 0.0055, -0.028), (k * 0.013, 0.006), (k * 0.0235, 0.068 - 0.0125 * abs(k) ** 1.5)], False, 14), 0.0030, 0.0036)
              for k in (-2, -1, 0, 1, 2)]
    T = 0.009
    geos = [chased_plate(surf, loop, T, flutes, bevel=0.0036, step=0.0030, inner='inner'),
            plate_rim(surf, loop, 0.0080, 0.0024, 0.0022, T - 0.0006, 'trim')]
    F = np.eye(4)
    F[:3, 0], F[:3, 1], F[:3, 2] = front, np.cross((0, 0, 1), front), (0, 0, 1)
    F[:3, 3] = stifle + 0.02 * F[:3, 1] - (0, 0, 0.014)
    return [g.xform(F) for g in geos]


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
        band = lathe([(r - 0.003, -0.032), (r, -0.034), (r + 0.008, -0.03), (r + 0.010, 0.0), (r + 0.008, 0.03), (r, 0.034), (r - 0.003, 0.032)],
                     seg=48, a0=math.radians(40), a1=math.radians(140), closed_profile=True, ends=True, rz=0.86, slot='gold' if k % 2 else 'trim')
        body.append(_tucked(band.xform(M((x, BODY_Y, 0.0), (0, 0, -90)))))

    legs = []
    for leg, outside in ((FORE_L, 1), (FORE_R, -1)):
        lifted = 'hoofTilt' in leg
        legs += _leg(leg['elbow'], leg['knee'], 0.06, 0.045)
        legs += _leg(leg['knee'], leg['hoof'], 0.042, 0.034, swell=1.0)
        legs += _leg_plate(leg['knee'], leg['hoof'], 0.042, 0.034, top_pad=0.03,
                           bottom_pad=0.03 if lifted else 0.065, outside=outside)
        if lifted:
            legs += _raised_hoof(leg['hoof'], leg['hoofTilt'])
        else:
            legs += _hoof((leg['hoof'][0], 0.0, leg['hoof'][2]))
        legs += _spur(leg['knee'], size=0.85)
    # hind legs jointed like a horse's: the stifle forward under the flank, the hock pointing back
    mirror = np.diag([1.0, 1.0, -1.0, 1.0])
    for leg in (HIND_L, HIND_R):
        hip, stifle, hock = leg['hip'], leg['stifle'], leg['hock']
        side = 1 if hip[2] > 0 else -1
        legs.append(ellipsoid(hip, (0.115, 0.12, 0.07), seg=24, rings=14, slot='inner'))
        legs += _leg(hip, stifle, 0.086, 0.060, ball=0.72)
        # the core starts inside the mouth of the gaskin plate, clear of the cop
        start = np.add(stifle, 0.035 * _unit(np.subtract(hock, stifle)))
        legs += _leg(start, hock, 0.062, 0.047, swell=1.0)
        legs += _leg_plate(stifle, hock, 0.074, 0.048, cover=230, top_pad=-0.040, bottom_pad=0.045, outside=-side)
        near = [(p[0], p[1], abs(p[2])) for p in (hip, stifle, hock)]
        guards = _haunch(*near[:2]) + _stifle_cop(*near)
        legs += guards if side > 0 else [g.xform(mirror) for g in guards]
        legs += _hock_medallion(hock, side)
        legs += _spur(hock, size=1.0)

    tail = []
    plumes = [(0.60, -148, 0.0), (0.52, -134, -0.022), (0.50, -160, 0.022), (0.42, -124, 0.03),
              (0.40, -170, -0.03), (0.33, -116, -0.012), (0.31, -178, 0.012)]
    for k, (L, ang, z) in enumerate(plumes):
        for g in feather(L, 0.078 - 0.003 * k, curl=0.2, slot='pale' if k % 2 == 0 else 'gold', tier='small'):
            tail.append(g.xform(M((-0.90, 1.17 - k * 0.012, z), (0, 0, ang - 90))))
    tail.append(lathe([(0.0, -0.03), (0.04, -0.025), (0.045, 0.0), (0.035, 0.025), (0.0, 0.03)], seg=24, slot='trim').xform(M((-0.905, 1.17, 0.0), (0, 0, 90))))
    return {'corpo': body, 'pernas': legs, 'cauda': tail}
