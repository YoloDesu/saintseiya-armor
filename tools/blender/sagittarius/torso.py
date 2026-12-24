"""Peitoral (chest with shield and abdominal plate), Dorsal (back plate with wing
sockets) and Saiote/Cinturão. Motifs follow the Sagittarius figure: no stars anywhere."""
import math

import numpy as np

from armorkit import kit
from armorkit.kit import M, Surface, ellipse, lathe, ribbon, slab, spiral, spline
from .common import back_surface, bump, chased_plate, chest_surface, front_shift, outline, plate_rim, plate_rivets, sym, turned
from .limbs import _s_scroll
from .chasing import leaf

T = 0.0065  # plate thickness
SEAM = 0.18 * math.pi / 2 - 0.0012  # sheet x of the seam under the arm, where front and back meet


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


def _statue_collar_surface():
    """Unified flared stand-collar around the neck for the classic shop statue.
    Wraps continuously from the front throat dip above the oval cabochon up around both sides
    of the neck, flaring gently outward in front while staying cleanly inside the classic
    pauldron neck opening (min_x ~ 0.072 at z=0)."""
    def fn(u, v):
        th = u / 0.074
        rise = np.maximum(0.0, v - 0.142)
        front = np.maximum(0.0, np.cos(th))
        shift = 0.0
        if kit.PREMIUM:
            # no crease where the flare starts (a fold in the plate's outer face), and the front
            # follows the chest back under the pauldrons, blended out with a smooth step by the
            # side of the neck (a kink there folded the lip)
            d = v - 0.142
            rise = 0.5 * (d + np.sqrt(d * d + 0.004 ** 2)) - 0.002
            c = np.cos(th)  # the flare's front weight without its corner by the neck (a fold there)
            front = (0.5 * (c + np.sqrt(c * c + 0.15 ** 2)) - 0.075) / 0.9306
            w = np.clip((np.cos(th) + 0.2) / 0.8, 0, 1)
            shift = front_shift(0.142) * w * w * (3 - 2 * w)
        rx = (0.064 if kit.PREMIUM else 0.056) + (0.075 + 0.22 * front) * rise
        rz = 0.091 + (0.15 + 0.10 * front) * rise
        return np.stack([rx * np.sin(th), v, 0.016 + shift + rz * np.cos(th)], axis=1)
    return Surface(fn)


def _statue_chest_surface():
    """Base chest shell with a gentle smooth convex swell across the lower sternum chevron."""
    base = chest_surface(pecs=False)

    def fn(x, y):
        P = base.fn(x, y)
        P[:, 2] += _soft_bump(x, y, 0.0, -0.025, 0.19, 0.085, 0.010, 1.4)
        # a shallow seat under the inner end of each hooded pauldron, beside the medallion
        P[:, 2] -= _soft_bump(np.abs(x), y, 0.082, 0.034, 0.055, 0.070, 0.014, 1.4)
        return P
    return Surface(fn)


def _statue_badge(shell):
    """Shop statue central chest assembly (geral_frente_estatua.png):
    - Seven-sided shield with a wide slanted outer facet skirt, crisp thin raised bezel wall,
      and deep recessed inner gold well;
    - Tight inward-curling double-C ram's-horn scrolls meeting cleanly at the waist, plus a
      sharp faceted diamond dart pointing into the bottom V of the well;
    - Continuous standing U-collar wrapping from the front throat dip up around both sides of
      the neck, framing the central trapezoidal oval cabochon panel and two small side bosses.
    """
    # follows the chest's centre line, which leans back under the pauldrons (front_shift)
    die = Surface(lambda x, y: np.column_stack((x, y, .158 + front_shift(y) - .74*x*x - .50*(y-.074)**2)))
    shield = np.array([(-45, 152), (-81, 92), (-62, 20), (0, -15),
                       (62, 20), (81, 92), (45, 152)]) * .001
    # Loft the solid shield backing from inside the chest shell out to the recessed well floor
    # (z_die = -4.2 mm). Its steep outer bevel gives the wide bright slanted skirt seen on the statue.
    body = _underside(slab(shield, t=.035, bevel=.0055, step=.0024, slot='gold'))
    x, y, z = body.V.T
    back = shell.map(np.column_stack((x, y, np.full_like(x, .0045))))
    front = die.map(np.column_stack((x, y, z - .0392)))
    t = np.clip(z[:, None] / .028, 0, 1)
    body.V = front + (1 - t) * (back - die.map(np.column_stack((x, y, np.full_like(x, -.0392)))))

    # Crisp narrow proud 7-sided bezel wall inset slightly onto the top shoulder of body,
    # rising 5.8 mm above the recessed inner gold well (zero coplanar faces, pure gold trim).
    center = np.array([0.0, 0.072])
    bezel_out = kit.orient((shield - center) * .968 + center, True)
    bezel_well = kit.offset(bezel_out, 0.0072)
    bezel = slab(bezel_out, holes=[bezel_well], t=.0088, bevel=.0022, step=.0019, slot='trim')
    parts = [body, die.wrap(bezel.xform(M((0, 0, -.0072))))]

    # Recessed well floor sits at z_die = -0.0042.
    # Tighter, rounder double-C ram's-horn scrolls with strictly collinear Bézier handles at
    # every interior joint (idx 3, 6, 9) so curvature stays continuous with zero pinch/notch.
    well_z = -.0042
    horn = [
        (30, 96, .48, .7), (49, 108, 11.8, 9.5), (35, 132, 13.4, 11.6), (18, 124, 11.0, 10.6),
        (9.5, 120, 7.6, 9.0), (4.2, 104, 4.4, 7.6), (4.2, 88, 4.8, 7.8),
        (4.2, 72, 5.0, 8.0), (12, 54, 11.8, 11.0), (29, 54, 12.2, 11.4),
        (44, 54, 11.8, 11.0), (53, 68, 8.8, 9.0), (44, 82, .52, .85),
    ]
    parts.extend(leaf(die, well_z, horn, s) for s in (-1, 1))
    # Razor-sharp faceted diamond/spearhead dart emerging from the waist (offset +0.3 mm in z
    # so buried soles never overlap coplanarly).
    parts.append(leaf(die, well_z + .0003, [
        (0, 75, .65, 1.4), (0, 64, 4.0, 6.5), (0, 52, 9.2, 11.4), (0, 41, 10.0, 12.0),
        (0, 29, 8.2, 10.2), (0, 14, 4.8, 6.2), (0, 1, .38, .75),
    ]))
    if kit.PREMIUM:  # a little narrower, to sit between the inner ends of the hooded pauldrons
        for g in parts:
            g.V[:, 0] *= .93

    # Continuous standing U-collar on _statue_collar_surface: one seamless piece sweeping from
    # the low flat front dip above the throat oval up around both sides of the neck (no slit).
    neck = _statue_collar_surface()
    collar_half = [
        (0.0, 0.138), (0.048, 0.142), (0.094, 0.160), (0.130, 0.188, 1),
        (0.124, 0.222, 1), (0.104, 0.231), (0.078, 0.229), (0.056, 0.214),
        (0.037, 0.194, 1), (0.0, 0.196),
    ]
    if kit.PREMIUM:  # level along the top, without the horns, like the game model's stand-up collar
        collar_half = [
            (0.0, 0.138), (0.048, 0.142), (0.094, 0.160), (0.132, 0.180, 1),
            (0.130, 0.200, 1), (0.104, 0.203), (0.078, 0.202), (0.056, 0.199),
            (0.037, 0.194, 1), (0.0, 0.196),
        ]
    collar_loop = outline(sym(collar_half))
    parts.append(chased_plate(neck, collar_loop, .010, [], bevel=.0030, step=.0020, inner='inner'))
    parts.append(plate_rim(neck, collar_loop, .0048, .0025, .0024, .0095, 'trim'))
    # Continuous inner accent rim tracing the top curved lip from one side down across the throat
    # and up the other side (stays clear of the central oval bezel below it).
    lip = [(0.118, 0.215), (0.096, 0.220), (0.070, 0.214), (0.044, 0.189)]
    if kit.PREMIUM:
        lip = [(0.118, 0.190), (0.096, 0.193), (0.070, 0.192), (0.044, 0.189)]
    lip_line = spline([(-x, y) for x, y in lip] + [(0.0, 0.189)] + lip[::-1], False, 16)
    parts.append(neck.wrap(ribbon(lip_line, .0013, .0012, z0=.0096, taper=.06, slot='pale')))
    # Two crisp diagonal V-ribs framing the central throat cabochon trapezoid (from the upper
    # corners of the shield up to the front corners of the collar U-dip), plus the small teardrop
    # corner boss nestled outside each rib, exactly as on geral_frente_estatua.png.
    for s in (1, -1):
        rib = spline([(0.029 * s, 0.150), (0.034 * s, 0.170), (0.037 * s, 0.186)], False, 10)
        parts.append(neck.wrap(ribbon(rib, .0023, .0023, z0=.0096, taper=.08, slot='trim')))
        parts.append(neck.wrap(kit.ellipsoid((0.046 * s, 0.165, 0.0110), (0.0055, 0.0092, 0.0046),
                                             seg=kit.dense(40, 16), rings=kit.dense(22, 10), slot='trim')))
    # Prominent vertical oval bezel & domed golden cabochon centered in the throat panel.
    parts.append(neck.wrap(slab(ellipse(0, .167, .0145, .0180, n=64), t=.0072, bevel=.0028,
                                step=.0015, slot='trim').xform(M((0, 0, .0085)))))
    parts.append(neck.wrap(kit.ellipsoid((0, .167, .0158), (.0092, .0128, .0054),
                                         seg=kit.dense(64, 24), rings=kit.dense(32, 12), slot='gold')))
    # Subtle vertical center facet ridge on the oval cabochon (visible in ref_emblema_gola.png).
    parts.append(neck.wrap(ribbon(np.array([(0.0, 0.159), (0.0, 0.175)]), .0012, .0013,
                                  z0=.0204, taper=.35, slot='trim')))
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
    statue = fine
    surf = _statue_chest_surface() if statue else chest_surface(pecs=False)
    if statue:
        # Subtle M-shaped lower chest rim matching geral_frente_estatua.png:
        # central sternum point dipping gently down, soft arches rising over each upper side
        # of the abdomen, then dropping into sculpted outer ribcage wings before sweeping up
        # toward the armpits. Mirror-smooth polished field with a bold raised perimeter lip.
        # The top runs low under the hooded pauldrons (game model, docs 4.6.2) and rises only
        # beside the medallion, inside their inner ends.
        half = [
            (0.0, -0.066, 1), (0.036, -0.052), (0.072, -0.045), (0.118, -0.052),
            (0.168, -0.068), (0.204, -0.062), (0.244, -0.022), (0.278, 0.042),
            (0.288, 0.098), (0.270, 0.108), (0.225, 0.098), (0.170, 0.090), (0.122, 0.088),
            (0.092, 0.086, 1), (0.074, 0.100), (0.054, 0.132), (0.030, 0.142), (0.0, 0.134),
        ]
        ctrl = sym(half)
        geos = [chased_plate(surf, outline(ctrl), T, [], bevel=0.0026, step=0.0028, inner='inner'),
                _border(ctrl, surf, inset=0.0068, w=0.0032, h=0.0026, z=T, slot='trim')]
    else:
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
    for s in (() if statue else (1, -1)):  # premium: the hooded pauldrons cover the upper chest
        pec_ctrl = [(0.060 * s, 0.012, 1), (0.120 * s, 0.008), (0.176 * s, 0.026), (0.222 * s, 0.062),
                    (0.236 * s, 0.108), (0.210 * s, 0.152, 1), (0.150 * s, 0.154), (0.078 * s, 0.150, 1),
                    (0.070 * s, 0.092)]
        if statue:
            # Distinct upper breastplate tier ending cleanly above the gleaming lower chest
            # chevron, with a sharp outer-lower corner and a wide bold sweeping breast scroll.
            pec_ctrl = [(x * s / 1000, y / 1000, *k) for x, y, *k in [
                (44, 34, 1), (112, 26), (174, 16), (206, 26, 1),
                (224, 92), (206, 146, 1), (132, 150), (34, 144, 1)]]
            # Seat the whole back on the shell. A constant offset following the raised
            # dome brings part of the lower face back out through the base plate.
            plate = slab(outline(pec_ctrl), t=.0125, bevel=.0036, step=.0020)
            t = np.clip(plate.V[:, 2:3] / .0085, 0, 1)
            plate.V[:, 2] += .0035
            plate.V = (1 - t) * surf.map(plate.V) + t * psurf.map(plate.V)
            geos += [plate, _border(pec_ctrl, psurf, inset=.0072, w=.0028, h=.0024, z=.0160),
                     leaf(psurf, .0158, [
                         (58, 86, 5.5, 4.8), (104, 92, 13.5, 9.2), (126, 126, 15.0, 11.8), (156, 118, 13.8, 11.6),
                         (186, 110, 14.5, 11.5), (176, 51, 16.5, 11.5), (146, 55, 10.8, 8.6),
                         (131, 57, 7.2, 6.5), (125, 72, 3.6, 3.8), (133, 83, .45, .8)], s)]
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
    if statue:
        geos.extend(_statue_badge(surf))
    else:
        _legacy_badge(geos, surf, fine)
    # One smooth, domed abdominal plate tucked under the chest's lower edge.
    base = chest_surface(pecs=False)

    def belly_fn(x, y):
        P = base.fn(x, y)
        P[:, 2] += bump(x, y, 0.0, -0.128, 0.16, 0.088, 0.015, 1.6)
        return P
    belly = Surface(belly_fn)
    if statue:
        # Reach cleanly down into the waist belt (zero floating gap) and round to the seam under the
        # arm, where the loins of the back plate meet it, with a broad smooth central belly framed by
        # subtle curved oblique flank lines (no harsh center vertical slit).
        abd = sym([(0.0, -0.246, 1), (0.150, -0.244), (SEAM, -0.240, 1), (SEAM, -0.100), (SEAM, 0.030, 1),
                   (0.215, 0.000), (0.130, -0.016), (0.0, -0.028)])
        obliques = [
            (spline([(0.104 * s, -0.056), (0.088 * s, -0.130), (0.070 * s, -0.214)], False, 14), 0.0036, 0.00085)
            for s in (1, -1)
        ]
        tuck = -0.0120
        geos.append(chased_plate(belly, outline(abd), 0.0085, obliques, bevel=0.003, step=0.0024,
                                 lift=tuck, inner='inner'))
        geos.append(_border(abd, belly, inset=0.0055, w=0.0018, h=0.0018, z=0.0085 + tuck))
    else:
        abd = sym([(0.0, -0.214, 1), (0.114, -0.205, 1), (0.127, -0.150), (0.141, -0.075),
                   (0.149, 0.004, 1), (0.085, -0.008), (0.0, -0.018)])
        crease = [(spline([(0.0, -0.052), (0.0, -0.125), (0.0, -0.196)], False, 10), 0.0034, 0.0016)]
        # (close-up finish: tucked 1.5 mm deeper, its rim no longer pokes through the shell's inner face)
        tuck = -0.0110 if fine else -0.0095
        geos.append(chased_plate(belly, outline(abd), 0.0085, crease, bevel=0.003, step=0.0026,
                                 lift=tuck, inner='inner', panel=0.012))
        geos.append(_border(abd, belly, inset=0.0055, w=0.0018, h=0.0018, z=0.0085 + tuck))
    return geos


def back():
    surf = back_surface()
    half = [
        (0.0, -0.13), (0.08, -0.12), (0.16, -0.1), (0.235, -0.04), (0.27, 0.05),
        (0.262, 0.13), (0.2, 0.172), (0.15, 0.21, 1), (0.1, 0.19), (0.05, 0.172), (0.0, 0.168),
    ]
    if kit.PREMIUM:  # low under the hooded pauldrons, up to the collar between their inner ends
        half = [
            (0.0, -0.13), (0.08, -0.12), (0.16, -0.1), (0.235, -0.04), (0.27, 0.05),
            (0.268, 0.096), (0.215, 0.090), (0.150, 0.088), (0.105, 0.086, 1), (0.080, 0.104),
            (0.064, 0.140), (0.036, 0.166), (0.0, 0.166),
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
    # lower back; the close-up finish has the game model's raised spine plate above the band instead
    # (Armaduras_Classicas, docs 4.6.2): narrow over the band, widest between the shoulder blades and
    # closed under the collar relief, between the wing sockets
    if kit.PREMIUM:
        spine = sym([(0.0, -0.044, 1), (0.024, -0.042), (0.029, -0.010), (0.033, 0.022), (0.042, 0.048),
                     (0.058, 0.064), (0.064, 0.072, 1), (0.050, 0.096), (0.036, 0.116), (0.014, 0.131), (0.0, 0.133)])
        t = 0.022
        geos += [chased_plate(surf, outline(spine), t, [], bevel=0.0040, step=0.0030, lift=T - 0.0010, slot='gold'),
                 plate_rim(surf, outline(spine), 0.0058, 0.0028, 0.0024, T - 0.0017 + t, 'trim')]
    else:
        geos.append(_relief([(0.0, -0.11), (0.0, 0.15)], surf, w=0.005, h=0.004, taper=0.12))
    band = spline([(-0.24, -0.020), (-0.12, -0.046), (0.0, -0.056), (0.12, -0.046), (0.24, -0.020)], False, 18)
    if kit.PREMIUM:
        for s in (-1, 1):
            line = spline([(0.007 * s, -0.056), (0.112 * s, -0.047), (0.213 * s, -0.022)], False, 20)
            geos.append(_relief(line, surf, w=0.0040, h=0.0034, taper=0.045))
            collar = spline([(0.019 * s, 0.147), (0.040 * s, 0.140), (0.056 * s, 0.112), (0.075 * s, 0.078),
                             (0.100 * s, 0.068), (0.150 * s, 0.068), (0.205 * s, 0.070)], False, 24)
            geos.append(_relief(collar, surf, w=0.0034, h=0.0030, taper=0.10))
        # the loins: a second plate tucked under the first, down into the belt and round to the seam
        loins = sym([(0.0, -0.246, 1), (0.150, -0.244), (SEAM, -0.240, 1), (SEAM, -0.100), (SEAM, 0.040, 1),
                     (0.225, -0.012), (0.140, -0.070), (0.0, -0.090)])
        geos.append(chased_plate(surf, outline(loins), 0.0065, [], bevel=0.0022, step=0.0034, lift=-0.0100, inner='inner'))
        geos.append(_border(loins, surf, inset=0.0055, w=0.0018, h=0.0018, z=-0.0035))
        return geos
    geos.append(_relief(band, surf, w=0.0040, h=0.0034, taper=0.06))
    for s in (1, -1):
        geos.append(_relief(spline([(0.03 * s, 0.150), (0.12 * s, 0.140), (0.205 * s, 0.100)], False, 12), surf, w=0.0034, h=0.0030, taper=0.1))
    return geos


def back_sockets():
    """Wing sockets: bosses that reach back to the wing roots at (±0.09, 0.06, -0.15), with the close-up
    finish at (±0.075, 0.02) below the hooded pauldrons' rear edge, close either side of the spine plate as the game model's wings (the wings hang flat against the back,
    docs 4.6.3). A separate node, hidden in the object form, where the wings ride higher and would leave
    them bare."""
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
                geos.append(surf.wrap(g.xform(M((-0.075 * s, 0.020, 0), (90, 0, 0)))))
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


BELT_R = 0.175
# The close-up belt follows the game model's waist: narrower and nearly round (docs 4.6.2).
BELT_R_FINE, BELT_DEPTH_FINE = 0.145, 0.80


def belt():
    """Cinturão: waist band with square studs and the plain hexagonal buckle."""
    geos = []
    R = BELT_R_FINE if kit.PREMIUM else BELT_R

    def ring_surface(r_fn):
        def fn(x, y):
            th = x / 0.16
            r = r_fn(y)
            return np.stack([r * np.sin(th), y, r * (BELT_DEPTH_FINE if kit.PREMIUM else 0.7) * np.cos(th)], axis=1)
        return Surface(fn)
    rs = ring_surface(lambda y: R + 0.0 * y)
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
    buckle = slab(turned(hexa, 0, 0.006) if fine else outline(hexa, 2), t=0.016 - seat, bevel=0.004, step=0.004,
                  slot='trim', fine_edge=fine)
    if fine:
        _underside(buckle).xform(M((0, 0, seat)))
    geos.append(rs.wrap(buckle))
    if fine:
        # The buckle has a flat central table inside a bright bevel and a recessed step.
        geos.append(rs.wrap(ribbon(turned(hexa, .0058, .0045), .0016, .0016, z0=.0153, closed=True, slot='pale')))
        inner = np.array(hexa)[:, :2] * .779
        face = slab(turned(inner, 0, .0046), t=.007, bevel=.0031, step=.002, slot='gold', fine_edge=True)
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
                    stud = slab(turned(square*width + [sx*x, 0], 0, .0026, step=.0007), t=depth, bevel=.0015, step=.0014,
                                slot=slot, fine_edge=True)
                    geos.append(rs.wrap(stud.xform(M((0, 0, base)))))
                continue
            sq = [(sx * x - 0.012, -0.012, 1), (sx * x + 0.012, -0.012, 1), (sx * x + 0.012, 0.012, 1), (sx * x - 0.012, 0.012, 1)]
            geos.append(rs.wrap(slab(outline(sq, 2), t=0.0045, bevel=0.0016, step=0.003, slot='trim').xform(M((0, 0, 0.0062)))))
    for s in (1, -1):
        if fine:
            profile = [(0, 0), (0.018, 0), (0.019, 0.003), (0.018, 0.005),
                       (0.014, 0.008), (0.009, 0.0095), (0, 0.010)]
            geos.append(lathe(profile, seg=kit.dense(64, 28), slot='pale').xform(M(((R + 0.003) * s, 0, 0), (0, 0, -90 * s))))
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


def _shorter(y, top, k):
    """A skirt outline's height scaled by k below `top` (the part under the belt keeps its shape)."""
    return y if y >= top else top + (y - top) * k


def _hip_surface(r=0.2, rz=0.72, tilt=0.12):
    def fn(x, y):
        th = x / r
        rr = r + (-y) * tilt
        return np.stack([rr * np.sin(th), y, rr * rz * np.cos(th)], axis=1)
    return Surface(fn)


def _side_tassets(s):
    """The two plates over one hip (s: 1 left, -1 right), the rear one under the front one. The front one
    folds where it turns from the apron to the hip, and its point hangs from that fold."""
    fine, geos = kit.PREMIUM, []
    side = _hip_surface(0.182, 0.80, 0.2) if fine else _hip_surface(0.185, 0.78, 0.2)
    if fine:
        hips = side

        def folded(x, y):
            p, th = hips.fn(x, y), x / 0.182
            fold = 0.011 * np.clip(1 - (np.sqrt((np.abs(x) - 0.167) ** 2 + 1.2e-5) - 0.0035) / 0.070, 0, 1) ** 2
            p[:, 0] += np.sin(th) * fold
            p[:, 2] += np.cos(th) * fold
            return p
        side = Surface(folded)
    for i in range(2):
        x = s * ((0.248 + 0.104 * i) if fine else (0.227 + 0.095 * i))
        y = -0.055 - 0.019 * i
        tasset = [(x, y - (0.223 - i * 0.048), 1), (x + s * 0.051, y - 0.16),
                  (x + s * 0.067, y - 0.046), (x + s * 0.051, y + 0.010, 1),
                  (x - s * 0.064, y + 0.003), (x - s * 0.064, y - 0.112)]
        if fine:
            tasset = [[(0.180, -0.318, 1), (0.226, -0.268, 1), (0.318, -0.258, 1), (0.326, -0.140), (0.318, -0.034, 1),
                       (0.232, -0.031), (0.152, -0.034, 1), (0.147, -0.130), (0.154, -0.258)],
                      [(0.372, -0.286, 1), (0.418, -0.238, 1), (0.424, -0.130), (0.416, -0.040, 1), (0.350, -0.036),
                       (0.292, -0.040, 1), (0.292, -0.130), (0.306, -0.244)]][i]
            # shorter, ending level with the game model's skirt (its side points at y = -0.245)
            tasset = [(s * a * 0.93, _shorter(b, -0.040, 0.737)) + tuple(r) for a, b, *r in tasset]
        tasset = outline(tasset)
        lift = -i * (0.0145 if fine else 0.004)
        geos.append(chased_plate(side, tasset, 0.012, [], step=0.0028,
                                 bevel=0.004, lift=lift, slot='gold', inner='inner', panel=0.015))
        geos.append(plate_rim(side, tasset, 0.007, 0.002, 0.0022, 0.011 + lift, 'trim'))
        # the figure's side tassets carry the same S-scroll as the front one
        drop = (0.140 - i * 0.010) * 0.80 if fine else 0.150
        if fine:
            x *= 0.93
        geos += _s_scroll(side, (x + s * 0.012, y - 0.040), (x - s * 0.004, y - drop), 0.013, 0.015,
                          0.012 + lift, side=s, w=0.0046, h=0.0045)
    return geos


def _back_flap():
    back = _hip_surface(0.17, 0.82, 0.2) if kit.PREMIUM else _hip_surface(0.17, 0.7, 0.12)
    bflap = [(0.0, -0.19, 1), (0.08, -0.15), (0.1, -0.056), (0.09, -0.036, 1), (-0.09, -0.036, 1), (-0.1, -0.056), (-0.08, -0.15)]
    if kit.PREMIUM:  # a pentagon, widest under the belt and brought to a blunt point
        bflap = [(0.0, -0.262, 1), (0.078, -0.222, 1), (0.099, -0.120), (0.098, -0.036, 1), (-0.098, -0.036, 1), (-0.099, -0.120), (-0.078, -0.222, 1)]
    shifted = [(x + 0.5345, y) + tuple(r) for x, y, *r in bflap]
    geos = [chased_plate(back, outline(shifted), 0.006, [], bevel=0.002, step=0.0034, inner='inner', panel=0.013)]
    if not kit.PREMIUM:
        return geos

    def under(x, y):
        # from under the flap's edge out to the rear side tasset
        th = x / 0.18
        u = np.clip((np.abs(np.pi - th) - 0.45) / 0.55, 0, 1)
        r = 0.150 + 0.008 * u * u * (3 - 2 * u) - y * 0.19
        return np.stack([r * np.sin(th), y, 0.80 * r * np.cos(th)], axis=1)
    for s in (1, -1):
        gore = [(0.075, -0.232, 1), (0.090, -0.040, 1), (0.150, -0.038), (0.196, -0.042, 1), (0.204, -0.130), (0.196, -0.202, 1)]
        gore = outline([(0.18 * math.pi + s * a, b) + tuple(r) for a, b, *r in gore])
        geos.append(chased_plate(Surface(under), gore, 0.006, [], bevel=0.002, step=0.0034, inner='inner'))
        geos.append(plate_rim(Surface(under), gore, 0.0065, 0.002, 0.0020, 0.0054, 'trim'))
    return geos


# The skirt's plates that give way in the object form, by node name: the hinge each one hangs from,
# whose local z faces away from the body. The back flap lies down on the horse and the right side
# tassets open over the raised thigh.
SKIRT_HINGES = {
    'saiote_aba': M((0, -0.038, -0.145), (0, 180, 0)),
    'saiote_placas': M((-0.189, -0.048, 0.024), (0, -80, 0)),
}


def skirt_flaps():
    """{node: parts in the space of its hinge}."""
    parts = {'saiote_aba': _back_flap(), 'saiote_placas': _side_tassets(-1)}
    return {name: [g.xform(np.linalg.inv(SKIRT_HINGES[name])) for g in geos] for name, geos in parts.items()}


def skirt():
    """Saiote: big front shield with the mirrored S-scrolls, side tassets and a back flap."""
    geos = []
    # (close-up: inside the side tassets' surface, which hangs over its edges)
    front = _hip_surface(0.166, 0.80, 0.20) if kit.PREMIUM else _hip_surface(0.172, 0.74, 0.16)
    # hangs below the belt, so the hexagonal buckle shows whole as on the figure
    half = [(0.0, -0.32, 1), (0.05, -0.262), (0.096, -0.19), (0.118, -0.1), (0.122, -0.062), (0.112, -0.036, 1), (0.0, -0.036)]
    fine = kit.PREMIUM
    if fine:
        # Seat the central notch below the buckle. The sides flare above
        # the cutaway at the thigh before they return to the bottom point.
        half = [(0, -.360, 1), (.064, -.320), (.098, -.269), (.142, -.231, 1),
                (.151, -.145), (.149, -.044, 1), (.108, -.037),
                (.066, -.010, 1), (.042, -.050, 1), (0, -.054)]
        # shorter: the point ends where the game model's skirt does (y = -0.263)
        half = [(x * 0.912, _shorter(y, -0.054, 0.683)) + tuple(r) for x, y, *r in half]
    ctrl = sym(half)
    geos.append(chased_plate(front, outline(ctrl), 0.013, [], bevel=0.0044, step=0.0025, inner='inner',
                             panel=None if fine else 0.02))
    geos.append(_border(ctrl, front, inset=0.009, w=0.003, h=0.0026, z=0.013, slot='trim'))
    if fine:
        # the reliefs were drawn for a smaller apron: stretch their sheet with it
        geos += _apron_scrolls(Surface(lambda x, y: front.fn(1.11 * x, -0.015 + 0.85 * (y + 0.015))))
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
    # The right side tassets and the back flap are parts of their own: see skirt_flaps
    for s in (1,) if fine else (1, -1):
        geos += _side_tassets(s)
    if not fine:
        geos += _back_flap()
    return geos
