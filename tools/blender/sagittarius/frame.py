"""Estrutura de objeto: the frame that gives the centaur its horse body in the object form
(like the "object frame" of the collectible figure), dressed in gold barding as in the anime's
totem: shingled lames over a dark hollow core, flame guards on the flanks, a domed crupper with
the rump medallion, a segmented waist, and what the cloth's leg pieces leave open. The thigh guards
arm its forelegs and the greaves its hind legs; the frame completes each leg with the same shapes,
down to the boots. There is no mannequin inside: the empty armour shows dark through its gaps.
Built directly in the object pose's world coordinates (facing +x, ground at y=0). The stance (turn
and lean of the waist, leg joints) comes from src/app/cloths/sagittarius/model/stance.json, which the
site's poses read too."""
import json
import math
from pathlib import Path

import numpy as np

from armorkit.kit import Geo, M, Surface, aim_matrix, ellipse, ellipsoid, gem_on, lathe, spiral, spline, tube
from . import limbs
from .common import chased_plate, interp, natural, outline, plate_rim, plate_rivets, sym
from .perneira_hybrid import anklet, boot, plain_greave
from .wings import feather

STANCE = json.loads((Path(__file__).resolve().parents[3]
                     / 'src/app/cloths/sagittarius/model/stance.json').read_text(encoding='utf-8'))
WAIST = np.array(STANCE['waist'], float)
BODY_Y = STANCE['bodyY']  # axis of the horse's barrel
FORE_L, FORE_R, HIND_L, HIND_R = (STANCE['legs'][k] for k in ('foreL', 'foreR', 'hindL', 'hindR'))

# A short-coupled, slender horse: the body behind the archer is about as long as the archer's torso is
# tall, and a third as deep. The croup stays full up to the crupper dome, so the last lame meets the
# dome's rim.
BARREL_X = [-0.58, -0.565, -0.53, -0.46, -0.36, -0.25, -0.12, 0.0, 0.1, 0.22, 0.32, 0.37, 0.39]
BARREL_R = [0.0, 0.060, 0.116, 0.152, 0.159, 0.160, 0.157, 0.152, 0.154, 0.150, 0.120, 0.068, 0.0]
GIRTH = 0.15  # radius at which the flank's sheet is laid flat
CROUP = -0.42  # centre of the crupper's dome
# The plates that close the body in front and behind are drawn for a barrel of 0.2 m and scaled to it.
ENDS = GIRTH / 0.2


def _shrunk(geos, x):
    """Scales an end plate to the barrel about the point (x, axis of the barrel)."""
    F = M((x, BODY_Y, 0)) @ M(s=ENDS) @ M((-x, -BODY_Y, 0))
    return [g.xform(F) for g in geos]


def about_waist(turn, lean):
    """Turn round the spine, then lean back in the arrow's plane, about the waist (degrees). Same as
    aboutWaist in sagittarius.model.ts."""
    a, t = math.radians(STANCE['aimYaw']), math.radians(lean)
    n = np.array([math.sin(a), 0.0, math.cos(a)])
    K = np.array([[0, -n[2], n[1]], [n[2], 0, -n[0]], [-n[1], n[0], 0]])
    R = np.eye(4)
    R[:3, :3] = np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K
    return M(tuple(WAIST)) @ R @ M(r=(0, -turn, 0)) @ M(tuple(-WAIST))


def _raised(v, d, deg):
    """Turns `v` in the vertical plane of the level direction `d`, so that `d` itself would rise."""
    n, t = np.array([-d[2], 0, d[0]]), math.radians(deg)
    return v * math.cos(t) + np.cross(n, v) * math.sin(t) + n * (n @ v) * (1 - math.cos(t))


def _elbow(shoulder, wrist, pole, upper=0.31, fore=0.26):
    """Two-bone reach, as elbowFor in sagittarius.model.ts."""
    d = wrist - shoulder
    n = min(float(np.linalg.norm(d)), upper + fore - 1e-4)
    u = _unit(d)
    c = np.clip((upper ** 2 + n * n - fore ** 2) / (2 * upper * n), -1, 1)
    return shoulder + u * upper * c + _unit(pole - u * (pole @ u)) * upper * math.sqrt(1 - c * c)


def archer(S=STANCE):
    """The archer's joints, as sagittarius.model.ts solves them for the pieces the arms carry (the
    names are the same). stance_check.py fails if the two ever drift apart."""
    up = np.array([0.0, 1.0, 0.0])
    F = about_waist(S['twist'], S['lean']) @ M(tuple(WAIST), (0, 90, 0))  # the origin at the waist
    at = lambda *p: (F @ np.array([*p, 1.0]))[:3]
    chest = F[:3, 2]
    ahead, look = (np.array([math.cos(a), 0, -math.sin(a)]) for a in np.radians([S['aimYaw'], S['headYaw']]))
    aim = _raised(ahead, ahead, S['aimPitch'])
    head = at(0, 0.62, 0)
    helm = aim_matrix(head, head - _raised(up, look, 0.6 * S['aimPitch']), front=look)
    nock = head + chest * S['nock'][0] + up * S['nock'][1] - aim * S['nock'][2]
    # the fist holds the bow under the arrow, which rests on top of it
    grip = nock + aim * S['draw'] - _unit(up - aim * aim[1]) * S['arrowRest']
    left, right = at(0.21, 0.41, 0), at(-0.21, 0.41, 0)
    wrist_l, wrist_r = grip - 0.07 * _unit(grip - left), nock - 0.075 * aim + 0.02 * chest
    return {'head': head, 'aim': aim, 'nock': nock, 'grip': grip, 'frame': F, 'helm': helm,
            'shoulderL': left, 'elbowL': _elbow(left, wrist_l, np.array([-1, -0.6, 0])), 'wristL': wrist_l,
            'shoulderR': right, 'elbowR': _elbow(right, wrist_r, -aim), 'wristR': wrist_r}


def barrel_r(x):
    return interp(x, BARREL_X, BARREL_R)


def tuck(x):
    """How much the belly rises, as a share of the barrel's radius: drawn up toward the flank like a
    horse's, and below zero behind the forelegs, where the chest is deepest."""
    x = np.asarray(x, float)
    t = np.clip((-0.01 - x) / 0.34, 0.0, 1.0)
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
    vc = GIRTH * math.pi / 2  # sheet v of the spine
    vlo, vhi = -0.080, 2 * vc + 0.080
    edges = np.linspace(-0.475, 0.24, 6)
    for i, (x0, x1) in enumerate(zip(edges[:-1], edges[1:])):
        surf = flank_surface(lift=0.004 + 0.0034 * i)
        a, b = x0 - 0.018, x1 + 0.006
        ctrl = [(a, vlo + 0.028), ((a + b) / 2, vlo - 0.004, 1), (b, vlo + 0.028),
                (b - 0.004, vc - 0.10), (b + 0.022, vc, 1), (b - 0.004, vc + 0.10),
                (b, vhi - 0.028), ((a + b) / 2, vhi + 0.004, 1), (a, vhi - 0.028),
                (a - 0.002, vc + 0.10), (a + 0.022, vc, 1), (a - 0.002, vc - 0.10)]
        loop = outline(ctrl)
        T = 0.0085
        marks = []
        for sgn in (-1, 1):
            flame = spline([(b - 0.02, vc + sgn * 0.028), (b - 0.045, vc + sgn * 0.092),
                            ((a + b) / 2, vc + sgn * 0.188), (a + 0.035, vc + sgn * 0.248),
                            ((a + b) / 2 + 0.01, vc + sgn * 0.292)], False, 16)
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
    """What joins the horse to the archer, inside the belt and the skirt: a dark core that follows the
    spine as it leans back, and two gold lames where it leaves the barrel."""
    lean = about_waist(0, STANCE['lean'])
    path = WAIST + [(-0.11, -0.21, 0), (-0.05, -0.11, 0), (-0.01, -0.03, 0), (0, 0.03, 0), (0, 0.16, 0)]
    path[3:] = path[3:] @ lean[:3, :3].T + lean[:3, 3]
    geos = [_sleeve(path, [0.138, 0.110, 0.086, 0.080, 0.074], sides=28, ellip=(0.85, 1), slot='inner')]
    d = path[1] - path[0]
    F = aim_matrix(path[0], path[0] - d, front=(1, 0, 0))
    for r, y in ((0.146, 0.022), (0.130, 0.060)):
        band = lathe([(r - 0.006, -0.045), (r + 0.004, -0.042), (r + 0.011, -0.015)] + _lip(r - 0.006, r + 0.012, 0.030, 0.011),
                     seg=48, closed_profile=True, rz=0.86, slot='gold')
        rim = lathe([(r + 0.009, 0.008), (r + 0.0155, 0.0105), (r + 0.0155, 0.0155), (r + 0.009, 0.018)],
                    seg=48, closed_profile=True, rz=0.86, slot='trim')
        geos += [g.xform(F @ M((0, y, 0))) for g in (band, rim)]
    return geos


def _ring_lame(r, **arc):
    """One lame round a limb of radius r, its rolled edge up, with a bead (an open one if `arc` is given).
    Its inner wall flares 1.5 mm toward the foot: straight, the walls of overlapping lames would coincide."""
    if arc:
        arc = dict(ends=True, a0=math.radians(arc['a0']), a1=math.radians(arc['a1']))
    bead = {**arc, 'a0': arc['a0'] + 0.035, 'a1': arc['a1'] - 0.035} if arc else {}  # their ends share no plane
    band = lathe([(r - 0.0045, -0.022), (r + 0.004, -0.020), (r + 0.008, -0.006)] + _lip(r - 0.006, r + 0.008, 0.022, 0.009),
                 seg=48, closed_profile=True, slot='gold', **arc)
    rim = lathe([(r + 0.006, 0.004), (r + 0.0105, 0.006), (r + 0.0105, 0.010), (r + 0.006, 0.012)],
                seg=48, closed_profile=True, slot='trim', **bead)
    return [band, rim]


# where the arm core starts, as a share of the way from the shoulder to the elbow: inside the mouth of
# the deltoid cap, past the hooded pauldron, which a raised arm would otherwise pierce (docs 4.6.3)
ARM_FROM = 0.4


def _arms():
    """The archer's arms between the pieces they carry: a dark core from the shoulder to the wrist, and
    the gold lames that close the elbow, from the biceps band to the mouth of the bracer."""
    A, geos = archer(), []
    for s in 'LR':
        a, b, c = (A[k + s] for k in ('shoulder', 'elbow', 'wrist'))
        u, v = _unit(b - a), _unit(c - b)
        turn = [b - 0.05 * u * (1 - t) ** 2 + 0.05 * v * t ** 2 for t in np.linspace(0, 1, 9)]
        # it starts under the deltoid cap (ARM_FROM), clear of the breastplate's armhole
        path = np.array([a + (turn[0] - a) * t for t in np.linspace(ARM_FROM, 1, 12)[:-1]] + turn
                        + [turn[-1] + (c - turn[-1]) * t for t in np.linspace(0, 1, 9)[1:]])
        run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
        geos.append(tube(path, np.interp(run / run[-1], [0, 0.3, 0.54, 0.68, 1], [0.042, 0.044, 0.038, 0.038, 0.028]),
                         sides=24, slot='inner'))
        geos.append(ellipsoid(tuple(b), (0.047,) * 3, seg=24, rings=16, slot='gold'))
        # a folded arm leaves no room inside the bend: the lames stay open there, each a little wider
        # than the next, so that their cut ends share no plane
        F = aim_matrix(a, b, front=tuple(-v))
        for y, end in ((0.269, 125), (0.287, 121), (0.305, 117)):
            arc = dict(a0=-end, a1=end) if u @ v < 0.5 else {}
            geos += [g.xform(F @ M((0, -y, 0))) for g in _ring_lame(0.044, **arc)]
    return geos


def _gorget():
    """Closes the neck from the breastplate's collar to the helmet, which would float without it: gold
    lames, a bevor inside the cheek guards and a nape plate, round a dark and empty throat."""
    A = archer()
    F, H = A['frame'], A['helm']
    foot, jaw = (F @ (0, 0.430, 0, 1))[:3], (H @ (0, -0.100, 0, 1))[:3]
    front = _unit(F[:3, 2] + H[:3, 2])
    neck = aim_matrix(jaw, foot, front=tuple(front)) @ M(s=(1, 1, 1.26))
    L = float(np.linalg.norm(jaw - foot))
    # 18.5 mm apart: at 19 the foot of each ring would share its edge with the lip of the one below
    geos = [g.xform(neck @ M((0, -L + y, 0))) for y in (0.0225, 0.041, 0.0595) for g in _ring_lame(0.044)]
    throat = [(0, -0.190), (0.036, -0.188), (0.040, -0.150), (0.042, -0.110), (0.049, -0.075), (0.056, -0.035),
              (0.058, 0.005), (0.050, 0.042), (0.030, 0.066), (0, 0.074)]
    geos.append(lathe(throat, seg=40, rz=1.3, slot='inner').xform(H))
    ys, across, deep = [-0.130, -0.105, -0.080, -0.055, -0.030], [0.046, 0.049, 0.055, 0.065, 0.074], [0.060, 0.070, 0.083, 0.094, 0.100]
    R = 0.07

    def jaw_surface(lift=0.0):
        def fn(x, y):
            a, b = interp(y, ys, across) + lift, interp(y, ys, deep) + lift
            return np.stack([a * np.sin(x / R), y, b * np.cos(x / R)], axis=1)
        return Surface(fn)
    d = lambda deg: math.radians(deg) * R
    T = 0.0055
    bevor = sym([(0, -0.128), (d(60), -0.124), (d(118), -0.112, 1), (d(120), -0.060, 1), (d(84), -0.046),
                 (d(48), -0.056), (d(20), -0.060), (0, -0.050, 1)])
    surf = jaw_surface()
    geos += [g.xform(H) for g in (chased_plate(surf, outline(bevor), T, [], bevel=0.0022, step=0.0030, inner='inner'),
                                  plate_rim(surf, outline(bevor), 0.0055, 0.0022, 0.0020, T - 0.0006, 'trim'))]
    back = Surface(lambda x, y: jaw_surface(-0.0065).fn(x + math.pi * R, y))
    nape = sym([(0, -0.130), (d(40), -0.128), (d(74), -0.118, 1), (d(74), -0.058, 1), (d(40), -0.040), (0, -0.034)])
    geos += [g.xform(H) for g in (chased_plate(back, outline(nape), T, [], bevel=0.0022, step=0.0030, inner='inner'),
                                  plate_rim(back, outline(nape), 0.0055, 0.0020, 0.0018, T - 0.0006, 'trim'))]
    return geos


def flank_surface(lift=0.034):
    """Right flank (+z), seen from +z: sheet x runs toward the head, y upward."""
    def fn(u, v):
        r = barrel_r(u) + lift
        phi = v / GIRTH
        s = np.sin(phi)
        return np.stack([u, BODY_Y + r * np.where(s < 0, s * (1 - tuck(u)), s), r * 0.86 * np.cos(phi)], axis=1)
    return Surface(fn)


def _flank():
    """Flame-shaped guard on the lower flank, sweeping back from the forelegs."""
    surf = flank_surface(lift=0.034)  # rides over every barding lame
    ctrl = [(0.19, -0.010, 1), (0.13, -0.068), (0.02, -0.100), (-0.10, -0.108), (-0.22, -0.090),
            (-0.32, -0.048, 1), (-0.24, -0.046), (-0.28, -0.014, 1), (-0.18, -0.025), (-0.15, 0.006, 1),
            (-0.07, -0.009), (0.04, 0.006), (0.14, 0.011)]
    loop = outline(ctrl)
    marks = [(spiral(0.065, -0.047, 0.036, 0.0055, 1.35, start=math.pi * 0.9, sign=1, n=110), 0.0036, 0.0050),
             (spline([(0.02, -0.088), (-0.08, -0.092), (-0.18, -0.076), (-0.265, -0.050)], False, 18), 0.0032, 0.0046),
             (spline([(-0.01, -0.021), (-0.08, -0.032), (-0.15, -0.021)], False, 12), 0.0028, 0.0040)]
    t = 0.011
    geos = [chased_plate(surf, loop, t, marks, bevel=0.0042, step=0.0032, inner='inner', panel=0.028),
            plate_rim(surf, loop, 0.0095, 0.0028, 0.0027, t - 0.0008, 'trim'),
            plate_rivets(surf, loop, 0.019, 0.055, t - 0.001, r=0.0034, slot='trim')]
    boss = gem_on(surf, 0.065, -0.047, t - 0.002, r=0.011, h=0.008)
    geos += boss
    return geos


def crupper_surface(lift=0.0, cx=CROUP, R=0.224):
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
    return _shrunk(geos, CROUP)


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
    return _shrunk(geos, 0.404)  # the front of its dome stays where the barrel ends


def _unit(q):
    return q / np.linalg.norm(q)


# The legs wear the cloth's own leg pieces, as large beside the archer's plates as the wearer has them
# (FIT in sagittarius.model.ts): how much wider than modelled the thigh guard, and the greave and boot.
GUARD, GREAVE = 1.29, 1.38


def _stretched(a, b, length, across, front=(1, 0, 0)):
    """A piece modelled `length` long down its -y, laid from a to b and widened by `across`."""
    return aim_matrix(a, b, front=front) @ np.diag([across, float(np.linalg.norm(b - a)) / length, across, 1.0])


def _shank(knee, ankle, tilt):
    """Lower foreleg: the greave over a dark core, and the boot with its anklet, which takes half the turn."""
    lean = math.degrees(math.atan2(ankle[0] - knee[0], knee[1] - ankle[1]))  # of the greave, from upright
    F = _stretched(knee, ankle, 0.42, GREAVE)
    turn = lambda deg: M(tuple(ankle)) @ M(r=(0, 0, deg)) @ M(r=(0, 90, 0)) @ M(s=GREAVE)
    geos = [tube([knee + (ankle - knee) * t for t in np.linspace(0.32, 0.97, 12)], np.linspace(0.056, 0.050, 12), sides=24, slot='inner')]
    geos += [g.xform(F) for g in plain_greave()]
    geos += [g.xform(turn(tilt)) for g in boot(wing=False)]
    return geos + [g.xform(turn((tilt + lean) / 2)) for g in anklet()]


def _muscle(path, ra, rb, swell=1.0):
    """What a leg shows above its guard: one smooth gold form along `path`, round where it leaves the body,
    `swell` times fuller just below, and narrowing from ra to rb inside the guard."""
    t = np.linspace(0, 1, 40)
    full = natural([0, 0.25, 0.6, 1], [[ra * (0.5 + 0.5 * swell)], [ra * swell], [(ra + rb) / 2], [rb]])(t)[:, 0]
    cap = np.sqrt(np.clip(1 - (1 - np.minimum(t / 0.22, 1)) ** 2, 0.0004, 1))
    line = natural(np.linspace(0, 1, len(path)), [tuple(p) for p in path])
    return tube(line(t), full * cap, sides=48, slot='gold')


def _hind_thigh(hip, stifle, ankle):
    """The hind thigh: a gold muscle from the croup into a guard like the forelegs', whose kneecap stands
    halfway between the thigh and the greave that folds back from it, in against the hinge."""
    axis = stifle - hip
    F = _stretched(hip, stifle, 0.432, GUARD)
    muscle = _muscle([hip - 0.12 * axis, hip + 0.66 * axis], 0.092, 0.071, swell=1.18)
    along, shank = _unit(axis), _unit(ankle - stifle)
    K = aim_matrix(stifle, stifle + _unit(along + shank), front=(1, 0, 0)) @ np.diag([GUARD, GUARD, GUARD, 1.0])
    tuck = M((0, 0, -STANCE['kneeTuck'] * float(np.linalg.norm(np.cross(along, shank)))))
    axle = K @ M(tuple(-v for v in limbs.KNEE))
    return ([muscle] + [g.xform(F) for g in limbs._thigh_plates()] + [g.xform(axle) for g in limbs.hinge()]
            + [g.xform(K @ tuck) for g in limbs.knee()])


def parts():
    body = [_barrel()] + _barding() + _waist() + _peytral() + _arms() + _gorget()
    # gold barding: flank plates on both sides and the domed rump disc
    flank = _flank()
    body += flank
    body += [g.copy().xform(np.diag([1.0, 1.0, -1.0, 1.0])) for g in flank]
    body += _rump()
    # belly lames
    for k, x in enumerate((-0.23, -0.115, 0.0)):
        r = float(barrel_r(x)) + 0.002
        band = lathe([(r - 0.003, -0.032), (r, -0.034), (r + 0.008, -0.03), (r + 0.010, 0.0), (r + 0.008, 0.03), (r, 0.034), (r - 0.003, 0.032)],
                     seg=48, a0=math.radians(40), a1=math.radians(140), closed_profile=True, ends=True, rz=0.86, slot='gold' if k % 2 else 'trim')
        body.append(_tucked(band.xform(M((x, BODY_Y, 0.0), (0, 0, -90)))))

    legs = []
    for leg in (FORE_L, FORE_R):
        elbow, knee, ankle = (np.array(leg[k], float) for k in ('elbow', 'knee', 'ankle'))
        tilt = leg.get('footTilt', 0)
        # it leaves the barrel's shoulder and turns into the guard
        legs.append(_muscle([(0.20, BODY_Y - 0.02, 0.4 * elbow[2]), 0.55 * elbow + 0.45 * np.array([0.20, BODY_Y - 0.06, 0.66 * elbow[2]]),
                             elbow + (knee - elbow) * 0.25, elbow + (knee - elbow) * 0.62], 0.080, 0.071, swell=1.04))
        legs += _shank(knee, ankle, tilt)
    for leg in (HIND_L, HIND_R):
        hip, stifle = np.array(leg['hip'], float), np.array(leg['stifle'], float)
        legs += _hind_thigh(hip, stifle, np.array(leg['ankle'], float))

    tail = []
    plumes = [(0.52, -148, 0.0), (0.45, -134, -0.022), (0.43, -160, 0.022), (0.36, -124, 0.03),
              (0.34, -170, -0.03), (0.28, -116, -0.012), (0.26, -178, 0.012)]
    for k, (L, ang, z) in enumerate(plumes):
        for g in feather(L, 0.078 - 0.003 * k, curl=0.2, slot='pale' if k % 2 == 0 else 'gold', tier='small'):
            tail.append(g.xform(M((-0.56, BODY_Y + 0.105 - k * 0.012, z), (0, 0, ang - 90))))
    tail.append(lathe([(0.0, -0.03), (0.04, -0.025), (0.045, 0.0), (0.035, 0.025), (0.0, 0.03)], seg=24, slot='trim').xform(M((-0.565, BODY_Y + 0.105, 0.0), (0, 0, 90))))
    return {'corpo': body, 'pernas': legs, 'cauda': tail}
