"""The classic Sagittarius Gold Cloth: the original anime design, as on the life-size statue and
the game model used as references. The helmet and the pauldron with its lames live here; the
other pieces are in torso.py, limbs.py and wings.py."""
import math
import numpy as np

from armorkit import kit
from armorkit.kit import M, Surface, aim_matrix, lathe, ribbon, slab, spiral, spline
from .common import bump, chased_plate, cylinder, interp_c1, natural, outline, plate_rim, plate_rivets, sym
from .head import _relief, head_surface
from .chasing import leaf
from .wings import _pad_surface, _rings


# ---------------------------------------------------------------- helmet: the game model's open mask

# The mask sits on the front of the head as CLOTH_helmet of the game model does (Armaduras_Classicas,
# measured with tools/blender/qa_reference.py): sheet x is 0.1 x the angle around the head from the
# nose, y the height above the head's centre. RN is the least-squares fit of its distance from the head
# axis, in widths of the head's equator ellipse (RX, RZ of head.py): upright and 3% proud over the
# brow, standing off toward the back of the cheeks and the horns, tucked in at the jaw.
RN = ((1.035, -0.039, 0.054), (-1.534, 1.070, -0.236), (-23.80, 14.51, -2.986))


def mask_surface(grow=0.0):
    from .head import RX, RZ

    def fn(x, y):
        phi = x / 0.1
        a2 = (np.abs(x) * 10) ** 2
        rn = sum(RN[i][j] * y ** i * a2 ** j for i in range(3) for j in range(3))
        s, c = np.sin(phi), np.cos(phi)
        rho = rn / np.sqrt((s / RX) ** 2 + (c / RZ) ** 2) + grow
        return np.stack([rho * s, y, rho * c], axis=1)
    return Surface(fn)


# Half outline of the mask (sheet units, bottom centre to top centre), traced from the game model: a
# V between the eyes, the brow band with a low peak over each eye, the cheek guard down to a jaw lobe
# under the eye, the back edge, the horn standing over the temple and the notch in front of it.
MASK = [
    (0.000, -0.081, 1),
    (0.016, -0.069), (0.031, -0.058), (0.045, -0.048),
    (0.058, -0.041, 1),
    (0.075, -0.051), (0.092, -0.064, 1),
    (0.084, -0.076), (0.077, -0.090), (0.071, -0.103, 1),
    (0.048, -0.105, 1), (0.045, -0.128, 1),
    (0.058, -0.142), (0.077, -0.148), (0.100, -0.136), (0.125, -0.119), (0.150, -0.100),
    (0.175, -0.078, 1),
    (0.181, -0.045), (0.180, 0.000), (0.176, 0.048), (0.171, 0.078),
    (0.165, 0.092, 1),
    (0.158, 0.066), (0.149, 0.035), (0.139, 0.004),
    (0.130, -0.018, 1),
    (0.116, 0.000, 1),
    (0.100, -0.030, 1),
    (0.080, -0.020), (0.055, -0.008, 1),
    (0.040, -0.015), (0.030, -0.020), (0.000, -0.024, 1),
]


def _scaled(pattern, sx=0.66, sy=0.71, y0=-52, y1=-81, sw=0.66):
    """A chasing pattern of the statue's crest (mm) moved onto the game model's smaller crest."""
    return [(x * sx, y1 + (y - y0) * sy, w * sw, h * sw) for x, y, w, h in pattern]


def _lance():
    """The centre crest of the game model: a lance from the V between the eyes (-0.081) to the height of
    the top of the head (+0.106), 66 mm across at the brow, leaning back with the forehead, with a keel
    down the middle. The statue's lyre of S-scrolls is kept, shrunk to it."""
    contour = outline(sym([
        (0.000, -0.084, 1), (0.024, -0.060), (0.033, -0.030), (0.033, -0.006, 1),
        (0.026, 0.030), (0.016, 0.065), (0.006, 0.093), (0.000, 0.107, 1),
    ]))

    def profile(x, y):
        rx = np.sqrt(x * x + 0.0018 ** 2)
        keel = 0.0105 * np.maximum(0.0, 1.0 - rx / 0.033) ** 1.30
        z = 0.118 - 2.6 * x ** 2 - 2.9 * np.maximum(y + 0.020, 0.0) ** 2 + keel
        return np.stack([x, y, z], axis=1)

    surf = Surface(profile)
    T = 0.011
    parts = [chased_plate(surf, contour, T, [], bevel=0.0022, step=0.0013, inner='inner', fine_edge=True)]
    parts.append(leaf(surf, T - 0.0004, _scaled([
        (0, -26, 0.45, 0.6), (0, 2, 2.2, 3.2), (0, 32, 4.4, 5.4), (0, 56, 4.8, 6.0),
        (0, 78, 3.8, 4.8), (0, 104, 2.2, 3.2), (0, 134, 0.45, 0.6),
    ]), slot='trim'))
    # the statue's widths at the two tight turns folded the leaf over itself (in the flat sheet already):
    # 0.8 of them keeps each curl clear
    lyre_upper = [
        (7, 82, 0.5, 0.6), (4, 108, 3.84, 5.8), (18, 124, 4.96, 7.2), (25, 102, 5.8, 6.8),
        (29, 82, 5.0, 6.0), (14, 68, 4.4, 5.4), (13, 50, 5.0, 6.0),
        (13, 33, 5.6, 6.4), (30, 32, 5.4, 6.2), (30, 48, 3.8, 4.8),
        (30, 58, 2.5, 3.2), (21, 58, 1.9, 2.4), (20, 50, 0.45, 0.6),
    ]
    lyre_hook = [(12, 100, 0.45, 0.6), (16, 108, 2.72, 4.2), (19, 96, 2.4, 3.8), (12, 90, 0.45, 0.6)]
    lower_scroll = [
        (7, -8, 0.45, 0.6), (9, 10, 4.5, 5.4), (21, 22, 5.5, 6.4), (32, 18, 4.8, 5.6),
        (41, 13, 4.4, 5.2), (39, -1, 4.4, 5.2), (29, -3, 3.6, 4.4),
        (22, -5, 2.8, 3.4), (20, 4, 2.3, 3.0), (25, 7, 0.45, 0.6),
    ]
    for side in (-1, 1):
        for pattern in (lyre_upper, lyre_hook, lower_scroll):
            parts.append(leaf(surf, T - 0.0004, _scaled(pattern), side, slot='trim'))
    return parts


def _mask():
    """The game model's helmet: an open mask with no band round the back. One plate carries the brow
    band, the cheek guards with their jaw lobes and the two horns; the lance rides on the band. The
    field stays plain for hand engraving."""
    T = 0.0095
    surf = mask_surface(-T / 2)  # RN is the middle of the game model's plate
    contour = outline(sym(MASK))
    return [chased_plate(surf, contour, T, [], bevel=0.0024, step=0.0015, inner='inner', fine_edge=True),
            plate_rim(surf, contour, 0.0048, 0.0017, 0.0018, T - 0.0008)] + _lance()


def _crest():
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
    """The game model's open mask in the close-up finish (_mask); the plain build keeps the older
    figure helmet: a brow plate with scrolls, a crest, a band round the back and a tall upswept wing
    with a cheek guard at each temple."""
    if kit.PREMIUM:
        return _mask()
    surf = head_surface()
    t = 0.009
    half = [(0, -0.050, 1), (0.026, -0.023), (0.057, -0.004), (0.091, 0.000), (0.139, 0.011),
            (0.184, 0.006), (0.218, 0.031, 1), (0.191, 0.060), (0.133, 0.065),
            (0.081, 0.072), (0.043, 0.093), (0, 0.092)]
    contour = outline(sym(half))
    geos = [chased_plate(surf, contour, t, [], bevel=0.0028, step=0.0018, inner='inner', panel=0.024),
            plate_rim(surf, contour, 0.0067, 0.0022, 0.002, t - 0.0008),
            plate_rivets(surf, contour, 0.016, 0.049, t - 0.0018, r=0.0026)]
    # the figure's brow: sculpted raised scrolls running from beside the nose out to the temples
    for side in (-1, 1):
        sweep = spline([(0.006 * side, -0.030), (0.020 * side, -0.006), (0.044 * side, 0.016),
                        (0.080 * side, 0.026), (0.124 * side, 0.024), (0.168 * side, 0.034)], False, 20)
        geos.append(_relief(surf, sweep, 0.0042, 0.0040, t - 0.0006, taper=0.12))
        for cx, cy, r in ((0.046, 0.036, 0.016), (0.098, 0.042, 0.015), (0.146, 0.045, 0.013)):
            geos.append(_relief(surf, spiral(cx * side, cy, 0.0020, r, 1.2, start=-np.pi / 2, sign=-side, n=50),
                                0.0040, 0.0038, t - 0.0006, taper=0.16))
    geos += _crest()
    band = outline([(0.193, 0.011, 1), (0.264, 0.007), (0.315, -0.004), (0.373, 0.007),
                    (0.439, 0.014, 1), (0.439, 0.050, 1), (0.315, 0.042), (0.193, 0.049, 1)])
    geos.append(chased_plate(surf, band, 0.008, [], bevel=0.0027, step=0.0024, inner='inner', panel=0.011))
    geos.append(plate_rim(surf, band, 0.006, 0.0017, 0.0019, 0.007))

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
        tail = spline([(0.216 * s, 0.027), (0.27 * s, 0.026), (0.299 * s, 0.018)], False, 14)
        geos.append(surf.wrap(ribbon(tail, 0.0026, 0.0024, z0=0.0074, step=0.0024, taper=0.32)))
    return geos


# ---------------------------------------------------------------- pauldron: wide flat crescent with lames

def _crescent():
    """The game model's pauldron (CLOTH_shoulder1 of Armaduras_Classicas, measured with
    tools/blender/qa_reference.py): a deep hood arched over the shoulder, its front and back edges hanging
    to the top of the chest and the shoulder blade, sweeping out and up from beside the collar to a round
    horn tip well outside the arm, with a thick rolled band along its front edge. The edges are the game
    model's, in this piece's frame (B.shoulder, at the torso's size); the crown stands 10 to 13 cm over
    the line between them. Its field stays plain for hand engraving."""
    front = [(-0.143, -0.166, 0.156), (-0.076, -0.158, 0.136), (-0.009, -0.136, 0.117), (0.059, -0.100, 0.099),
             (0.135, -0.034, 0.075), (0.189, 0.039, 0.051), (0.226, 0.108, 0.025)]
    rear = [(-0.116, -0.075, -0.162), (-0.069, -0.090, -0.150), (-0.028, -0.090, -0.145), (0.054, -0.059, -0.138),
            (0.133, -0.005, -0.125), (0.193, 0.056, -0.106), (0.228, 0.110, -0.078)]
    F, R = np.array(front), np.array(rear)
    mid = (F + R) / 2
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(mid, axis=0), axis=1))])
    f, r = natural(run, F), natural(run, R)
    swell = natural(run, np.array([[0.093], [0.105], [0.104], [0.108], [0.106], [0.085], [0.060]]))
    half = lambda u: np.linalg.norm(r(u) - f(u), axis=1) / 2

    def sheet(u, v):
        u, v = np.asarray(u, float), np.asarray(v, float)
        a, b, e = f(u), r(u), 1e-4
        across, along = (b - a) / 2, f(u + e) + r(u + e) - f(u - e) - r(u - e)
        w = np.linalg.norm(across, axis=1)[:, None]
        up = np.cross(along, across)
        up /= np.linalg.norm(up, axis=1)[:, None]
        q = v[:, None] / w
        return (a + b) / 2 + q * across + swell(u) * (1 - q * q) * up
    surf, L, T = Surface(sheet), float(run[-1]), 0.0085
    U = np.linspace(0, L, 9)
    W = half(U)
    # the horn ends in a round tip 3.6 cm past the last edge points
    tip = [(L + 0.014, -0.82 * W[-1]), (L + 0.029, -0.45 * W[-1]), (L + 0.036, 0.0), (L + 0.029, 0.45 * W[-1]),
           (L + 0.014, 0.82 * W[-1])]
    loop = ([(U[0], -W[0], 1)] + [(u, -w) for u, w in zip(U[1:], W[1:])] + tip
            + [(u, w) for u, w in zip(U[:0:-1], W[:0:-1])] + [(U[0], W[0], 1)])
    geos = [chased_plate(surf, outline(loop), T, [], bevel=0.0030, step=0.0036, inner='inner'),
            plate_rim(surf, outline(loop), 0.0075, 0.0030, 0.0026, T - 0.0007, 'trim')]
    # the rolled band, widest over the shoulder and running out just before the tip
    wide = np.interp(U / L, [0, 0.35, 0.8, 1], [0.026, 0.034, 0.024, 0.014])
    band = [(u, -w + 0.0135) for u, w in zip(U, W)]
    back = [(u, -w + 0.0135 + b) for u, w, b in zip(U, W, wide)]
    band[0], back[0] = (0.0135, band[0][1], 1), (0.0135, back[0][1], 1)
    band[-1], back[-1] = (L - 0.004, band[-1][1], 1), (L - 0.004, band[-1][1] + 0.006, 1)
    geos.append(chased_plate(surf, outline(band + back[::-1]), 0.0085, [], bevel=0.0040, step=0.0026, lift=T - 0.001, fine_edge=True))
    return geos


def shoulder():
    if kit.PREMIUM:
        return _crescent()
    surf = _pad_surface()
    ctrl = [
        (-0.118, 0.0, 1), (-0.1, 0.045), (-0.05, 0.088), (0.03, 0.118), (0.11, 0.108), (0.175, 0.072),
        (0.222, 0.03), (0.252, 0.004, 1), (0.215, -0.04), (0.15, -0.092), (0.06, -0.122),
        (-0.03, -0.1), (-0.09, -0.06),
    ]
    T = 0.0075
    geos = [chased_plate(surf, outline(ctrl), T, [], bevel=0.0026, step=0.0036, inner='inner', panel=0.032)]
    geos += _rings(surf, ctrl, T)
    geos.append(plate_rivets(surf, outline(ctrl), 0.022, 0.038, T - 0.0015, r=0.0032))
    # raised top layer: a second, smaller plate following the same curve
    top = [(-0.095, 0.0, 1), (-0.044, 0.053), (0.048, 0.081), (0.134, 0.063), (0.227, 0.011, 1),
           (0.135, -0.050), (0.049, -0.084), (-0.047, -0.054)]
    up = _pad_surface(lift=T - 0.001)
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


def shoulder_cap():
    """Single smooth sculpted deltoid cap nestled directly beneath the classic upturned
    crescent pauldron (geral_frente_estatua.png): replaces the 4 stacked scalloped lames,
    wrapping the upper deltoid with an angled lower-front corner beside the pectoral and a
    graceful upward sweep over the outer arm so the arm can articulate freely."""
    if kit.PREMIUM:
        return _deltoid_dome()
    R = 0.092
    arm_pose = aim_matrix((0.0, 0.0, 0.0), (0.10, -0.28, 0.0), front=(0, 0, 1))
    d = lambda deg: math.radians(deg) * R
    # Gently domed shoulder shell curving inward at the top to tuck cleanly beneath the crescent.
    surf = cylinder(
        lambda y: interp_c1(y, [-0.11, -0.07, -0.03, 0.01, 0.045], [0.086, 0.093, 0.096, 0.090, 0.076]),
        rz=0.95, R=R,
    )
    # Front-outer-rear deltoid skirt: stays cleanly outside the pectoral rim (front edge at -12 deg),
    # drops to a crisp lower-front corner beside the breastplate, then sweeps gracefully up and back
    # across the outer deltoid to leave a clean dark articulation gap above the bicep bracer.
    cap_ctrl = [
        (d(-12), 0.020, 1), (d(24), 0.036), (d(90), 0.044), (d(162), 0.036), (d(196), 0.020, 1),
        (d(192), -0.062, 1), (d(144), -0.050), (d(92), -0.034), (d(48), -0.066),
        (d(18), -0.104, 1), (d(-10), -0.100, 1), (d(-12), -0.030),
    ]
    cap_loop = outline(cap_ctrl)
    t = 0.0066
    # Offset outward (+18 mm in x) so the cap hugs the shoulder dome cleanly clear of the chestplate.
    place = M((0.018, 0.004, 0.0)) @ arm_pose
    parts = [
        chased_plate(surf, cap_loop, t, [], bevel=0.0025, step=0.0024, inner='inner').xform(place),
        plate_rim(surf, cap_loop, 0.0058, 0.0027, 0.0024, t - 0.0007, 'trim').xform(place),
    ]
    return parts


def _deltoid_dome():
    """The deltoid cap of the game model (Armaduras_Classicas, part of its CLOTH_body2): a dome over
    the top and the outer side of the shoulder, under the hooded pauldron with 5 mm to spare and
    showing below its horn. An ellipsoid in the piece frame (shoulder joint at the origin), mapped
    with its poles in front and behind, outside the plate: sheet x runs to the front, sheet y from
    the top out and down the outer side."""
    c, r, R = (0.0162, -0.0869, -0.0179), (0.107, 0.095, 0.077), 0.08

    def fn(x, y):
        phi, al = x / R, y / R
        return np.stack([c[0] + r[0] * np.cos(phi) * np.sin(al), c[1] + r[1] * np.cos(phi) * np.cos(al),
                         c[2] + r[2] * np.sin(phi)], axis=1)
    surf = Surface(fn)
    loop = outline([(-0.095, -0.005, 1), (0.095, -0.005, 1), (0.100, 0.060), (0.070, 0.105), (0.0, 0.122),
                    (-0.070, 0.105), (-0.100, 0.060)])
    t = 0.0060
    return [chased_plate(surf, loop, t, [], bevel=0.0025, step=0.0024, inner='inner'),
            plate_rim(surf, loop, 0.0058, 0.0027, 0.0024, t - 0.0007, 'trim')]


def _statue_bicep_bracer():
    """Shop-statue upper-arm bicep/tricep bracer (geral_frente_estatua.png):
    wraps the mid-lower humerus between the deltoid cap and the elbow articulation gap,
    with a sleek polished gold wraparound band, bold raised top/bottom trim rims, an upswept
    outer lateral crest, and a two-tier architectural faceted outer lateral guard plate.
    Open on the medial armpit-facing side (inner='inner') for the empty-armour rule."""
    R = 0.060
    d = lambda deg: math.radians(deg) * R
    # Aligned straight along the worn upper-arm bone: origin at shoulder, elbow at y = -0.2973 m.
    arm_pose = aim_matrix((0.0, 0.0, 0.0), (0.10, -0.28, 0.0), front=(0, 0, 1))
    surf = cylinder(
        lambda y: interp_c1(y, [-0.27, -0.23, -0.17, -0.11, -0.08], [0.055, 0.057, 0.061, 0.064, 0.065]),
        rz=0.93, R=R,
    )
    t = 0.0064
    # Open on the inner-medial side (-154 to -46 deg = 108 deg opening facing the ribcage),
    # clearing the lower M-flank of the chestplate completely while wrapping the entire front bicep,
    # outer lateral flank, and back tricep cleanly above the elbow olecranon hood.
    shell_ctrl = [
        (d(-46), -0.232, 1), (d(-12), -0.238), (d(26), -0.240), (d(64), -0.246),
        (d(90), -0.252, 1), (d(118), -0.243), (d(152), -0.228), (d(182), -0.228),
        (d(206), -0.230, 1), (d(206), -0.144, 1), (d(170), -0.142), (d(130), -0.132),
        (d(106), -0.108), (d(90), -0.098, 1), (d(72), -0.110), (d(46), -0.138),
        (d(12), -0.144), (d(-20), -0.144), (d(-46), -0.140, 1),
    ]
    shell_loop = outline(shell_ctrl)
    parts = [
        chased_plate(surf, shell_loop, t, [], bevel=0.0024, step=0.0024, inner='inner'),
        plate_rim(surf, shell_loop, 0.0056, 0.0028, 0.0025, t - 0.0007, 'trim'),
    ]
    # Fine pale specular accent fillets tracing inside the upper and lower front bicep rims.
    top_accent = spline([(d(-34), -0.153), (d(-6), -0.156), (d(24), -0.155), (d(52), -0.148)], False, 16)
    bot_accent = spline([(d(-34), -0.222), (d(-6), -0.227), (d(24), -0.229), (d(52), -0.233)], False, 16)
    parts.append(surf.wrap(ribbon(top_accent, 0.0012, 0.0012, z0=t - 0.0004, taper=0.10, slot='pale')))
    parts.append(surf.wrap(ribbon(bot_accent, 0.0012, 0.0012, z0=t - 0.0004, taper=0.10, slot='pale')))

    # Architectural stepped outer lateral guard plate (+66 to +114 deg), echoing the forearm
    # bracer's side buttress and matching the terraced lateral detail in ref_upper_arm_L.png:
    # 1) Lower faceted outer spine / base shield extending cleanly to the lower cuff edge.
    low_guard_ctrl = [
        (d(90), -0.160), (d(106), -0.168), (d(110), -0.184), (d(108), -0.242, 1),
        (d(90), -0.248, 1), (d(72), -0.242, 1), (d(70), -0.184), (d(74), -0.168),
    ]
    low_loop = outline(low_guard_ctrl)
    parts.append(chased_plate(surf, low_loop, 0.0074, [], bevel=0.0024, step=0.0020,
                              lift=t - 0.0022, slot='gold'))
    parts.append(plate_rim(surf, low_loop, 0.0042, 0.0020, 0.0018, t + 0.0047, 'trim'))
    # Central vertical faceted ridge bar on the lower lateral plate (offset cleanly in z).
    ridge_ctrl = [
        (d(90), -0.196, 1), (d(96), -0.204), (d(95), -0.235),
        (d(90), -0.240, 1), (d(85), -0.235), (d(84), -0.204),
    ]
    parts.append(chased_plate(surf, outline(ridge_ctrl), 0.0038, [], bevel=0.0016, step=0.0018,
                              lift=t + 0.0036, slot='trim'))

    # 2) Upper overlapping terraced chevron shield riding the upswept lateral crest,
    # stepping proudly over the lower guard at a crisp angular chevron ledge. Smoothly
    # broadened upper and lower apexes keep the perimeter trim bead unbroken in macro views.
    hi_guard_ctrl = [
        (d(90), -0.105), (d(102), -0.111), (d(113), -0.130), (d(116), -0.160, 1),
        (d(104), -0.184), (d(90), -0.196), (d(76), -0.184),
        (d(64), -0.160, 1), (d(67), -0.130), (d(78), -0.111),
    ]
    hi_loop = outline(hi_guard_ctrl)
    parts.append(chased_plate(surf, hi_loop, 0.0068, [], bevel=0.0024, step=0.0020,
                              lift=t + 0.0028, slot='gold'))
    parts.append(plate_rim(surf, hi_loop, 0.0040, 0.0021, 0.0019, t + 0.0090, 'trim'))

    return [g.xform(arm_pose) for g in parts]


def shoulder_lames():
    if kit.PREMIUM:
        return _statue_bicep_bracer()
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
        geos.append(chased_plate(arm, loop, 0.007, [], bevel=0.0025, step=0.0032, inner='inner', panel=0.011).xform(place))
        geos.append(plate_rim(arm, loop, 0.006, 0.0017, 0.0019, 0.006, 'trim').xform(place))
        geos.append(plate_rivets(arm, loop, 0.016, 0.052, 0.0054, r=0.0028).xform(place))
    return geos
