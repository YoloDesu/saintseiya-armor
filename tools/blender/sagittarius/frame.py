"""Estrutura de objeto: the frame that gives the centaur its horse body in the object form
(like the "object frame" of the collectible figure), dressed in gold barding as in the anime's
totem: flank plates, a domed rump disc, leg plates with claw spurs and feathered hooves.
Built directly in the object pose's world coordinates (facing +x, ground at y=0). Leg joints
match the poses in src/app/cloths/sagittarius/model/sagittarius.model.ts."""
import math

import numpy as np

from armorkit.kit import (
    M, Surface, aim_matrix, ellipse, ellipsoid, gem_on, lathe, offset, orient, resample, ribbon, slab, spiral,
    spline, studs, tube,
)
from .common import bump, chased_plate, cylinder, interp, outline, plate_rim, sym
from .wings import feather

BODY_Y = 1.03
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
    xs = np.linspace(BARREL_X[0], BARREL_X[-1], 94)
    prof = [(r, x) for x, r in zip(xs, barrel_r(xs))]
    g = lathe(prof, seg=64, rz=0.86, slot='gold')
    return g.xform(M((0.0, BODY_Y, 0.0), (0, 0, -90)))


def flank_surface(lift=0.012):
    """Right flank (+z), seen from +z: sheet x runs toward the head, y upward."""
    def fn(u, v):
        r = barrel_r(u) + lift
        phi = v / 0.2
        return np.stack([u, BODY_Y + r * np.sin(phi), r * 0.86 * np.cos(phi)], axis=1)
    return Surface(fn)


def rump_surface(cx=-0.74, R=0.42, bulge=0.06):
    """Dome over the rump, seen from behind (-x): sheet x runs toward +z, y upward."""
    def fn(x, y):
        d = np.sqrt(np.maximum(R * R - x * x - y * y, 1e-6))
        return np.stack([cx - (d - (R - bulge)), BODY_Y + y, x], axis=1)
    return Surface(fn)


def _flank():
    surf = flank_surface()
    T = 0.007
    ctrl = [(-0.6, -0.02, 1), (-0.5, -0.09), (-0.3, -0.11), (-0.1, -0.105), (0.1, -0.11), (0.21, -0.07), (0.25, 0.02, 1),
            (0.2, 0.12), (0.05, 0.15), (-0.2, 0.155), (-0.45, 0.14), (-0.58, 0.08)]
    marks = [(spiral(0.09, 0.027, 0.061, 0.009, 1.4, start=math.pi, sign=1, n=112), 0.0048, 0.0060),
             (spiral(-0.42, 0.03, 0.061, 0.008, 1.41, start=0, sign=-1, n=105), 0.0046, 0.0064)]
    t = T + 0.007
    geos = [chased_plate(surf, outline(ctrl), t, marks, bevel=0.0050, step=0.0040),
            plate_rim(surf, outline(ctrl), 0.013, 0.0032, 0.003, t - 0.001, 'trim')]
    rib = [(-0.53, -0.028, 1), (-0.33, -0.054), (-0.1, -0.046), (0.09, -0.016), (0.224, 0.053, 1),
           (0.075, 0.019), (-0.109, -0.014), (-0.321, -0.022)]
    geos.append(chased_plate(surf, outline(rib), 0.012, [], bevel=0.0048, step=0.0045, lift=t - 0.003, slot='trim'))
    return geos


def _rump():
    surf = rump_surface()
    T = 0.008
    disc = ellipse(0.0, 0.0, 0.17, 0.165, n=72)
    geos = [surf.wrap(slab(disc, t=T, bevel=0.003, step=0.007, slot='gold'))]
    loop = orient(resample(disc, 0.004), True)
    for inset, w, slot in ((0.01, 0.0036, 'trim'), (0.02, 0.002, 'pale'), (0.11, 0.0034, 'trim')):
        geos.append(surf.wrap(ribbon(offset(loop, inset), w, w * 0.9, z0=T - 0.0006, closed=True, slot=slot)))
    geos.append(studs(surf, offset(loop, 0.034), every=0.04, z=T - 0.0005, r=0.0048, h=0.0038))
    for k in range(4):
        a = math.pi / 2 * k + math.pi / 4
        geos.append(surf.wrap(ribbon(spiral(0.085 * math.cos(a), 0.085 * math.sin(a), 0.032, 0.006, 1.3, start=a + math.pi, sign=1), 0.0032, 0.003, z0=T - 0.0006, taper=0.12, slot='trim')))
    geos += gem_on(surf, 0.0, 0.0, T - 0.0005, r=0.026, h=0.016, seg=8)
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
    geos = [chased_plate(surf, loop, t, [], bevel=0.0036, step=0.004, slot=slot),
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


def _leg(a, b, ra, rb, slot='dark'):
    a, b = np.array(a, float), np.array(b, float)
    pts = [a + (b - a) * t for t in np.linspace(0, 1, 12)]
    radii = np.interp(np.linspace(0, 1, 12), [0, 0.3, 1], [ra, ra * 1.08, rb])
    return [tube(pts, radii, sides=20, slot=slot), ellipsoid(tuple(b), (rb * 1.25,) * 3, seg=18, rings=12, slot='trim')]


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
            for fg in feather(0.09 - 0.015 * k, 0.04, curl=0.15, slot='pale', barbs=False):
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


def _bust():
    """Articulated mannequin core and faceplate belonging to the centaur display frame."""
    rings = [(0, 1.235), (0.137, 1.24), (0.141, 1.30), (0.113, 1.36), (0.115, 1.44),
             (0.141, 1.52), (0.168, 1.60), (0.166, 1.66), (0.097, 1.70), (0.055, 1.73),
             (0.046, 1.82), (0, 1.84)]
    geos = [lathe(rings, seg=56, rz=0.74, slot='dark').xform(M((0.3, 0, 0), (0, 90, 0)))]
    for y, r in ((1.389, 0.117), (1.436, 0.119), (1.487, 0.130), (1.727, 0.057), (1.768, 0.051)):
        collar = lathe([(r - 0.005, -0.013), (r + 0.006, -0.010), (r + 0.008, 0.005),
                        (r, 0.014), (r - 0.008, 0.01)], seg=48, closed_profile=True, rz=0.80, slot='trim')
        geos.append(collar.xform(M((0.3, y, 0), (0, 90, 0))))

    def face(x, y):
        z = 0.087 - 3.6 * x * x - 0.45 * (y + 0.022) ** 2
        z += bump(x, y, 0, -0.047, 0.018, 0.034, 0.020, 1.1)
        z += bump(abs(x), y, 0.036, -0.050, 0.03, 0.023, 0.008)
        z -= bump(abs(x), y, 0.031, -0.028, 0.025, 0.012, 0.009)
        z += bump(x, y, 0, -0.100, 0.033, 0.017, 0.006)
        return np.stack([x, y, z], axis=1)

    surf = Surface(face)
    ctrl = sym([(0, -0.122, 1), (0.033, -0.112), (0.059, -0.084), (0.074, -0.049),
                (0.073, -0.013), (0.063, 0.029), (0.035, 0.047), (0, 0.050)])
    surround = ellipsoid((0, -0.014, -0.011), (0.079, 0.106, 0.088), seg=40, rings=28, slot='dark')
    mask = [surround, surf.wrap(slab(outline(ctrl), t=0.008, bevel=0.0028, step=0.002, slot='gold'))]
    mask.append(plate_rim(surf, outline(ctrl), 0.006, 0.0016, 0.0014, 0.0074))
    for s in (-1, 1):
        path = spline([(0.011 * s, -0.034), (0.027 * s, -0.03), (0.044 * s, -0.027), (0.057 * s, -0.023)], False, 10)
        mask.append(surf.wrap(ribbon(path, 0.0035, 0.0013, z0=0.0076, step=0.002, taper=0.36, slot='dark')))
        path = spline([(0.014 * s, -0.022), (0.039 * s, -0.013), (0.060 * s, -0.015)], False, 10)
        mask.append(surf.wrap(ribbon(path, 0.003, 0.0026, z0=0.0074, step=0.002, taper=0.32, slot='trim')))
    lip = spline([(-0.024, -0.078), (0, -0.081), (0.024, -0.078)], False, 10)
    mask.append(surf.wrap(ribbon(lip, 0.0015, 0.0013, z0=0.0075, step=0.002, taper=0.3, slot='dark')))
    pose = M((0.3, 1.92, 0), (0, 90, 0)) @ M(r=(-12, 0, 0))
    geos.extend(g.xform(pose) for g in mask)
    return geos


def parts():
    body = [_barrel()]
    for x in (-0.66, 0.16):
        r = float(barrel_r(x))
        ring = lathe([(r + 0.012, -0.012), (r + 0.024, 0.0), (r + 0.012, 0.012), (r + 0.002, 0.0)], seg=56, closed_profile=True, rz=0.86, slot='trim')
        body.append(ring.xform(M((x, BODY_Y, 0.0), (0, 0, -90))))
    body.append(tube([(0.19, 1.09, 0), (0.25, 1.19, 0), (0.29, 1.27, 0), (0.3, 1.31, 0)],
                     [0.166, 0.151, 0.134, 0.124], sides=40, ellip=(0.85, 1), slot='gold'))
    # gold barding: flank plates on both sides and the domed rump disc
    flank = _flank()
    body += flank
    body += [g.copy().xform(np.diag([1.0, 1.0, -1.0, 1.0])) for g in flank]
    body += _rump()
    # belly lames
    for k, x in enumerate((-0.45, -0.25, -0.05)):
        r = float(barrel_r(x)) + 0.008
        band = lathe([(r, -0.03), (r + 0.006, -0.026), (r + 0.006, 0.026), (r, 0.03)], seg=40, a0=math.radians(35), a1=math.radians(145), rz=0.86, slot='gold' if k % 2 else 'trim')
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
        legs.append(ellipsoid(hip, (0.1, 0.11, 0.07), seg=24, rings=14, slot='dark'))

    tail = []
    for k, (L, ang) in enumerate([(0.55, -150), (0.46, -135), (0.38, -165), (0.3, -122)]):
        for g in feather(L, 0.07, curl=0.2, slot='pale' if k % 2 == 0 else 'gold'):
            tail.append(g.xform(M((-0.86, 1.1 - k * 0.02, (k - 1.5) * 0.018), (0, 0, ang - 90))))
    tail.append(lathe([(0.0, -0.03), (0.04, -0.025), (0.045, 0.0), (0.035, 0.025), (0.0, 0.03)], seg=24, slot='trim').xform(M((-0.86, 1.1, 0.0), (0, 0, 90))))
    return {'corpo': body, 'pernas': legs, 'cauda': tail, 'busto': _bust()}
