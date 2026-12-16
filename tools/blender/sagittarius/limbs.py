"""Bracelete, Manopla, Coxal (with knee guard) and Perneira (greave, ankle wings and boot).
All built for the left side; the viewer mirrors them for the right."""
import math

import numpy as np

from armorkit import kit
from armorkit.kit import FLAT, Geo, M, Surface, aim_matrix, ellipse, ellipsoid, lathe, ribbon, slab, spiral, spline, tube
from .common import bump, chased_plate, cylinder, interp, interp_c1, outline, plate_rim, plate_rivets, sym
from .wings import feather
from . import variant
from .chasing import leaf

ANKLE = (0, -0.42, 0)


def _deco(surf, ctrl, T, inset=0.0055, w=0.0024, h=0.0022, slot='trim'):
    return plate_rim(surf, outline(ctrl), inset, w, h, T - 0.0007, slot)


def _extras(surf, ctrl, T, inset=0.019, every=0.03):
    loop = outline(ctrl)
    return [plate_rim(surf, loop, 0.011, 0.0016, 0.0015, T - 0.0008, 'pale'),
            plate_rivets(surf, loop, inset, every, T - 0.0013, r=0.0034)]


def _line(surf, pts, T, w=0.0024, h=0.0022, slot='trim', taper=0.25, closed=False):
    return surf.wrap(ribbon(np.asarray(pts), w, h, z0=T - 0.0006, taper=taper, closed=closed, slot=slot))


def _s_scroll(surf, top, bottom, r_top, r_bot, T, side=1, w=0.0052, h=0.0050, slot='trim'):
    """The figure's S-scroll in relief: a hook curling outward at the top, a stem, and an eye
    rolling inward at the bottom (side flips it)."""
    tx, ty = top
    bx, by = bottom
    hook = spiral(tx, ty, r_top, r_top * 0.24, 1.05, start=math.pi if side > 0 else 0.0, sign=-side, n=50)
    # the stem swings one way under the hook and back the other way above the eye
    drop = ty - by
    sway = max(r_top, r_bot) * 1.1
    stem = spline([(tx - side * r_top, ty), (tx - side * (r_top + sway * 0.8), ty - drop * 0.22),
                   ((tx + bx) / 2, ty - drop * 0.5),
                   (bx + side * (r_bot + sway * 0.8), by + drop * 0.24), (bx + side * r_bot * 0.95, by + r_bot * 0.45)], False, 20)
    ang = math.atan2(r_bot * 0.45, side * r_bot * 0.95)
    eye = spiral(bx, by, r_bot, r_bot * 0.24, 1.1, start=ang, sign=-side, n=60)
    return [_line(surf, np.vstack([hook[::-1], stem[1:]]), T, w=w, h=h, slot=slot, taper=0.08),
            _line(surf, eye, T, w=w, h=h, slot=slot, taper=0.1)]


def _shell(surf, ctrl, thickness, step, panel, every=0.03):
    """Keep the cast lip. The statue has plain fields under the raised shields."""
    fine = kit.PREMIUM
    parts = [chased_plate(surf, outline(ctrl), thickness, [], bevel=0.0024, step=step,
                          inner='inner', panel=None if fine else panel),
             _deco(surf, ctrl, thickness)]
    if not fine:
        parts += _extras(surf, ctrl, thickness, every=every)
    return parts


def _casting(surf, points, z, width, slot='trim', side=1):
    """Control points in mm for a single continuous hook, stem and eye."""
    path = spline(points, False, 18) * [side * 0.001, 0.001]
    return _line(surf, path, z, w=width, h=width * 0.96, slot=slot, taper=0.08)


def _statue_bracer(surf, d, t):
    """Shop-statue forearm vambrace: sleek swept elbow cutout, prominent lateral & medial
    spherical elbow hinge bosses, compact arched olecranon wing, architectural tapered outer
    side guard with lower wrist stud, three bold stepped horizontal forearm bands, and subtle
    vertical flutes in the lower bays."""
    # Open on the inner-rear (~96 deg from -166 to -70 deg) for the empty-armour rule, while
    # backing both epicondyle hinge bosses completely behind their circular collars.
    contour = [
        (d(-70), -.256, 1), (d(194), -.256, 1), (d(194), -.026, 1),
        (d(166), .004), (d(144), .036), (d(126), .054, 1),
        (d(104), .032), (d(88), .014), (d(62), -.012),
        (d(26), -.044), (d(-8), -.046), (d(-32), -.022),
        (d(-50), -.003), (d(-70), -.012, 1),
    ]
    # Subtle vertical architectural flutes in the recessed bays between Band 1, Band 2 and the
    # wrist cuff, stopping cleanly inside the horizontal bands.
    flutes = []
    flute_angles = (-48, -31, -14, 3, 20, 37, 54, 122, 140, 158, 176)
    for ang in flute_angles:
        flutes.append((spline([(d(ang), -.143), (d(ang), -.175), (d(ang), -.207)], False, 10), .0022, .00075))
        flutes.append((spline([(d(ang), -.215), (d(ang), -.230), (d(ang), -.245)], False, 6), .0020, .00065))
    shell_loop = outline(contour)
    parts = [
        chased_plate(surf, shell_loop, t, flutes, bevel=.0025, step=.0026, inner='inner'),
        plate_rim(surf, shell_loop, .0058, .0028, .0024, t - .0007, 'trim'),
    ]
    # Fine rolled accent line running parallel inside the front curved elbow cutout rim.
    elbow_lip = spline([
        (d(-30), -.034), (d(-8), -.057), (d(26), -.054), (d(56), -.030),
    ], False, 18)
    parts.append(_line(surf, elbow_lip, t, w=.0013, h=.0013, slot='pale', taper=.08))

    # Three bold stepped horizontal bands wrapping cleanly from inside the shell edge to the
    # sides of the outer vertical guard bar.
    for y0, hh, thick, front_hi, back_lo in [
        (-.140, .0055, .0048, 66, 110),
        (-.210, .0062, .0054, 70, 106),
    ]:
        for a0, a1 in ((-59, front_hi), (back_lo, 183)):
            strip = outline([
                (d(a0), y0 - hh, 1), (d(a1), y0 - hh, 1),
                (d(a1), y0 + hh, 1), (d(a0), y0 + hh, 1),
            ], 2)
            parts.append(chased_plate(surf, strip, thick, [], bevel=.0017, step=.0022,
                                      lift=t - .0016, slot='trim'))
            # Fine pale fillets catching crisp highlights along top & bottom shoulders of each band.
            for dy in (-hh + .0007, hh - .0007):
                parts.append(_line(surf, [(d(a0 + 2), y0 + dy), (d(a1 - 2), y0 + dy)],
                                   t + thick - .0018, w=.0010, h=.0010, slot='pale', taper=.04))

    # Architectural tapered longitudinal outer guard / buttress plate running down the lateral (+x)
    # face from cleanly beneath the outer elbow hinge boss down to the wrist cuff.
    guard_ctrl = [
        (d(88), -.040, 1), (d(109), -.052), (d(108), -.118), (d(103), -.195),
        (d(99), -.248, 1), (d(88), -.253, 1), (d(77), -.248, 1),
        (d(73), -.195), (d(68), -.118), (d(67), -.052),
    ]
    guard_loop = outline(guard_ctrl)
    parts.append(chased_plate(surf, guard_loop, .0084, [], bevel=.0026, step=.0020,
                              lift=t - .0022, slot='gold'))
    parts.append(plate_rim(surf, guard_loop, .0048, .0022, .0020, t + .0056, 'trim'))
    # Sleek faceted central longitudinal spine bar riding the outer guard plate.
    spine_ctrl = [
        (d(88), -.054, 1), (d(95), -.068), (d(94), -.140), (d(93), -.204),
        (d(88), -.213, 1), (d(83), -.204), (d(82), -.140), (d(81), -.068),
    ]
    parts.append(chased_plate(surf, outline(spine_ctrl), .0044, [], bevel=.0018, step=.0018,
                              lift=t + .0046, slot='trim'))
    # Small raised round bolt/rivet stud near the lower end of the outer guard bar (above cuff).
    stud_prof = [(0, 2), (6.2, 2), (6.6, 3.8), (6.0, 5.2), (4.5, 6.2), (2.4, 6.8), (0, 7.0)]
    stud = lathe(np.array(stud_prof) * .001, seg=kit.dense(48, 20), slot='pale')
    parts.append(surf.wrap(stud.xform(M((d(88), -.231, t + .0045), (90, 0, 0)))))

    # Compact sculpted olecranon elbow hood bevel rising behind the outer elbow boss.
    wing_ctrl = [
        (d(126), .040, 1), (d(146), .016), (d(142), -.018, 1),
        (d(114), -.020), (d(106), .014),
    ]
    wing_loop = outline(wing_ctrl)
    parts.append(chased_plate(surf, wing_loop, .0054, [], bevel=.0022, step=.0020,
                              lift=t - .0020, slot='trim'))
    parts.append(plate_rim(surf, wing_loop, .0044, .0014, .0013, t + .0030, 'pale'))

    # Band 3: bold stepped and flared wrist cuff ring (inner r=43 mm clears the bent glove wrist).
    cuff = [
        (43.0, -266.0), (47.5, -266.8), (52.0, -265.2), (55.2, -262.2),
        (55.5, -259.0), (54.0, -256.5), (52.6, -254.5), (52.6, -251.5),
        (54.2, -249.5), (54.2, -246.5), (52.4, -244.8), (47.5, -244.5),
        (43.5, -246.0), (43.0, -256.0),
    ]
    parts.append(lathe(np.array(cuff) * .001, seg=kit.dense(108, 44), closed_profile=True,
                       rz=.92, slot='trim'))

    # Prominent spherical elbow hinge bosses perched on the lateral (+88 deg) and medial (-49 deg)
    # corners of the elbow cutout, each with a stepped collar bezel and deep glossy dome.
    for angle, y_pos, scale in ((88, -.022, 1.0), (-49, -.028, 0.80)):
        collar_p = np.array([(0, 3), (24.0, 3), (25.6, 5.5), (26.0, 8.8),
                             (24.6, 11.4), (22.2, 12.2), (0, 12.2)]) * scale
        ring_p = np.array([(19.6, 11.4), (22.0, 11.4), (22.8, 12.5),
                           (22.0, 13.6), (20.0, 13.6), (19.2, 12.4)]) * scale
        dome_p = np.array([(0, 10.6), (19.4, 10.6), (20.2, 13.2), (19.2, 16.5),
                           (16.4, 19.6), (12.5, 21.8), (7.8, 23.2), (3.8, 23.8), (0, 24.0)]) * scale
        for profile, slot, closed in ((collar_p, 'trim', False), (ring_p, 'pale', True), (dome_p, 'gold', False)):
            rosette = lathe(profile * .001, seg=kit.dense(84, 32), slot=slot, closed_profile=closed)
            parts.append(surf.wrap(rosette.xform(M((d(angle), y_pos, 0), (90, 0, 0)))))
    return parts


def bracer():
    """Forearm guard: origin at the elbow, wrist at y=-0.26, outer side +x, high flared fin."""
    R = 0.052
    fine = kit.PREMIUM
    radius = interp_c1 if fine else interp
    surf = cylinder(lambda y: radius(y, [-0.27, -0.2, -0.1, 0.0, 0.11 if fine else 0.1], [0.045, 0.048, 0.056, 0.058, 0.062]), rz=0.92, R=R)
    d = lambda deg: math.radians(deg) * R
    T = 0.0065
    if fine and variant.classic():
        return _statue_bracer(surf, d, T)
    ctrl = [
        (d(-28), -0.258, 1), (d(212), -0.258, 1), (d(212), -0.005), (d(180), 0.0), (d(140), 0.025),
        (d(108), 0.075), (d(92), 0.105, 1), (d(70), 0.06), (d(40), 0.022), (d(0), 0.0), (d(-28), -0.004),
    ]
    geos = _shell(surf, ctrl, T, 0.0034, 0.027)
    ridge = [(d(92), 0.085, 1), (d(125), 0.015), (d(124), -0.08), (d(110), -0.16), (d(94), -0.223, 1),
             (d(65), -0.183), (d(56), -0.09), (d(65), -0.023)]
    curl = spiral(d(92), -0.043, 0.022, 0.004, 1.26, start=math.pi / 2, sign=-1)
    fulcrum = spline([(d(87), -0.192), (d(79), -0.15), (d(93), -0.103), (d(112), -0.053),
                      (d(102), 0.015), (d(93), 0.047)], False, 18)
    cuts = [(curl, 0.0023, 0.0045), (fulcrum, 0.0027, 0.005)]
    if fine:
        cuts = [(spline([(d(89), -0.179), (d(77), -0.138), (d(91), -0.092),
                         (d(103), -0.045), (d(99), -0.026), (d(87), -0.024),
                         (d(80), -0.036), (d(88), -0.049)], False, 20), 0.0024, 0.004)]
    geos.append(chased_plate(surf, outline(ridge), 0.013, cuts,
                             bevel=0.0045, step=0.0022, lift=T - 0.0045, slot='gold'))
    geos.append(_deco(surf, ridge, T + 0.0085, inset=0.0072, w=0.0017))
    for y in ((-0.228, -0.24) if fine else (-0.222, -0.238)):
        ends = (-15, 199) if fine else (-20, 204)
        geos.append(_line(surf, [(d(a), y) for a in ends], T, w=0.0026, taper=0.05, slot='pale'))
    # Front shield: a second, pointed layer over the forearm with a double engraved line.
    shield = [(d(12), -0.030, 1), (d(38), -0.060), (d(44), -0.130), (d(34), -0.190), (d(12), -0.214, 1),
              (d(-10), -0.188), (d(-16), -0.128), (d(-10), -0.062)]
    geos.append(chased_plate(surf, outline(shield), 0.008, [], bevel=0.003, step=0.0022, lift=T - 0.0015,
                             slot='trim'))
    geos.append(_deco(surf, shield, T + 0.0065, inset=0.005, w=0.0015, h=0.0016, slot='gold'))
    if fine:
        geos.append(_casting(surf, [(15, -77), (22, -75), (22, -65), (15, -60), (6, -64),
                                    (-1, -89), (9, -114), (23, -142), (22, -162), (13, -176),
                                    (4, -174), (2, -165), (8, -160), (13, -164)], T + 0.0065, 0.0039, 'gold'))
    else:
        geos += _s_scroll(surf, (d(18), -0.068), (d(8), -0.172), 0.012, 0.014, T + 0.0065, side=1, w=0.0040, h=0.0040, slot='gold')
    # Flared cuff at the wrist and a slim band at the elbow.
    cuff = lathe([(0.044, -0.004), (0.049, -0.006), (0.056, -0.002), (0.057, 0.006), (0.050, 0.010), (0.044, 0.008)],
                 seg=64, closed_profile=True, rz=0.92, slot='gold')
    geos.append(cuff.xform(M((0.0, -0.262, 0.0))))
    cop = lathe([(0.0, 0.0), (0.04, 0.0), (0.041, 0.008), (0.034, 0.024), (0.018, 0.036), (0.0, 0.04)], seg=kit.dense(72, 28) if fine else 28, slot='trim')
    geos.append(cop.xform(M((0.0, -0.012, -0.048), (-90, 0, 0))))
    geos.append(lathe([(0.0, 0.0), (0.012, 0.0), (0.01, 0.012), (0.0, 0.016)], seg=16, slot='pale').xform(M((0.0, -0.012, -0.088), (-90, 0, 0))))
    return geos


def _finger(base, lengths, r, curl):
    """Empty articulated finger: arched shells over each phalanx and knuckle caps, open below."""
    geos = []
    p = np.array(base, float)
    ang = 0.0
    for k, L in enumerate(lengths):
        ang += curl[k]
        dvec = np.array([-math.sin(math.radians(ang)), -math.cos(math.radians(ang)), 0.0])
        q = p + dvec * L
        rr = r * (1 - 0.08 * k)
        F = aim_matrix(p, q, (1, 0, 0))
        tip = k == len(lengths) - 1
        cover = [(0, -L * (1.06 if tip else 0.99), 1), (rr * 0.80, -L * 0.80), (rr * 1.0, -L * 0.36),
                 (rr * 0.9, -L * 0.02), (0, L * 0.06, 1), (-rr * 0.9, -L * 0.02), (-rr * 1.0, -L * 0.36), (-rr * 0.80, -L * 0.80)]
        arch = Surface(lambda x, y, rr=rr: np.stack([rr * 0.98 * np.sin(x / rr), y, rr * 0.98 * np.cos(x / rr) - rr * 0.25], axis=1))
        geos.append(arch.wrap(slab(outline(cover), t=rr * 0.24, bevel=rr * 0.10, step=0.0016, slot='gold', inner='inner')).xform(F))
        geos.append(plate_rim(arch, outline(cover), rr * 0.22, rr * 0.07, rr * 0.07, rr * 0.22, 'trim').xform(F))
        # knuckle cap: a domed boss over the joint
        if kit.PREMIUM:
            # Close only the button, leaving the arch below it hollow.
            profile = [(0, 0.40), (0.15, 0.395), (0.30, 0.37), (0.40, 0.32),
                       (0.47, 0.24), (0.50, 0.14), (0.49, 0.05), (0.45, 0), (0, 0)]
            cap = lathe(np.array(profile) * rr, seg=kit.dense(36, 16), slot='trim')
        else:
            cap = lathe([(0, rr * 0.38), (rr * 0.42, rr * 0.36), (rr * 0.5, rr * 0.18), (rr * 0.46, 0.0)], seg=20, slot='trim')
        geos.append(cap.xform(F @ M((0, 0, rr * 0.82), (90, 0, 0))))
        p = q
    return geos


def _finger_lames(joints, r, front):
    """Segmented U-sections. The raised knuckle overlaps the preceding tube,
    while the return just under the lip conceals the join from the side.
    The palm and the ends stay open, as on the empty display.
    """
    parts = []
    for j, (p, q) in enumerate(zip(joints, joints[1:])):
        frame = aim_matrix(p, q, front)
        length = np.linalg.norm(q-p)
        tip = j == len(joints)-2
        a = r * (1 - .065*j)
        # Local x is arc length. Relief at the joint falls smoothly towards the fingertip.
        def knuckle(x, y):
            t = x / a
            flare = .25*np.exp(-((y+.001)/.005)**2)
            radius = a*(.80 + .12*y/length)
            return np.column_stack((radius*np.sin(t), y,
                                    radius*np.cos(t) + a*flare*(.5+.5*np.cos(t))))
        shell = Surface(knuckle)
        if j:
            # Bridge the two angled shells with a smaller, open saddle. Its ends
            # rise into the backs of both plates, leaving their rolled edges free.
            axis = aim_matrix(joints[j-1], q, front)
            axis[:3, 3] = p
            def hinge(x, y):
                arc = x / a
                crown = a*(.40 - .37*arc**2) - .04*y + 4*y*y
                return np.column_stack((x, y, crown))
            link = outline(sym([(0, -.009), (.45*a, -.007), (.53*a, .001),
                                (.46*a, .008), (0, .009)]))
            parts.append(chased_plate(Surface(hinge), link, .0029, [], step=.0015,
                                      bevel=.00085, slot='gold', inner='inner').xform(axis))
        side = 1.53*a
        lip = -.98*length if tip else -length+.0022
        shape = outline(sym([(0, lip-.001), (.77*side, lip), (side*.94, lip+.002),
                             (side, -.006), (.91*side, .001), (.5*side, .0045), (0, .005)]))
        parts.append(chased_plate(shell, shape, .002, [], bevel=.00085, step=.00165,
                                  inner='inner').xform(frame))
        # Burnished knuckle arch and crisp transverse hem cuff on each phalanx lame
        # (echoing the stepped finger cuffs visible on geral_frente_estatua.png).
        bands = [(-.0015 if j else -.011, .00135, 1.22), (lip + .0032, .00105, 1.16)]
        if j == 0:
            bands.append((lip + .0062, .00085, 1.14))
        for y, w, span in bands:
            arch = spline([(-span*a, y-.0012), (0, y), (span*a, y-.0012)], False, 12)
            parts.append(_line(shell, arch, .00215, w, w*1.3, taper=.13).xform(frame))
    return parts


def _statue_glove():
    """Classic fingerless armored glove (luvas_punhos_serrados.png & geral_frente_estatua.png):
    sleek anatomical wrist collar clearing the flared bracer cuff, tailored full-hand hollow
    glove covering the back, full palm, ulnar and radial sides with dark inner lining and flush
    inter-digital web closure, sculpted dorsal hand shield with stepped perimeter bezel, four
    bold faceted octagonal-domed knuckle bosses over the metacarpals, four snug full-thickness
    faceted open proximal finger-base sleeves (covering only the proximal phalanx so ONLY the
    bare fingers protrude in both worn and object forms), and a seamless ergonomic short open
    thumb-base sleeve."""
    # Anatomical slim wrist-to-hand surface (theta=0 dorsal +x, +pi/2 ulnar -z, pi palm -x,
    # -pi/2 radial/thumb +z). Tailored tightly like a real armored glove (slim ~31 mm inner
    # dorsal-to-palm thickness at the knuckles so the 4 proximal finger sleeves sit flush with
    # the hand body instead of floating inside a wide hollow bell).
    def hand_xyz(th, y, offset=0.0):
        ty = np.clip((-y - .016) / .078, 0.0, 1.0)
        s = ty * ty * (3.0 - 2.0 * ty)
        # Taper smoothly from oval wrist into slim broad metacarpal arch
        rx_back = .0285 - .0110 * s        # 28.5 mm wrist -> 17.5 mm dorsal knuckle arch
        rx_palm = .0270 - .0132 * s        # 27.0 mm wrist -> 13.8 mm slim ergonomic palm
        rz = .0345 + .0095 * s             # 34.5 mm wrist -> 44.0 mm across 4 metacarpals (~9.4 cm outer)
        ct, st = np.cos(th), np.sin(th)
        w_back = 0.5 * (1.0 + ct)
        rx = rx_palm + (rx_back - rx_palm) * w_back
        # Gentle anatomical palm hollow + subtle thenar/hypothenar pads
        palm_cup = .0026 * s * np.maximum(0.0, -ct) ** 2.2 * (1.0 - 0.45 * st * st)
        thenar = .0028 * np.exp(-((y + .052) / .022) ** 2) * np.maximum(0.0, -st) ** 2.0 * np.maximum(0.0, -ct + 0.35)
        knuckle_swell = .0020 * np.exp(-((y + .089) / .010) ** 2) * np.maximum(0.0, ct) ** 1.6
        # Slight anatomical pinch right at the distal lip so the shell hugs the 4 finger roots
        # seamlessly on both dorsal and palm sides (stronger taper on the palm crease -ct!).
        lip_t = np.clip((ty - 0.72) / 0.28, 0.0, 1.0) ** 1.6
        lip_hug = (.0014 + .0026 * np.maximum(0.0, -ct)) * lip_t
        x = (rx - palm_cup + knuckle_swell - lip_hug) * ct + .0018 * s
        z = -(rz + thenar - .0010 * lip_t) * st
        nx = ct / np.maximum(rx, .01)
        nz = -st / np.maximum(rz, .01)
        nlen = np.hypot(nx, nz)
        x = x + offset * (nx / nlen)
        z = z + offset * (nz / nlen)
        return np.stack([x, y, z], axis=-1)

    hand = Surface(lambda u, y: hand_xyz(u / .040, y, 0.0))

    # Sleek oval wrist collar slipping cleanly inside the bracer cuff (inner r=43 mm) as ONE
    # continuous manifold casting with an integrated forged trim cuff bead at the wrist crease.
    wrist_prof = [
        (30.2, -1.2), (32.0, -1.5), (33.0, -3.5), (33.0, -16.8),
        (34.6, -18.2), (36.3, -19.2), (36.6, -20.6), (36.0, -21.9), (34.4, -22.8),
        (32.2, -23.5), (29.8, -22.5), (29.0, -14.0), (28.6, -3.5), (29.2, -1.6),
    ]
    n_wr = kit.dense(88, 36)
    ang_w = np.linspace(0.0, math.tau, n_wr, endpoint=False)
    cw, sw = np.cos(ang_w), np.sin(ang_w)
    w_pts = np.array(wrist_prof) * .001
    V_wr = np.vstack([np.column_stack([r * sw, np.full(n_wr, yv), r * 1.15 * cw]) for r, yv in w_pts])
    F_wr, S_wr = [], []
    n_wp = len(w_pts)
    for k in range(n_wp):
        kn = (k + 1) % n_wp
        sl = 'trim' if 4 <= k <= 7 else ('inner' if k >= 10 else 'gold')
        r0, r1 = k * n_wr, kn * n_wr
        for j in range(n_wr):
            jn = (j + 1) % n_wr
            F_wr.append((r0 + j, r0 + jn, r1 + jn, r1 + j))
            S_wr.append(sl)
    parts = [Geo(V_wr, F_wr, 'gold', fslot=S_wr)]

    # Full-hand wraparound fingerless glove shell (360-degree closed ring covering the ENTIRE hand
    # — back, full palm, ulnar and radial sides — contoured anatomically higher at the palmar
    # finger crease (~-83 mm) and lower across the dorsal knuckle ridge (~-91 mm), just like a
    # real tailored glove!).
    def mouth_y(th):
        # Anatomical knuckle-to-palm-crease contour: -0.091 m dorsal, -0.0825 m palmar crease,
        # stepping up naturally toward the pinky (+pi/2).
        return -.0868 - .0048 * np.cos(th + .14) - .0022 * np.sin(th) - .0010 * np.cos(2.0 * th)

    T = .0034
    bevel_r = .0014
    n_th = kit.dense(112, 48)
    th_1d = np.linspace(0.0, math.tau, n_th, endpoint=False)
    y_top = np.full(n_th, -.019)
    y_bot = mouth_y(th_1d)

    n_len = kit.dense(28, 12)
    s_down = np.linspace(0.0, 1.0, n_len)
    prof_sy, prof_off, prof_yadd, prof_slots = [], [], [], []
    for k, sv in enumerate(s_down):
        prof_sy.append(sv)
        prof_off.append(T)
        prof_yadd.append(-bevel_r * (1.0 - sv) + bevel_r * sv)
        if k > 0:
            prof_slots.append('gold')
    for step_i in range(1, 7):
        ang = math.pi * step_i / 6.0
        prof_sy.append(1.0)
        prof_off.append(T * 0.5 + (T * 0.5) * math.cos(ang))
        prof_yadd.append(bevel_r - bevel_r * math.sin(ang) * 1.1)
        prof_slots.append('gold' if step_i <= 3 else 'inner')
    for k, sv in enumerate(s_down[::-1][1:]):
        prof_sy.append(sv)
        prof_off.append(0.0)
        prof_yadd.append(-bevel_r * (1.0 - sv) + bevel_r * sv)
        prof_slots.append('inner')
    for step_i in range(1, 4):
        ang = math.pi * step_i / 4.0
        prof_sy.append(0.0)
        prof_off.append(T * 0.5 - (T * 0.5) * math.cos(ang))
        prof_yadd.append(-bevel_r + bevel_r * math.sin(ang))
        prof_slots.append('inner' if step_i <= 1 else 'gold')
    prof_slots.append('gold')

    n_p = len(prof_sy)
    rings = [hand_xyz(th_1d, y_top * (1.0 - prof_sy[p]) + y_bot * prof_sy[p] + prof_yadd[p], prof_off[p])
             for p in range(n_p)]
    V_glove = np.vstack(rings)
    F_glove, S_glove = [], []
    for p_idx in range(n_p):
        p_nxt = (p_idx + 1) % n_p
        sl = prof_slots[p_idx]
        r0, r1 = p_idx * n_th, p_nxt * n_th
        for j in range(n_th):
            jn = (j + 1) % n_th
            F_glove.append((r0 + j, r1 + j, r1 + jn, r0 + jn))
            S_glove.append(sl)
    parts.append(Geo(V_glove, F_glove, 'gold', fslot=S_glove))

    # Sleek, thick-beveled dorsal hand shield (geral_frente_estatua.png): horizontal upper edge
    # with crisp rounded-square top corners, softly tapering flanks, rounded bottom right above
    # the 4 bold faceted octagonal knuckle guards, and a proud stepped perimeter bezel frame
    # inset cleanly inside the shield bevel (0 coplanar overlap).
    shield_ctrl = [
        (0.0, -.080), (.017, -.076), (.0275, -.066), (.0305, -.049),
        (.0290, -.031), (.0250, -.028), (.0135, -.027), (0.0, -.027),
        (-.0135, -.027), (-.0250, -.028), (-.0290, -.031), (-.0305, -.049),
        (-.0275, -.066), (-.017, -.076),
    ]
    shield_loop = outline(shield_ctrl)

    def crown(u, y):
        pos = hand_xyz(u / .040, y, 0.0)
        pos[:, 0] += .0038 * np.exp(-(u / .018) ** 2)
        return pos

    face = Surface(crown)
    shield_body = slab(shield_loop, t=.0060, step=.0015, bevel=.0020, slot='gold')
    blend_t = np.clip(shield_body.V[:, 2:3] / .0038, 0, 1)
    shield_body.V[:, 2] += .0016
    shield_body.V = (1 - blend_t) * hand.map(shield_body.V) + blend_t * face.map(shield_body.V)
    parts.append(shield_body)

    bezel_out = outline([
        (0.0, -.0765), (.0148, -.0728), (.0240, -.0635), (.0268, -.049),
        (.0254, -.0342), (.0220, -.0318), (.0118, -.0310), (0.0, -.0310),
        (-.0118, -.0310), (-.0220, -.0318), (-.0254, -.0342), (-.0268, -.049),
        (-.0240, -.0635), (-.0148, -.0728),
    ])
    bezel_well = outline([
        (0.0, -.0725), (.0126, -.0690), (.0205, -.0602), (.0230, -.049),
        (.0218, -.0378), (.0188, -.0356), (.0102, -.0350), (0.0, -.0350),
        (-.0102, -.0350), (-.0188, -.0356), (-.0218, -.0378), (-.0230, -.049),
        (-.0205, -.0602), (-.0126, -.0690),
    ])
    bezel = slab(bezel_out, holes=[bezel_well], t=.0036, bevel=.0010, step=.0015, slot='trim')
    parts.append(face.wrap(bezel.xform(M((0, 0, .0058)))))

    # Helper: unified single-manifold faceted octagonal knuckle boss (luvas_punhos_serrados.png!).
    # Uses 8 flat octagonal faces with tight micro-chamfers at every corner (24 verts/ring) and
    # per-face trim/gold slots so smooth shading stays razor-crisp with 0 self-intersections.
    def faceted_knuckle_boss(r_mm, slot_bez='trim', slot_dom='gold'):
        n_sides = 8
        chamf = 0.085
        ring_xy = []
        for i in range(n_sides):
            a0 = (i + 0.5) * math.tau / n_sides
            a1 = (i + 1.5) * math.tau / n_sides
            p0 = np.array([math.cos(a0), math.sin(a0)])
            p1 = np.array([math.cos(a1), math.sin(a1)])
            for f in (chamf, 0.5, 1.0 - chamf):
                ring_xy.append((1.0 - f) * p0 + f * p1)
        ring_xy = np.array(ring_xy)
        n_r = len(ring_xy)
        # Single continuous closed manifold: trim octagonal bezel collar -> recessed groove ->
        # bold faceted gold octagonal pyramid dome with flat beveled crown.
        levels = [
            (1.04, 0.0, slot_bez), (1.09, 0.5, slot_bez), (1.10, 2.1, slot_bez),
            (1.05, 2.7, slot_bez), (0.95, 2.8, slot_bez), (0.93, 3.0, slot_dom),
            (0.92, 3.6, slot_dom), (0.88, 4.1, slot_dom), (0.48, 6.4, slot_dom),
            (0.40, 6.8, slot_dom), (0.28, 6.9, slot_dom),
        ]
        V_l = []
        for sc, ymm, _ in levels:
            rm = sc * r_mm * .001
            V_l.append(np.column_stack([ring_xy[:, 0] * rm, np.full(n_r, ymm * .001), ring_xy[:, 1] * rm]))
        c_bot = np.array([[0.0, levels[0][1] * .001, 0.0]])
        c_top = np.array([[0.0, levels[-1][1] * .001, 0.0]])
        V_all = np.vstack(V_l + [c_bot, c_top])
        i_bot, i_top = len(V_all) - 2, len(V_all) - 1
        F_l, S_l = [], []
        for k in range(len(levels) - 1):
            r0, r1 = k * n_r, (k + 1) * n_r
            sl = levels[k][2]
            for j in range(n_r):
                jn = (j + 1) % n_r
                F_l.append((r0 + j, r0 + jn, r1 + jn, r1 + j))
                S_l.append(sl)
        last_r = (len(levels) - 1) * n_r
        for j in range(n_r):
            jn = (j + 1) % n_r
            F_l.append((jn, j, i_bot)); S_l.append(slot_bez)
            F_l.append((last_r + j, last_r + jn, i_top)); S_l.append(slot_dom)
        return [Geo(V_all, F_l, slot_dom, fslot=S_l)]

    # Helper: full-thickness sculpted proximal finger-base sleeve (luvas_punhos_serrados.png!).
    # Rounded-rectangular faceted dorsal plate + ergonomic rounded palm underside + flush dark
    # open hollow distal cuff (NO protruding pipe flange!) so ONLY the bare fingers stick out.
    def open_finger_sleeve(p_root, p_mouth, hz_root, hx_root, hz_mouth, hx_mouth, front_hint, wall=.0025):
        axis = p_mouth - p_root
        L = float(np.linalg.norm(axis))
        F = aim_matrix(p_root, p_mouth, front_hint)
        n_seg = kit.dense(44, 20)
        ang = np.linspace(0.0, math.tau, n_seg, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)

        def cross_section(hx_lat, hz_dp, inset=0.0):
            p_exp = np.where(sa >= 0.0, 2.9, 2.0)
            sx = np.sign(ca) * (np.abs(ca) ** (2.0 / p_exp))
            sz = np.sign(sa) * (np.abs(sa) ** (2.0 / p_exp))
            rx = max(.003, hx_lat - inset)
            rz_d = max(.003, hz_dp * 1.02 - inset)
            rz_p = max(.003, hz_dp * 0.96 - inset)
            rz = np.where(sa >= 0.0, rz_d, rz_p)
            return sx * rx, sz * rz

        L_in = .0046
        n_ext = kit.dense(14, 6)
        s_ext = np.linspace(0.0, 1.0, n_ext)
        prof = []
        for k, sv in enumerate(s_ext):
            yv = L_in * (1.0 - sv) - L * sv
            # Taper the embedded proximal root (sv < 0.22) cleanly inward so the sleeve sits
            # 100% inside the curved dorsal knuckle wall even at index & pinky outer edges!
            root_taper = 1.0 - 0.18 * (max(0.0, 0.22 - sv) / 0.22) ** 2
            hx_v = (hz_root * (1.0 - sv) + hz_mouth * sv + .0004 * math.sin(math.pi * sv)) * root_taper
            hz_v = (hx_root * (1.0 - sv) + hx_mouth * sv + .0004 * math.sin(math.pi * sv)) * (root_taper ** 1.4)
            sl = 'trim' if sv >= 0.86 else 'gold'
            prof.append((hx_v, hz_v, yv, 0.0, sl))
        bevel_m = .0011
        for st in range(1, 6):
            a_l = math.pi * st / 5.0
            ins = wall * 0.5 * (1.0 - math.cos(a_l))
            yv = -L - bevel_m * math.sin(a_l)
            prof.append((hz_mouth, hx_mouth, yv, ins, 'trim' if st <= 2 else 'inner'))
        for sv in np.linspace(0.92, 0.0, max(6, n_ext // 2)):
            yv = L_in * (1.0 - sv) - L * sv
            hx_v = hz_root * (1.0 - sv) + hz_mouth * sv
            hz_v = hx_root * (1.0 - sv) + hx_mouth * sv
            prof.append((hx_v, hz_v, yv, wall, 'inner'))
        prof.append((hz_root, hx_root, L_in + .0006, wall * 0.5, 'inner'))

        V_list = []
        for hx_v, hz_v, yv, ins, _ in prof:
            px, pz = cross_section(hx_v, hz_v, ins)
            V_list.append(np.column_stack([px, np.full(n_seg, yv), pz]))
        V_s = np.vstack(V_list)
        n_pr = len(prof)
        F_s, S_s = [], []
        for k in range(n_pr):
            kn = (k + 1) % n_pr
            sl = prof[k][4]
            r0, r1 = k * n_seg, kn * n_seg
            for j in range(n_seg):
                jn = (j + 1) % n_seg
                F_s.append((r0 + j, r1 + j, r1 + jn, r0 + jn))
                S_s.append(sl)
        return [Geo(V_s, F_s, 'gold', fslot=S_s).xform(F)]

    # Four bold faceted octagonal knuckle bosses AND four snug side-by-side sculpted open
    # proximal finger sleeves (luvas_punhos_serrados.png!). Full thickness & width flush with
    # both dorsal and palm walls so ONLY the bare fingers protrude cleanly.
    finger_specs = [
        # (z_mm, y_knuckle_mm, L_mm, curl_deg, hz_root, hx_root, hz_mouth, hx_mouth, kr_mm)
        ( 32.0, -89.0, 29.0, 24.0, 10.3, 12.6,  9.3, 10.6, 9.2),  # index
        ( 10.5, -91.5, 32.0, 26.0, 10.5, 13.0,  9.5, 11.0, 9.6),  # middle
        (-10.8, -90.0, 29.5, 28.0, 10.2, 12.6,  9.2, 10.6, 9.2),  # ring
        (-30.5, -85.0, 24.0, 32.0,  9.1, 11.2,  8.2,  9.4, 8.1),  # pinky
    ]
    finger_roots = []
    for z_mm, y_mm, L_mm, curl_deg, hzr, hxr, hzm, hxm, kr_mm in finger_specs:
        z_m, y_m = z_mm * .001, y_mm * .001
        th_k = -math.asin(np.clip(z_m / .044, -0.94, 0.94))
        p_dors = hand_xyz(np.array([th_k]), np.array([y_m]), T)[0]
        p_palm = hand_xyz(np.array([math.pi - th_k]), np.array([y_m]), T)[0]
        # Center the finger root squarely between dorsal & palm skins so both sides sit flush!
        p_root = np.array([(p_dors[0] + p_palm[0]) * 0.5 - .0004, y_m + .0018, z_m])
        finger_roots.append((p_root, p_dors, p_palm))
        ang_c = math.radians(curl_deg)
        dvec = np.array([-math.sin(ang_c), -math.cos(ang_c), 0.0])
        p_mouth = p_root + dvec * (L_mm * .001)
        front_hint = (1.0, 0.0, z_m / .115)
        parts += open_finger_sleeve(p_root, p_mouth, hzr * .001, hxr * .001, hzm * .001, hxm * .001, front_hint)

        # Bold faceted octagonal knuckle guard boss centered dead-on top of its own finger ridge
        # and bridging cleanly onto the dorsal knuckle arch (luvas_punhos_serrados.png!).
        f_frame = aim_matrix(p_root, p_mouth, front_hint)
        f_dors = f_frame[:3, 2]
        kn_pos = p_root + f_dors * (hxr * .001 - .0004) + np.array([0.0, -.0012, 0.0])
        kn_rot = M(kn_pos, (0, -math.degrees(th_k) * 0.34, -90 - curl_deg * 0.52))
        parts += [g.xform(kn_rot) for g in faceted_knuckle_boss(kr_mm)]

    # Three flush anatomical inter-digital web saddles bridging the dorsal-to-palm knuckle
    # septum cleanly between adjacent finger sleeves.
    for i in range(3):
        p0, d0, m0 = finger_roots[i]
        p1, d1, m1 = finger_roots[i + 1]
        z_mid = 0.5 * (p0[2] + p1[2])
        y_mid = 0.5 * (p0[1] + p1[1]) - .0010
        x_d = 0.5 * (d0[0] + d1[0]) - .0050
        x_p = 0.5 * (m0[0] + m1[0]) + .0045
        cx, rx_w = 0.5 * (x_d + x_p), max(.0065, 0.5 * (x_d - x_p))
        parts.append(ellipsoid(c=(cx, y_mid, z_mid), r=(rx_w, .0085, .0036), seg=16, rings=10, slot='inner'))

    # Seamless ergonomic short open fingerless thumb-base sleeve (luvas_punhos_serrados.png &
    # geral_frente_estatua.png): flows organically from the radial thenar pad downward and
    # gently inward toward the palm, ending in a sleek flush beveled open thumb cuff so ONLY
    # the bare distal thumb emerges freely.
    n_ta = kit.dense(52, 24)
    ang_t = np.linspace(0.0, math.tau, n_ta, endpoint=False)
    th_foot = -math.pi * 0.56 + 0.40 * np.cos(ang_t)
    y_foot = -.045 + .020 * np.sin(ang_t)
    P_foot_out = hand_xyz(th_foot, y_foot, T * 0.50)
    P_foot_in = hand_xyz(th_foot, y_foot, T * 0.22)

    mouth_c = np.array([-.016, -.083, .046])
    foot_mean = P_foot_out.mean(0)
    axis_t = mouth_c - foot_mean
    axis_t = axis_t / float(np.linalg.norm(axis_t))
    u_t = np.array([1.0, 0.0, 0.0]); u_t -= np.dot(u_t, axis_t) * axis_t; u_t /= np.linalg.norm(u_t)
    v_t = np.cross(axis_t, u_t); v_t /= np.linalg.norm(v_t)
    if v_t[1] < 0:
        v_t = -v_t
    if np.dot(np.cross(u_t, v_t), axis_t) < 0:
        u_t = -u_t
    r_mo_u, r_mo_v = .0124, .0132
    wall_t = .0025
    ca_t, sa_t = np.cos(ang_t), np.sin(ang_t)
    p_th = np.where(ca_t >= 0.0, 2.5, 2.0)
    su_t = np.sign(ca_t) * (np.abs(ca_t) ** (2.0 / p_th))
    sv_t = np.sign(sa_t) * (np.abs(sa_t) ** (2.0 / p_th))
    P_mouth_out = mouth_c + np.outer(su_t, u_t * r_mo_u) + np.outer(sv_t, v_t * r_mo_v)
    P_mouth_in = mouth_c + np.outer(su_t, u_t * (r_mo_u - wall_t)) + np.outer(sv_t, v_t * (r_mo_v - wall_t))

    def thumb_ring(s, inner=False):
        e = s * s * (3.0 - 2.0 * s)
        P0 = P_foot_in if inner else P_foot_out
        P1 = P_mouth_in if inner else P_mouth_out
        bow = math.sin(math.pi * s) * (np.array([.0028, .0014, .0030]))
        return (1.0 - e) * P0 + e * P1 + bow

    t_rings, t_slots = [], []
    n_ts = kit.dense(16, 8)
    s_vals = np.linspace(0.0, 0.97, n_ts)
    for k, sv in enumerate(s_vals):
        t_rings.append(thumb_ring(sv, inner=False))
        if k > 0:
            t_slots.append('trim' if sv >= 0.84 else 'gold')
    for st in range(1, 6):
        a_lip = math.pi * st / 5.0
        w_out = 0.5 * (1.0 + math.cos(a_lip))
        p_lip = w_out * thumb_ring(0.97, False) + (1.0 - w_out) * thumb_ring(0.97, True) + (.0011 * math.sin(a_lip)) * axis_t
        t_rings.append(p_lip)
        t_slots.append('trim' if st <= 2 else 'inner')
    for sv in np.linspace(0.97, 0.16, max(6, n_ts // 2))[1:]:
        t_rings.append(thumb_ring(sv, inner=True))
        t_slots.append('inner')
    P_floor = thumb_ring(0.16, inner=True)
    floor_c = P_floor.mean(0) + .0016 * axis_t
    V_th = np.vstack(t_rings + [floor_c[None, :]])
    c_floor = len(V_th) - 1
    F_th, S_th = [], []
    for k in range(len(t_rings) - 1):
        sl = t_slots[k]
        r0, r1 = k * n_ta, (k + 1) * n_ta
        for j in range(n_ta):
            jn = (j + 1) % n_ta
            F_th.append((r0 + j, r0 + jn, r1 + jn, r1 + j))
            S_th.append(sl)
    last_r = (len(t_rings) - 1) * n_ta
    for j in range(n_ta):
        jn = (j + 1) % n_ta
        F_th.append((last_r + j, last_r + jn, c_floor))
        S_th.append('inner')
    foot_c = P_foot_out.mean(0)
    V_th = np.vstack([V_th, foot_c[None, :]])
    c_foot = len(V_th) - 1
    for j in range(n_ta):
        jn = (j + 1) % n_ta
        F_th.append((jn, j, c_foot))
        S_th.append('inner')
    parts.append(Geo(V_th, F_th, 'gold', fslot=S_th))
    return parts


def gauntlet():
    """Hand: origin at the wrist, fingers toward -y, back of the hand on +x, thumb toward +z."""
    if kit.PREMIUM and variant.classic():
        return _statue_glove()
    fine = kit.PREMIUM
    geos = []
    geos.append(lathe([(0.044, -0.034), (0.048, -0.03), (0.049, -0.004), (0.046, 0.0), (0.04, 0.0), (0.04, -0.034)], seg=32, closed_profile=True, slot='trim'))
    for y in (-0.008, -0.026):
        geos.append(lathe([(0.049, y - 0.003), (0.053, y), (0.049, y + 0.003), (0.047, y)], seg=32, closed_profile=True, slot='pale'))
    R = 0.042
    radius = interp_c1 if fine else interp
    surf = cylinder(lambda y: radius(y, [-0.12 if fine else -0.11, -0.07, -0.03, 0.0], [0.042, 0.047, 0.046, 0.04]), rz=1.2, R=R, theta0=0.0)
    d = lambda deg: math.radians(deg) * R
    T = 0.006
    ctrl = [(d(28), -0.032, 1), (d(152), -0.032, 1), (d(150), -0.1), (d(120), -0.112), (d(90), -0.108), (d(60), -0.114), (d(30), -0.1)]
    geos += [chased_plate(surf, outline(ctrl), T, [], bevel=0.0022, step=0.003, inner='inner',
                          panel=None if fine else 0.011), _deco(surf, ctrl, T, inset=0.005)]
    if not fine:
        geos.append(plate_rivets(surf, outline(ctrl), 0.012, 0.03, T - 0.001, r=0.0022))
    crest = outline([(d(90), -0.039, 1), (d(115), -0.057), (d(113), -0.082), (d(90), -0.108, 1),
                     (d(68), -0.081), (d(64), -0.058)])
    scroll = spiral(d(90), -0.071, 0.011, 0.0022, 1.28, start=math.pi / 2)
    geos.append(chased_plate(surf, crest, 0.009, [(scroll, 0.0015, 0.0032)], bevel=0.0032,
                             step=0.0015, lift=T - 0.002, slot='trim'))
    spacing = 0.0096 if fine else 0.009
    for k, z in enumerate([3 * spacing, spacing, -spacing, -3 * spacing]):
        L = [0.042, 0.03, 0.024] if k in (1, 2) else [0.036, 0.026, 0.02]
        geos += _finger((0.014, -0.114, z), L, (0.009 if fine else 0.0105) - 0.0008 * abs(k - 1.5), [6, 14, 18])
    thumb = _finger((0.006, 0.0, 0.0), [0.034, 0.028], 0.0115, [0, 18])
    for g in thumb:
        geos.append(g.xform(M((0.004, -0.045, 0.036), (-28, 0, 8))))
    return geos


def thigh():
    """Thigh guard: origin at the hip, knee at y=-0.42; front and outer side covered."""
    R = 0.075
    fine = kit.PREMIUM
    radius = interp_c1 if fine else interp
    surf = cylinder(lambda y: radius(y, [-0.43, -0.38, -0.25, -0.1, 0.0, 0.065 if fine else 0.05],
                                     [0.06, 0.063, 0.075, 0.086, 0.088, 0.09]), rz=1.0, R=R)
    d = lambda deg: math.radians(deg) * R
    T = 0.0065
    ctrl = [
        (d(-65), -0.05), (d(-30), -0.025), (d(30), 0.0), (d(70), 0.03), (d(92), 0.06, 1), (d(118), 0.0),
        (d(158), -0.07, 1), (d(150), -0.3), (d(110), -0.37), (d(40), -0.375), (d(0), -0.398, 1), (d(-40), -0.375), (d(-65), -0.34, 1),
    ]
    geos = _shell(surf, ctrl, T, 0.0036, 0.028, every=0.034)
    # The thigh has an ogee on its outer edge, a recessed front scroll and a flared lip at the hip.
    outer = [(d(-46), -0.056, 1), (d(-14), -0.028), (d(55), -0.001), (d(90), 0.039, 1),
             (d(105), 0.0), (d(112), -0.097), (d(89), -0.180), (d(66), -0.252),
             (d(31), -0.332), (d(0), -0.357, 1), (d(-29), -0.324), (d(-40), -0.186)]
    def muscle(x, y):
        p = surf.fn(x, y)
        swell = bump(x, y, 0.036, -0.116, 0.101, 0.213, 0.018, 2.2 if fine else 1.15)
        p[:, 0] += np.sin(x / R) * swell
        p[:, 2] += np.cos(x / R) * swell
        return p
    front = Surface(muscle)
    seat = 0.0025 if fine else -0.002
    geos.append(chased_plate(front, outline(outer), 0.014 - seat, [], bevel=0.0047, step=0.0026,
                             lift=seat, panel=None if fine else 0.017))
    geos.append(_deco(front, outer, 0.014, inset=0.008, w=0.0020, slot='trim'))
    # the figure's thigh scroll: a tall S from a hook near the hip to an eye above the knee
    if fine:
        geos.append(_casting(front, [(32, -82), (46, -82), (49, -69), (37, -60),
                                     (19, -64), (4, -99), (13, -152), (33, -215),
                                     (24, -256), (6, -279), (-14, -273), (-16, -254),
                                     (-2, -245), (8, -253), (3, -262)], 0.014, 0.0062))
    else:
        geos += _s_scroll(front, (d(30), -0.075), (d(0), -0.268), 0.020, 0.024, 0.014, side=1, w=0.0062, h=0.0058)
    ridge = [(d(40), -0.03, 1), (d(78), -0.026), (d(92), -0.009, 1),
             (d(87), -0.105), (d(70), -0.200), (d(45), -0.264, 1), (d(56), -0.162), (d(67), -0.085)]
    if fine:
        ridge = [(0.061, -0.053, 1), (0.093, -0.041), (0.116, -0.026, 1),
                 (0.105, -0.092), (0.082, -0.158), (0.055, -0.214, 1), (0.070, -0.134), (0.080, -0.073)]
    geos.append(chased_plate(front, outline(ridge), 0.009, [], bevel=0.0032, step=0.0032, lift=0.008, slot='trim'))
    # Outer tasset: a second plate on the side of the thigh, pointed at both ends like the shin guard.
    side = [(d(96), 0.020, 1), (d(124), -0.030), (d(140), -0.120), (d(132), -0.240), (d(112), -0.318, 1),
            (d(100), -0.240), (d(96), -0.120), (d(92), -0.030)]
    vein = spline([(d(104), -0.010), (d(122), -0.080), (d(124), -0.170), (d(114), -0.270)], False, 16)
    geos.append(chased_plate(surf, outline(side), 0.010, [(vein, 0.0028, 0.0040)], bevel=0.0034,
                             step=0.0026, lift=T - 0.002, slot='gold', inner='inner'))
    geos.append(_deco(surf, side, T + 0.0078, inset=0.0058, w=0.0017, h=0.0018, slot='trim'))
    if not fine:
        geos.append(plate_rivets(surf, outline(side), 0.013, 0.05, T + 0.0068, r=0.0026, slot='trim'))
    # knee guard
    knee = lathe([(0, 0), (0.058, 0), (0.064, 0.012), (0.063, 0.026), (0.057, 0.033), (0.037, 0.041), (0, 0.045)], seg=56, rz=0.84, slot='gold')
    geos.append(knee.xform(M((0.0, -0.432, 0.028), (90, 0, 0))))
    move = M((0, -0.432, 0.066), (-10, 0, 0))
    if variant.classic():
        # the statue's knee: a flared plate with two points at the top and a pointed arch
        flare = sym([(0, -0.051, 1), (0.031, -0.034), (0.045, -0.003), (0.037, 0.031),
                     (0.022, 0.054), (0.033, 0.084, 1), (0.014, 0.077), (0, 0.091, 1)])
        bend = Surface(lambda x, y: np.stack([x, y, 0.010 - 4 * x * x - 3.7 * y * y], axis=1))
        cuts = [(spline([(-0.026, -0.030), (-0.022, 0.010), (-0.010, 0.045), (0.0, 0.070)], False, 12), 0.0024, 0.0040),
                (spline([(0.026, -0.030), (0.022, 0.010), (0.010, 0.045), (0.0, 0.070)], False, 12), 0.0024, 0.0040),
                (spline([(0.0, -0.040), (0.0, 0.050)], False, 8), 0.0020, 0.0030)]
        loop = outline(flare)
        geos.append(chased_plate(bend, loop, 0.013, cuts, bevel=0.004, step=0.0018, slot='trim').xform(move))
    else:
        # the EX knee: a tall oval cap with a concentric rim and a scroll in its face
        bend = Surface(lambda x, y: np.stack([x, y, 0.010 - 4.5 * x * x - 3.2 * y * y], axis=1))
        cuts = [(spiral(0.0, 0.004, 0.0045, 0.028, 1.2, start=math.pi * 0.6, sign=1, n=80), 0.0030, 0.0042)]
        loop = ellipse(0.0, 0.006, 0.047, 0.064, n=96)
        geos.append(chased_plate(bend, loop, 0.013, cuts, bevel=0.004, step=0.0018, slot='trim', panel=0.011).xform(move))
    geos.append(plate_rim(bend, loop, 0.0065, 0.0018, 0.002, 0.012, 'gold').xform(move))
    for s in (1, -1):
        pivot = M((0.048 * s, -0.432, 0.013), (0, 0, -90 * s))
        geos.append(lathe([(0, 0), (0.024, 0), (0.026, 0.004), (0.026, 0.011), (0.019, 0.015), (0, 0.015)],
                          seg=32, slot='gold').xform(pivot))
        geos.append(lathe([(0.024, 0.010), (0.024, 0.016), (0.019, 0.018), (0.016, 0.015)],
                          seg=32, closed_profile=True, slot='dark').xform(pivot))
        geos.append(lathe([(0, 0.014), (0.012, 0.014), (0.014, 0.020), (0.01, 0.025), (0, 0.025)],
                          seg=12, slot='trim').xform(pivot))
    return geos


def greave():
    """Greave and boot: origin at the knee, ankle at y=-0.42, sole near y=-0.49, toe toward +z."""
    R = 0.056
    fine = kit.PREMIUM
    radius = interp_c1 if fine else interp
    ends = (-0.45, 0.09) if fine else (-0.43, 0.08)
    surf = cylinder(lambda y: radius(y, [ends[0], -0.4, -0.3, -0.18, -0.08, 0.0, ends[1]],
                                     [0.048, 0.049, 0.054, 0.064, 0.064, 0.06, 0.058]), rz=0.96, R=R)
    d = lambda deg: math.radians(deg) * R
    T = 0.0065
    ctrl = [
        (d(0), 0.085, 1), (d(14), 0.04), (d(40), -0.01), (d(80), -0.02), (d(120), -0.04), (d(150), -0.06, 1),
        (d(150), -0.38, 1), (d(90), -0.405), (d(30), -0.41), (d(0), -0.44, 1), (d(-30), -0.41), (d(-90), -0.405),
        (d(-150), -0.38, 1), (d(-150), -0.06, 1), (d(-120), -0.04), (d(-80), -0.02), (d(-40), -0.01), (d(-14), 0.04),
    ]
    geos = _shell(surf, ctrl, T, 0.0036, 0.028, every=0.034)
    classic = variant.classic()
    if classic:
        # the statue's shin: a keeled plate from the knee to the ankle
        shin = sym([(0, -0.423, 1), (0.026, -0.375), (0.028, -0.310), (0.035, -0.245), (0.048, -0.169),
                    (0.049, -0.099), (0.039, -0.043), (0.025, 0.005), (0, 0.054, 1)])
    else:
        # the EX greave flares wide under the knee and runs slim and plain down to the ankle
        shin = sym([(0, -0.268, 1), (0.020, -0.232), (0.031, -0.192), (0.044, -0.146),
                    (0.058, -0.080), (0.064, -0.030), (0.054, 0.020), (0, 0.058, 1)])

    def keeled(x, y):
        P = surf.fn(x, y)
        if classic and fine:
            # A continuous crown with no crease where the two swells meet.
            P[:, 2] += (0.015 * np.exp(-(x / 0.036)**2 - ((y + 0.139) / 0.117)**2)
                        + 0.010 * np.exp(-(x / 0.026)**2 - ((y + 0.279) / 0.094)**2))
        elif classic:
            P[:, 2] += bump(x, y, 0, -0.145, 0.048, 0.17, 0.016, 1.3)
            P[:, 2] += bump(x, y, 0, -0.27, 0.031, 0.13, 0.011, 1.2)
        else:
            P[:, 2] += bump(x, y, 0, -0.085, 0.060, 0.14, 0.016, 1.3)
        return P
    keel = Surface(keeled)
    seat = 0.002 if fine else -0.004
    geos.append(chased_plate(keel, outline(shin), 0.014 - seat, [], bevel=0.0048, step=0.0025,
                             lift=seat, panel=None if fine else 0.016))
    geos.append(_deco(keel, shin, 0.014, inset=0.008, w=0.0020, h=0.0021))
    # the figure's shin: two mirrored S-scrolls down the keel
    for s in (1, -1):
        if classic and fine:
            geos.append(_casting(keel, [(17, -92), (25, -94), (29, -83), (23, -74),
                                        (13, -77), (7, -101), (10, -142), (20, -191),
                                        (21, -217), (16, -239), (9, -241), (6, -230),
                                        (11, -223)], 0.014, 0.0036, side=s))
        elif classic:
            geos += _s_scroll(keel, (0.022 * s, -0.060), (0.010 * s, -0.300), 0.012, 0.013, 0.014, side=s, w=0.0044, h=0.0044)
        else:
            geos += _s_scroll(keel, (0.030 * s, -0.022), (0.013 * s, -0.172), 0.012, 0.012, 0.014, side=s, w=0.0046, h=0.0046)
    # the calf is armoured too: a back guard of three upright panels with rounded heads
    calf = [(d(140), -0.075, 1), (d(220), -0.075, 1), (d(222), -0.370, 1), (d(180), -0.392), (d(138), -0.370, 1)]
    panels = []
    for a in (166, 194):
        panels.append((spline([(d(a), -0.355), (d(a), -0.150), (d(a), -0.100)], False, 10), 0.0024, 0.0032))
    for a0, a1 in ((142, 166), (166, 194), (194, 218)):
        mid = (a0 + a1) / 2
        panels.append((spline([(d(a0 + 2), -0.105), (d(mid - 6), -0.090), (d(mid), -0.087),
                               (d(mid + 6), -0.090), (d(a1 - 2), -0.105)], False, 12), 0.0022, 0.0030))
    geos.append(chased_plate(surf, outline(calf), 0.010, panels, bevel=0.0032, step=0.0026, lift=T - 0.003,
                             slot='gold', inner='inner', panel=0.010))
    geos.append(_deco(surf, calf, T + 0.0068, inset=0.006, w=0.0018, h=0.0018))
    for s in (1, -1):
        if classic:
            cheek = [(0.045 * s, -0.065, 1), (0.098 * s, -0.047), (0.124 * s, -0.081, 1), (0.111 * s, -0.191),
                     (0.099 * s, -0.26), (0.080 * s, -0.368, 1), (0.060 * s, -0.340), (0.059 * s, -0.232), (0.066 * s, -0.16)]
            leaf = spline([(0.078 * s, -0.335), (0.083 * s, -0.248), (0.104 * s, -0.148),
                           (0.091 * s, -0.100), (0.074 * s, -0.104)], False, 17)
        else:
            # side wings of the flare under the knee; the lower shin stays slim and plain
            cheek = [(0.045 * s, -0.065, 1), (0.098 * s, -0.047), (0.124 * s, -0.081, 1), (0.111 * s, -0.170),
                     (0.094 * s, -0.225), (0.072 * s, -0.272, 1), (0.058 * s, -0.245), (0.058 * s, -0.190), (0.064 * s, -0.14)]
            leaf = spline([(0.072 * s, -0.240), (0.082 * s, -0.188), (0.103 * s, -0.135),
                           (0.091 * s, -0.098), (0.074 * s, -0.102)], False, 17)
        geos.append(chased_plate(surf, outline(cheek), 0.011, [(leaf, 0.0030, 0.0046)],
                                 bevel=0.0040, step=0.0025, lift=0.004, slot='trim'))
        geos.append(_deco(surf, cheek, 0.015, inset=0.007, w=0.0015, h=0.0018, slot='gold'))
    # ankle wings on the outer side, sweeping back
    for k, (L, ang) in enumerate([(0.13, 20), (0.105, 42), (0.08, 64)]):
        for g in feather(L, 0.05, curl=0.12, slot='trim' if k == 0 else 'pale'):
            g.xform(M(r=(0, 90, 0)))  # face outward (+x)
            g.xform(M(r=(-(58 + k * 12), 0, 0)))  # point backward and up
            if fine:
                # Seat the roots together, splay the blades out of each other's planes.
                g.xform(M(r=(0, 5 - 8 * k, 0)))
            geos.append(g.xform(M((0.054 + k * 0.005 if fine else 0.05, -0.34 + k * 0.018, -0.005))))
    return geos


def boot():
    """The sabaton pivots at the ankle when the long hind greaves tilt in Object form."""
    geos = []
    classic = variant.classic()
    # the classic sabaton is rounded; the EX one ends in a long pointed toe
    zc, zr = (0.048, 0.128) if classic else (0.058, 0.140)
    fine = kit.PREMIUM
    # Seat the equator inside the sole instead of laying two caps on the same plane.
    base, rise = (-0.471, 0.065) if fine else (-0.468, 0.062)
    geos.append(ellipsoid((0.0, base, zc), (0.056, rise, zr), seg=kit.dense(96, 36) if fine else 32,
                          rings=kit.dense(48, 20) if fine else 20, top_only=True, slot='gold'))
    if classic:
        foot = [(0.0, -0.06, 1), (0.05, -0.05), (0.058, 0.04), (0.045, 0.13), (0.0, 0.19, 1), (-0.045, 0.13), (-0.058, 0.04), (-0.05, -0.05)]
    else:
        foot = [(0.0, -0.06, 1), (0.05, -0.05), (0.058, 0.04), (0.042, 0.13), (0.018, 0.19), (0.0, 0.228, 1),
                (-0.018, 0.19), (-0.042, 0.13), (-0.058, 0.04), (-0.05, -0.05)]
    if classic and fine:
        foot = sym([(0, -0.084), (0.039, -0.057), (0.059, 0.012), (0.055, 0.106),
                    (0.034, 0.161), (0.0, 0.19)])
    sole = FLAT.wrap(slab(outline(foot), t=0.018, bevel=0.005, step=0.006, slot='trim')).xform(M((0.0, -0.468, 0.0), (90, 0, 0)))
    geos.append(sole)
    def instep(x, z):
        height = rise * np.sqrt(np.clip(1 - (x / 0.056) ** 2 - ((z - zc) / zr) ** 2, 0.008, 1))
        return np.stack([-x, base + height, z], axis=1)

    instep_surface = Surface(instep)
    # Sliding metal sabaton with overlapping steps and an independent toe cap.
    for i in range(4):
        z = 0.028 + i * 0.024
        w = 0.049 - i * 0.003
        lame = [(-w, z, 1), (0, z - 0.014), (w, z, 1), (w * 0.87, z + 0.021),
                (0, z + 0.031, 1), (-w * 0.87, z + 0.021)]
        loop = outline(lame)
        height = 0.011 - i * 0.0012
        if fine:
            # Stagger both sides of the sliding plates, including the hidden seats.
            seat = -0.0008 - i * 0.0008
            height = 0.013 - i * 0.0024
            geos.append(chased_plate(instep_surface, loop, height - seat, [], bevel=0.0023,
                                     step=0.0028, lift=seat))
        else:
            geos.append(chased_plate(instep_surface, loop, height, [], bevel=0.0028, step=0.0028, panel=0.0085))
        geos.append(plate_rim(instep_surface, loop, 0.0055, 0.0014, 0.0015, height - 0.0008))
    if classic:
        cap = [(-0.036, 0.107), (0, 0.121, 1), (0.036, 0.107), (0.027, 0.143),
               (0.014, 0.160), (0, 0.165, 1), (-0.014, 0.160), (-0.027, 0.143)]
    else:
        cap = [(-0.036, 0.107), (0, 0.121, 1), (0.036, 0.107), (0.028, 0.150),
               (0.014, 0.185), (0, 0.214, 1), (-0.014, 0.185), (-0.028, 0.150)]
    if fine:
        geos.append(chased_plate(instep_surface, outline(cap), 0.0078, [], bevel=0.0027,
                                 step=0.0034, lift=-0.004, slot='trim'))
    else:
        geos.append(instep_surface.wrap(slab(outline(cap), t=0.006, bevel=0.0027, step=0.0034, slot='trim')))
    for g in feather(0.07, 0.04, curl=0.1, slot='trim'):
        geos.append(g.xform(M((0.0, -0.44, -0.055 if fine else -0.075), (-60, 0, 0))))
    return [g.xform(M(tuple(-v for v in ANKLE))) for g in geos]
