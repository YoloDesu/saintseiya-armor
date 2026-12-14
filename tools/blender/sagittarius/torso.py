"""Peitoral (chest with shield and abdominal plate), Dorsal (back plate with wing
sockets) and Saiote/Cinturão. Motifs follow the Sagittarius figure: no stars anywhere."""
import math

import numpy as np

from armorkit import kit
from armorkit.kit import M, Surface, ellipse, lathe, ribbon, slab, spiral, spline
from .common import back_surface, bump, chased_plate, chest_surface, outline, plate_rim, plate_rivets, sym
from .limbs import _s_scroll
from . import variant
from .chasing import leaf

T = 0.0065  # plate thickness


def _border(loop_ctrl, surf, inset=0.0065, w=0.0028, h=0.0022, z=T, slot='trim', clear=None):
    return plate_rim(surf, outline(loop_ctrl), inset, w, h, z - 0.0007, slot, clear=clear)


def _rivets(loop_ctrl, surf, inset=0.02, z=T, every=0.032, r=0.0038):
    return plate_rivets(surf, outline(loop_ctrl), inset, every, z - 0.0013, r)


def _double(loop_ctrl, surf, z=T, inset=0.0125):
    return _border(loop_ctrl, surf, inset=inset, w=0.0017, h=0.0016, z=z, slot='pale')


def _underside(g, slot='inner'):
    """Gives the bottom cap of a slab (sheet z = 0) the given slot, leaving its rounded edge alone:
    for a casting whose underside shows from inside the armour but whose foot shows outside."""
    flat = np.abs(g.V[:, 2]) < 1e-9
    slots = g.face_slots()
    g.fslot = [slot if all(flat[i] for i in f) else s for f, s in zip(g.F, slots)]
    return g


def _relief(path, surf, w=0.0026, h=0.0024, z=T, slot='trim', taper=0.3):
    return surf.wrap(ribbon(np.asarray(path), w, h, z0=z - 0.0006, taper=taper, slot=slot))


def _soft_bump(x, y, cx, cy, rx, ry, amp, p, edge=0.5):
    """bump() whose falloff reaches zero with zero slope and zero curvature. With p <= 1 the
    plain bump meets the surface at an angle along its ellipse: a crease (1 mm radius). The
    pectoral's cap and scrolls sit 16.5 mm out along the normals, and wherever the surface bends
    tighter than that the offset folds over itself: the jagged line under the scroll arm and the
    seam across the volute. smootherstep (6t^5 - 15t^4 + 10t^3) over the outer half of 1 - d
    keeps the tightest radius at 36 mm, for at most 1.3 mm of change to the pectoral's dome
    (0.18 left it at 7 mm, still folding)."""
    d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
    u = np.clip(1 - d, 0, None)
    t = np.clip(u / edge, 0, 1)
    return amp * u ** p * t * t * t * (t * (6 * t - 15) + 10)


def _pec_surface():
    base = chest_surface(pecs=False)
    # close-up finish: the bumps' creases ran right under the scroll arm and along the plate's
    # lower edge (a saw-tooth line in the reflections)
    lump = _soft_bump if kit.PREMIUM else bump

    def fn(x, y):
        P = base.fn(x, y)
        ax = np.abs(x)
        ridge = 0.075 - 0.17 * (ax - 0.09)
        P[:, 2] += lump(ax, y - ridge, 0.120, 0, 0.13, 0.095, 0.007, 0.8)
        P[:, 2] += lump(ax, y - ridge, 0.115, 0, 0.10, 0.050, 0.003, 1.0)
        return P
    return Surface(fn)


def _collar_surface():
    """Sheet (u, v): u runs round the neck from the throat (arc length), v is height. The collar
    flares out and forward as it rises toward the jaw."""
    def fn(u, v):
        th = u / 0.085
        rise = np.maximum(0, v - 0.13)
        rx = 0.082 + 0.42 * rise
        rz = 0.086 + 0.30 * rise
        return np.stack([rx * np.sin(th), v, 0.018 + rz * np.cos(th)], axis=1)
    return Surface(fn)


# One collar wall (left side), in collar sheet coordinates.
COLLAR = [(0.024, 0.142, 1), (0.032, 0.170), (0.058, 0.196), (0.094, 0.220), (0.128, 0.236, 1),
          (0.146, 0.228), (0.146, 0.192, 1), (0.104, 0.166), (0.060, 0.146)]


def _statue_badge(shell):
    """The shop statue has an open double C, a short fluted drop and a seven-sided shield.
    Stand the die upright. Projecting it along the torso normals stretches the top
    corners over the collar and turns the flat shoulders into an arch.
    """
    die = Surface(lambda x, y: np.column_stack((x, y, .155 - .78*x*x - .55*(y-.076)**2)))
    shield = np.array([(-42, 155), (-78, 94), (-58, 14), (0, -24),
                       (58, 14), (78, 94), (42, 155)]) * .001
    # Loft the back of the casting into the shell, retaining the die's rolled front edge.
    body = _underside(slab(shield, t=.036, bevel=.005, step=.0025, slot='trim'))
    x, y, z = body.V.T
    back = shell.map(np.column_stack((x, y, np.full_like(x, .0048))))
    front = die.map(np.column_stack((x, y, z-.036)))
    t = np.clip(z[:, None] / .030, 0, 1)
    body.V = front + (1 - t) * (back - die.map(np.column_stack((x, y, np.full_like(x, -.036)))))
    center = [0, .075]
    field = (shield - center)*.865 + center
    parts = [body, die.wrap(slab(field, t=.0048, bevel=.002, step=.0026, slot='gold')
                            .xform(M((0, 0, -.001)))),
             plate_rim(die, shield, .007, .00155, .0015, -.0006, 'pale')]
    # The horns turn back towards the outside. Keep the two oval openings
    # completely clear. The lower lips broaden just before their upturned tips.
    horn = [(38, 92, .42, .6), (46, 112, 10, 7), (32, 125, 12, 10), (19, 119, 9, 9),
            (10, 114.85, 7, 8), (5.1, 104, 4, 6), (5.1, 90, 4.65, 6),
            (5.1, 76, 4.8, 7), (11, 64, 11, 10), (24, 62, 10.5, 11),
            (37, 60, 11, 10), (48, 69, 7, 7), (48, 80, .48, .65)]
    parts.extend(leaf(die, .0038, horn, s) for s in (-1, 1))
    parts.append(leaf(die, .0038, [(0, 74, .6, .9), (0, 64, 3, 5), (0, 53, 7, 9), (0, 42, 9, 10),
                                  (0, 32, 9, 10), (0, 17, 6, 6), (0, 7, .5, .9)]))
    # Low neck plate behind the bezel, with its inset oval and polished cabochon.
    collar = outline(sym([(0, .135), (.052, .14, 1), (.036, .196, 1), (0, .197)]))
    parts.append(shell.wrap(_underside(slab(collar, t=.014, step=.002, bevel=.003))
                            .xform(M((0, 0, .002)))))
    parts.append(shell.wrap(slab(ellipse(0, .173, .016, .019), t=.007, bevel=.0028, step=.0016, slot='trim')
                            .xform(M((0, 0, .015)))))
    parts.append(shell.wrap(kit.ellipsoid((0, .173, .0225), (.010, .013, .005),
                                         seg=kit.dense(64, 24), rings=kit.dense(32, 12), slot='pale')))
    return parts


def _legacy_badge(geos, surf, fine):
    # The chest medallion: a gem-cut hexagon (narrow flat top, steep chamfers out to its widest
    # point a third of the way down, long edges meeting in a deep point), with a double frame,
    # two volutes whose eyes sit high at the sides and a broad spade below them.
    medal = outline(sym([(0, -0.012, 1), (0.080, 0.068, 1), (0.080, 0.124, 1), (0.047, 0.152, 1), (0, 0.152)]), 2)
    MT = 0.040  # it stands proud of the pectorals, as on the figure
    if fine:
        # Its underside lay exactly on the shell's inner face (160 cm2 of z-fighting seen through
        # the neck): start it inside the shell's thickness, and darken the part of the underside
        # that shows above the neckline.
        foot = T * 0.5
        geos.append(surf.wrap(_underside(slab(medal, t=MT - foot, bevel=0.0045, step=0.0024, slot='trim')).xform(M((0, 0, foot)))))
    else:
        geos.append(surf.wrap(slab(medal, t=MT, bevel=0.0045, step=0.0024, slot='trim')))
    spade = outline(sym([(0, 0.006, 1), (0.008, 0.034), (0.016, 0.068), (0.015, 0.088), (0.006, 0.100), (0, 0.097)]))
    # close-up finish: the volutes sat 0.6 mm into the outer frame and crossed the inner one, and
    # the spade's point crossed the inner frame's V; lower them 2.5 mm and open the inner frame
    drop = 0.0025 if fine else 0.0
    volutes = []
    for side in (1, -1):
        # (the lead still starts on the spade's top, where the two volutes meet)
        lead = spline([(0.0, 0.098), (0.007 * side, 0.118 - drop), (0.018 * side, 0.133 - drop),
                       (0.033 * side, 0.138 - drop)], False, 10)
        vol = spiral(0.034 * side, 0.110 - drop, 0.028, 0.006, 1.15, start=math.pi / 2, sign=-side, n=90)
        volutes.append(np.vstack([lead, vol[1:]]))
    frame_clear = ([(v, 0.0058 + 0.0017 + 0.0012) for v in volutes] +
                   [(np.vstack([spade, spade[:1]]), 0.0017 + 0.0012)]) if fine else None
    geos.append(plate_rim(surf, medal, 0.0065, 0.0026, 0.0022, MT - 0.0007, 'gold'))
    geos.append(plate_rim(surf, medal, 0.0150, 0.0017, 0.0015, MT - 0.0004, 'pale', clear=frame_clear))
    for v in volutes:
        geos.append(_relief(v, surf, w=0.0058, h=0.0058, z=MT + 0.0005, taper=0.08))
    geos.append(surf.wrap(slab(spade, t=0.0065, bevel=0.0026, step=0.0016, slot='trim').xform(M((0, 0, MT - 0.0005)))))
    geos.append(_relief([(0.0, 0.018), (0.0, 0.090)], surf, w=0.0016, h=0.0016, z=MT + 0.0058, taper=0.25))
    if not variant.classic():
        # The EX's high collar: a tongue rising from the medallion to the throat, carrying the
        # oval, and two walls flaring up around the neck to the jaw, meeting in a V over the tongue.
        tongue = outline(sym([(0, 0.126, 1), (0.017, 0.132), (0.020, 0.196), (0.012, 0.220), (0, 0.226)]))
        geos.append(surf.wrap(slab(tongue, t=0.016, bevel=0.0035, step=0.0018, slot='gold')))
        geos.append(plate_rim(surf, tongue, 0.0045, 0.0018, 0.0018, 0.0155, 'trim'))
        neck = _collar_surface()
        for s in (1, -1):
            wall = outline([(x * s, y, *c) for x, y, *c in COLLAR])
            geos.append(chased_plate(neck, wall, 0.011, [], bevel=0.0034, step=0.0022, inner='inner', panel=0.012))
            geos.append(plate_rim(neck, wall, 0.0055, 0.0024, 0.0024, 0.0104, 'trim'))
    # the tall oval on the collar, right above the medallion, with a curl like a "6"
    # (close-up finish: it touched the medallion along a 1 mm sliver; seat it 3 mm lower, with the
    # underside that shows through the neck in the inner finish)
    seat = 0.003 if fine else 0.0
    collar_oval = ellipse(0, 0.174 - seat, 0.015, 0.023, n=64)
    oval = slab(collar_oval, t=0.026, bevel=0.0040, step=0.0016, slot='trim')
    geos.append(surf.wrap(_underside(oval) if fine else oval))
    six = spiral(0.0, 0.167 - seat, 0.0085, 0.0015, 1.1, start=math.pi / 2, sign=1, n=50)
    stem = spline([(0.005, 0.189 - seat), (0.004, 0.182 - seat), (0.0, 0.1755 - seat)], False, 6)
    geos.append(_relief(np.vstack([stem, six[1:]]), surf, w=0.0024, h=0.0024, z=0.0262, taper=0.15))


def chest():
    fine = kit.PREMIUM  # the close-up finish also fixes the fits marked below (classic peitoral)
    surf = chest_surface(pecs=False)
    half = [
        (0.0, -0.045), (0.06, -0.032), (0.13, -0.018), (0.2, 0.0), (0.262, 0.034),
        (0.292, 0.09), (0.278, 0.142), (0.222, 0.168), (0.168, 0.212, 1), (0.112, 0.2),
        (0.074, 0.166), (0.036, 0.14), (0.0, 0.132),
    ]
    ctrl = sym(half)
    side_marks = []
    for s in (1, -1):
        side_marks.append((spline([(0.236 * s, 0.012), (0.266 * s, 0.062), (0.258 * s, 0.112), (0.222 * s, 0.146)], False, 14), 0.0022, 0.0026))
        side_marks.append((spline([(0.214 * s, 0.000), (0.240 * s, 0.050), (0.236 * s, 0.098)], False, 10), 0.0018, 0.0022))
    geos = [chased_plate(surf, outline(ctrl), T, side_marks, bevel=0.0022, step=0.0034, inner='inner', panel=0.021)]
    geos.append(_border(ctrl, surf))
    geos.append(_double(ctrl, surf))
    # Pectorals: tall, fairly flat plates whose top runs level from the medallion's upper corners
    # out to the shoulder, with a crisp rim and the lower edge sweeping up toward the armpit.
    psurf = _pec_surface()
    for s in (1, -1):
        pec_ctrl = [(0.060 * s, 0.012, 1), (0.120 * s, 0.008), (0.176 * s, 0.026), (0.222 * s, 0.062),
                    (0.236 * s, 0.108), (0.210 * s, 0.152, 1), (0.150 * s, 0.154), (0.078 * s, 0.150, 1),
                    (0.070 * s, 0.092)]
        if fine and variant.classic():
            # One deep return on each breast, below the low shoulder of the bezel.
            pec_ctrl = [(x*s/1000, y/1000, *k) for x,y,*k in [
                (38, 32, 1), (102, 38), (152, 29), (200, 8, 1), (230, 51, 1),
                (222, 112), (205, 146, 1), (132, 150), (31, 144, 1)]]
            # Seat the whole back on the shell. A constant offset following the raised
            # dome brings part of the lower face back out through the base plate.
            plate = slab(outline(pec_ctrl), t=.013, bevel=.0038, step=.0022)
            t = np.clip(plate.V[:, 2:3] / .009, 0, 1)
            plate.V[:, 2] += .003
            plate.V = (1-t)*surf.map(plate.V) + t*psurf.map(plate.V)
            geos += [plate, _border(pec_ctrl, psurf, inset=.008, w=.0026, z=.0162),
                     leaf(psurf, .016, [
                         (55, 89, 4, 3), (105, 89, 13, 8), (125, 118, 14, 10), (161, 111, 12, 11),
                         (197, 104, 13, 11), (190, 56, 18, 11), (159, 63, 10, 8),
                         (150, 65, 7, 6), (144, 73, 3, 3), (144, 80, .48, .8)], s)]
            continue
        # the figure's pectoral scroll: from the medallion's upper corner the arm runs out along the
        # top of the plate and rolls down into its eye at the outer end; a small curl sits beside it
        arm = spline([(0.090 * s, 0.120), (0.112 * s, 0.132), (0.138 * s, 0.134), (0.160 * s, 0.128)], False, 14)
        eye = spiral(0.160 * s, 0.100, 0.028, 0.006, 1.2, start=math.pi / 2, sign=-s, n=90)
        scroll = np.vstack([arm, eye[1:]])
        lead = spline([(0.190 * s, 0.112), (0.200 * s, 0.106), (0.208 * s, 0.100)], False, 6)
        curl = spiral(0.208 * s, 0.084, 0.016, 0.004, 1.0, start=math.pi / 2, sign=-s, n=50)
        flourish = np.vstack([lead, curl[1:]])
        # close-up finish: the panel line ran under the scroll arm (a trench under the relief, seen
        # as a saw-tooth seam along its foot) and the rim ran through the small curl
        keepout = [(scroll, 0.0085 + 0.0012), (flourish, 0.0060 + 0.0012)] if fine else None
        rim_clear = [(flourish, 0.0060 + 0.0026 + 0.0015)] if fine else None
        geos.append(chased_plate(psurf, outline(pec_ctrl), 0.015, [], bevel=0.0042, step=0.0020, lift=0.001, panel=0.016,
                                 keepout=keepout))
        geos.append(_border(pec_ctrl, psurf, inset=0.0075, w=0.0026, z=0.0155, clear=rim_clear))
        geos.append(_relief(scroll, psurf, w=0.0085, h=0.0075, z=0.0165, taper=0.08))
        geos.append(_relief(flourish, psurf, w=0.0060, h=0.0058, z=0.0165, taper=0.12))
    if fine and variant.classic():
        geos.extend(_statue_badge(surf))
    else:
        _legacy_badge(geos, surf, fine)
    # One smooth, domed abdominal plate tucked under the chest's lower edge, with the faint
    # crease down the middle that the figure has (no lames).
    base = chest_surface(pecs=False)

    def belly_fn(x, y):
        P = base.fn(x, y)
        P[:, 2] += bump(x, y, 0.0, -0.128, 0.16, 0.088, 0.015, 1.6)
        return P
    belly = Surface(belly_fn)
    abd = sym([(0.0, -0.214, 1), (0.114, -0.205, 1), (0.127, -0.150), (0.141, -0.075),
               (0.149, 0.004, 1), (0.085, -0.008), (0.0, -0.018)])
    crease = [(spline([(0.0, -0.052), (0.0, -0.125), (0.0, -0.196)], False, 10), 0.0034, 0.0016)]
    # (close-up finish: tucked 1.5 mm deeper, its rim no longer pokes through the shell's inner face)
    tuck = -0.0110 if fine else -0.0095
    geos.append(chased_plate(belly, outline(abd), 0.0085, crease, bevel=0.003, step=0.0026,
                             lift=tuck, inner='inner', panel=0.012))
    geos.append(_border(abd, belly, inset=0.0055, w=0.0018, h=0.0018, z=0.0085 + tuck))
    # the EX abdomen is segmented: two curved ridges across the plate
    for y0, half in (() if variant.classic() else ((-0.072, 0.128), (-0.142, 0.112))):
        ridge = spline([(-half, y0 + 0.012), (-half * 0.5, y0 - 0.006), (0.0, y0 - 0.012),
                        (half * 0.5, y0 - 0.006), (half, y0 + 0.012)], False, 16)
        geos.append(_relief(ridge, belly, w=0.0042, h=0.0036, z=0.0085 + tuck, taper=0.1))
    return geos


def back():
    surf = back_surface()
    half = [
        (0.0, -0.13), (0.08, -0.12), (0.16, -0.1), (0.235, -0.04), (0.27, 0.05),
        (0.262, 0.13), (0.2, 0.172), (0.15, 0.21, 1), (0.1, 0.19), (0.05, 0.172), (0.0, 0.168),
    ]
    ctrl = sym(half)
    low = []
    for s in (1, -1):
        low.append((spline([(0.05 * s, -0.112), (0.13 * s, -0.098), (0.205 * s, -0.052), (0.236 * s, 0.02)], False, 16), 0.0024, 0.0028))
        low.append((spline([(0.21 * s, 0.13), (0.17 * s, 0.168), (0.11 * s, 0.176)], False, 10), 0.0020, 0.0024))
    if kit.PREMIUM:
        geos = [chased_plate(surf, outline(ctrl), T, [], bevel=0.0022, step=0.0034, inner='inner'),
                _border(ctrl, surf), _double(ctrl, surf)]
    else:
        geos = [chased_plate(surf, outline(ctrl), T, low, bevel=0.0022, step=0.0034, inner='inner', panel=0.032),
                _border(ctrl, surf), _double(ctrl, surf), _rivets(ctrl, surf, inset=0.022)]
    # the figure's back plate is smooth, divided by a spine ridge and a curved band across the
    # lower back
    geos.append(_relief([(0.0, -0.11), (0.0, 0.15)], surf, w=0.005, h=0.004, taper=0.12))
    band = spline([(-0.24, -0.020), (-0.12, -0.046), (0.0, -0.056), (0.12, -0.046), (0.24, -0.020)], False, 18)
    if kit.PREMIUM:
        for s in (-1, 1):
            line = spline([(0.007 * s, -0.056), (0.112 * s, -0.047), (0.213 * s, -0.022)], False, 20)
            geos.append(_relief(line, surf, w=0.0040, h=0.0034, taper=0.045))
            collar = spline([(0.019 * s, 0.142), (0.093 * s, 0.139), (0.185 * s, 0.106)], False, 20)
            geos.append(_relief(collar, surf, w=0.0034, h=0.0030, taper=0.10))
        return geos
    geos.append(_relief(band, surf, w=0.0040, h=0.0034, taper=0.06))
    for s in (1, -1):
        geos.append(_relief(spline([(0.03 * s, 0.150), (0.12 * s, 0.140), (0.205 * s, 0.100)], False, 12), surf, w=0.0034, h=0.0030, taper=0.1))
    return geos


def back_sockets():
    """Wing sockets: bosses that reach back to the wing roots at (±0.09, 0.08, -0.15). A separate
    node, hidden when the back plate becomes the centaur's saddle in the object form."""
    geos = []
    for s in (1, -1):
        if kit.PREMIUM:
            # Form the foot on the back plate. A flat disc at a constant depth
            # punches through the inner shell and disappears on the high side.
            surf = back_surface()
            for profile, slot, closed in [
                ([(0, 3), (14, 3), (24, 3), (30, 3), (31, 7), (30, 10),
                  (26, 14), (21, 17), (14, 19), (7, 20), (0, 20)], 'trim', False),
                ([(29, 7), (33, 6), (36, 7), (37, 9), (36, 11), (34, 12), (31, 12), (29, 11)], 'pale', True)
            ]:
                g = lathe(np.array(profile) / 1000, seg=kit.dense(80, 32), slot=slot, closed_profile=closed)
                geos.append(surf.wrap(g.xform(M((-0.089 * s, 0.080, 0), (90, 0, 0)))))
            continue
        prof = [(0.0, 0.0), (0.032, 0.0), (0.036, 0.008), (0.03, 0.024), (0.024, 0.036), (0.0, 0.04)]
        boss = lathe(prof, seg=28, slot='trim').xform(M((0.09 * s, 0.08, -0.098), (-90, 0, 0)))
        geos.append(boss)
        ring = lathe([(0.036, 0.0), (0.044, 0.004), (0.042, 0.01), (0.034, 0.012), (0.036, 0.0)], seg=32, closed_profile=True, slot='pale')
        geos.append(ring.xform(M((0.09 * s, 0.08, -0.1), (-90, 0, 0))))
    return geos


def _waist_band(surf):
    """Sweep a 7 mm section with four 2.5 mm rounds. Join the last row to the
    first at the back, without end caps or a double layer of sheet metal."""
    profile = []
    for z, y, start in [(4.5, -31.5, -90), (4.5, 31.5, 0), (2.5, 31.5, 90), (2.5, -31.5, 180)]:
        for a in np.radians(np.linspace(start, start + 90, kit.dense(7, 4))):
            profile.append((y + 2.5 * np.sin(a), z + 2.5 * np.cos(a)))
        if start == -90:
            profile.extend((v, 7) for v in np.linspace(-30, 30, kit.dense(21, 7)))
        if start == 90:
            profile.extend((v, 0) for v in np.linspace(30, -30, kit.dense(11, 5)))
    n, m = kit.dense(352, 112), len(profile)
    x = np.arange(n) * (2 * math.pi * 0.16 / n)
    vertices = [(u, y / 1000, z / 1000) for u in x for y, z in profile]
    faces, slots = [], []
    for i in range(n):
        a, b = i * m, (i + 1) % n * m
        for j in range(m):
            k = (j + 1) % m
            faces.append((a + j, b + j, b + k, a + k))
            slots.append('inner' if max(profile[j][1], profile[k][1]) < 1e-6 else 'gold')
    return surf.wrap(kit.Geo(vertices, faces, fslot=slots))


def belt():
    """Cinturão: waist band with square studs and the plain hexagonal buckle."""
    geos = []
    def ring_surface(r_fn):
        def fn(x, y):
            th = x / 0.16
            r = r_fn(y)
            return np.stack([r * np.sin(th), y, r * 0.7 * np.cos(th)], axis=1)
        return Surface(fn)
    rs = ring_surface(lambda y: 0.163 + 0.0 * y)
    # wraps the full waist (2*pi*0.16 = 1.005) with the ends overlapping slightly at the back
    band = [(-0.507, -0.034, 1), (0.507, -0.034, 1), (0.507, 0.034, 1), (-0.507, 0.034, 1)]
    fine = kit.PREMIUM
    geos.append(_waist_band(rs) if fine else
                rs.wrap(slab(outline(band, 2), t=0.007, bevel=0.0025, step=0.006, slot='gold', inner='inner')))
    for y in (-0.024, 0.024):
        # Run around the back and taper towards the buckle shoulders.
        ends = (0.044, 2 * math.pi * 0.16 - 0.044) if fine else (-0.49, 0.49)
        geos.append(rs.wrap(ribbon(np.array([[u, y] for u in ends]), 0.0035, 0.003, z0=0.0065,
                                   taper=0.009 if fine else 0.02, slot='trim')))
    # the figure's buckle: a plain hexagon, flat at top and bottom, with a raised face
    hexa = [(-0.026, -0.047, 1), (0.026, -0.047, 1), (0.051, 0.0, 1), (0.026, 0.047, 1), (-0.026, 0.047, 1), (-0.051, 0.0, 1)]
    seat = 0.0035 if fine else 0
    buckle = slab(outline(hexa, 2), t=0.016 - seat, bevel=0.004, step=0.004, slot='trim')
    if fine:
        _underside(buckle).xform(M((0, 0, seat)))
    geos.append(rs.wrap(buckle))
    if fine:
        # The buckle has a flat central table inside a bright bevel and a recessed step.
        geos.append(_border(hexa, rs, inset=.0058, w=.0016, h=.0016, z=.016, slot='pale'))
        inner = np.array(hexa)[:, :2] * .779
        face = slab(inner, t=.007, bevel=.0031, step=.002, slot='gold')
        geos.append(rs.wrap(face.xform(M((0, 0, .0145)))))
    else:
        inner = [(x * 0.66, y * 0.66) + tuple(r) for (x, y, *r) in hexa]
        geos.append(rs.wrap(slab(outline(inner, 2), t=0.004, bevel=0.0018, step=0.003, slot='trim').xform(M((0, 0, 0.0155)))))
    # square studs along the band
    for x in (0.105, 0.201 if fine else 0.23, 0.355, 0.47):
        for sx in (1, -1):
            if fine:
                square = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]])
                for width, base, depth, slot in [(.018, .005, .006, 'trim'), (.0145, .009, .007, 'gold')]:
                    stud = slab(square*width + [sx*x, 0], t=depth, bevel=.002, step=.0026, slot=slot)
                    geos.append(rs.wrap(stud.xform(M((0, 0, base)))))
                continue
            sq = [(sx * x - 0.012, -0.012, 1), (sx * x + 0.012, -0.012, 1), (sx * x + 0.012, 0.012, 1), (sx * x - 0.012, 0.012, 1)]
            geos.append(rs.wrap(slab(outline(sq, 2), t=0.0045, bevel=0.0016, step=0.003, slot='trim').xform(M((0, 0, 0.0062)))))
    for s in (1, -1):
        if fine:
            profile = [(0, 0), (0.018, 0), (0.019, 0.003), (0.018, 0.005),
                       (0.014, 0.008), (0.009, 0.0095), (0, 0.010)]
            geos.append(lathe(profile, seg=kit.dense(64, 28), slot='pale').xform(M((0.166 * s, 0, 0), (0, 0, -90 * s))))
        else:
            geos.append(lathe([(0.0, 0.0), (0.018, 0.0), (0.02, 0.006), (0.012, 0.014), (0.0, 0.016)], seg=20, slot='pale').xform(M((0.163 * s * 0.98, 0, 0.0), (0, 0, -90 * s))))
    return geos


def _apron_scrolls(front):
    """Mirrored hooks, undercut returns and the oval button on the shop statue."""
    upper = [(46, -105, .4, .6), (37, -89, 8, 6), (57, -65, 13, 11), (72, -78, 9, 9),
             (93, -96.2, 11, 9), (54, -119, 4, 5), (54, -143, 4.3, 5),
             (54, -161, 6, 6), (83, -162, 10, 8), (72, -137, .4, .6)]
    lower = [(46, -193, .4, .6), (65, -191, 9, 8), (54, -162, 11, 9), (38, -177, 8, 8),
             (22, -192, 8, 7), (28, -230, 4, 5), (16, -232, 4.3, 5),
             (4, -234, 4, 5), (3, -216, 6, 5), (15, -222, .45, .6)]
    parts = [leaf(front, .013, curve, s) for curve in (upper, lower) for s in (-1, 1)]
    shield = outline(sym([(0, -.163, 1), (.023, -.148, 1), (.023, -.109, 1),
                          (.013, -.103, 1), (0, -.103)]), 3)
    parts.append(front.wrap(slab(shield, t=.006, bevel=.0022, step=.002, slot='gold')
                            .xform(M((0, 0, .012)))))
    parts.append(plate_rim(front, shield, .0048, .0016, .0016, .0175))
    parts.append(front.wrap(slab(ellipse(0, -.131, .013, .018), t=.005, bevel=.002, step=.0016,
                                 slot='trim').xform(M((0, 0, .017)))))
    parts.append(front.wrap(kit.ellipsoid((0, -.131, .0225), (.009, .013, .0065),
                                         seg=kit.dense(56, 20), rings=kit.dense(32, 12), slot='pale')))
    return parts


def skirt():
    """Saiote: big front shield with the mirrored S-scrolls, side tassets and a back flap."""
    def hip_surface(r=0.2, rz=0.72, tilt=0.12):
        def fn(x, y):
            th = x / r
            rr = r + (-y) * tilt
            return np.stack([rr * np.sin(th), y, rr * rz * np.cos(th)], axis=1)
        return Surface(fn)
    geos = []
    front = hip_surface(0.172, 0.74, 0.16)
    # hangs below the belt, so the hexagonal buckle shows whole as on the figure
    half = [(0.0, -0.32, 1), (0.05, -0.262), (0.096, -0.19), (0.118, -0.1), (0.122, -0.062), (0.112, -0.036, 1), (0.0, -0.036)]
    fine = kit.PREMIUM
    if fine:
        # Seat the central notch below the buckle. The sides flare above
        # the cutaway at the thigh before they return to the bottom point.
        half = [(0, -.302, 1), (.052, -.269), (.079, -.226), (.116, -.195, 1),
                (.122, -.123), (.121, -.054, 1), (.088, -.046),
                (.055, -.015, 1), (.035, -.052, 1), (0, -.055)]
    ctrl = sym(half)
    geos.append(chased_plate(front, outline(ctrl), 0.013, [], bevel=0.0044, step=0.0025, inner='inner',
                             panel=None if fine else 0.02))
    geos.append(_border(ctrl, front, inset=0.009, w=0.003, h=0.0026, z=0.013, slot='trim'))
    if fine:
        geos += _apron_scrolls(front)
    # the figure's front tasset: two mirrored S-scrolls in relief, hook curling out at the top and
    # an eye rolling in at the bottom, around a small hexagonal medallion with a round boss
    for s in (() if fine else (1, -1)):
        hook = spiral(0.068 * s, -0.068, 0.016, 0.004, 1.05, start=math.pi if s > 0 else 0.0, sign=-s, n=60)
        stem = spline([(0.052 * s, -0.068), (0.045 * s, -0.098), (0.053 * s, -0.136), (0.074 * s, -0.166)], False, 14)
        geos.append(_relief(np.vstack([hook[::-1], stem[1:]]), front, w=0.0062, h=0.0058, z=0.013, taper=0.08))
        ang = math.atan2(0.024, 0.018 * s)
        eye = spiral(0.056 * s, -0.190, 0.024, 0.005, 1.1, start=ang, sign=-s, n=70)
        geos.append(_relief(eye, front, w=0.0062, h=0.0058, z=0.013, taper=0.1))
        tail = spline([(0.036 * s, -0.206), (0.022 * s, -0.236), (0.008 * s, -0.262)], False, 10)
        geos.append(_relief(tail, front, w=0.0045, h=0.0045, z=0.013, taper=0.3))
    if not fine:
        boss_plate = outline(sym([(0, -0.143, 1), (0.021, -0.129, 1), (0.021, -0.101, 1), (0, -0.087)]), 2)
        geos.append(front.wrap(slab(boss_plate, t=0.006, bevel=0.0022, step=0.002, slot='trim').xform(M((0, 0, 0.0125)))))
        geos.append(front.wrap(slab(ellipse(0, -0.115, 0.011, 0.011, n=48), t=0.006, bevel=0.0028, step=0.0016, slot='trim').xform(M((0, 0, 0.018)))))
    # side tassets
    side = hip_surface(0.185, 0.78, 0.2)
    for s in (1, -1):
        for i in range(2):
            x = s * (0.227 + 0.095 * i)
            y = -0.055 - 0.019 * i
            tasset = outline([(x, y - 0.223 + i * 0.048, 1), (x + s * 0.051, y - 0.16),
                              (x + s * 0.067, y - 0.046), (x + s * 0.051, y + 0.010, 1),
                              (x - s * 0.064, y + 0.003), (x - s * 0.064, y - 0.112)])
            lift = -i * (0.0145 if fine else 0.004)
            geos.append(chased_plate(side, tasset, 0.012, [], step=0.0028,
                                     bevel=0.004, lift=lift, slot='gold', inner='inner', panel=0.015))
            geos.append(plate_rim(side, tasset, 0.007, 0.002, 0.0022, 0.011 + lift, 'trim'))
            # the figure's side tassets carry the same S-scroll as the front one
            drop = (0.135 - i * 0.033) if fine else 0.150
            geos += _s_scroll(side, (x + s * 0.012, y - 0.040), (x - s * 0.004, y - drop), 0.013, 0.015,
                              0.012 + lift, side=s, w=0.0046, h=0.0045)
    back = hip_surface(0.17, 0.7, 0.12)
    bflap = [(0.0, -0.19, 1), (0.08, -0.15), (0.1, -0.056), (0.09, -0.036, 1), (-0.09, -0.036, 1), (-0.1, -0.056), (-0.08, -0.15)]
    shifted = [(x + 0.5345, y) + tuple(r) for x, y, *r in bflap]
    geos.append(chased_plate(back, outline(shifted), 0.006, [], bevel=0.002, step=0.0034, inner='inner', panel=0.013))
    return geos
