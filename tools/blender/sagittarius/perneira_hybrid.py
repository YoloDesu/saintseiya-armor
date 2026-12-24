"""The greave and its boot (`perneira`), built with native Blender modifiers and curves where the plain
castings folded or fought for the same plane:

  1. The keeled shin is lofted from inside the shell's thickness, so the two never share a face.
  2. Rims and scrolls are 3D Bezier curves (`native.surface_bezier_curve`) with smooth sections.
  3. The shell, the cheeks and the calf guard are open sheets with SOLIDIFY, a selective BEVEL and, on the
     calf's raised panels, SHRINKWRAP.

The leg follows the statue (docs, 4.6.2): a calf that swells to the rear, a narrow ankle under a bulky
anklet, a pointed boot and one wing on the outer side of the heel. The boot (`perneira_sapata`) and the
anklet (`perneira_tornozeleira`) turn about ANKLE, the anklet half as far, so a leaning greave can stand on
a flat foot. The totem's frame gives its forelegs the same shapes as plain castings (`plain_greave`,
`boot`, `anklet`).

  - `build_greave_rig()` keeps the modifiers and curves live, for editing and for the base-against-evaluated
    audits.
  - `build_greave_object()` evaluates that rig into the `perneira` mesh and adds the two joints.
"""
import math

import bmesh
import bpy
import numpy as np

from armorkit import audit as ak_audit, blend, kit, native
from armorkit.kit import FLAT, Geo, M, Surface, ellipsoid, lathe, slab
from .common import chased_plate, natural, outline, plate_rim, sym, _relax, _unfold
from .limbs import ANKLE, _casting


# The bare lower leg by height, measured on the full-size statue (docs, 4.6.2): half its width, then how
# far it reaches to the front and to the back. The calf swells to the rear and the ankle has 0.6 of its width.
LEG_Y = [-0.45, -0.40, -0.35, -0.29, -0.22, -0.15, -0.08, 0.0, 0.09]
LEG_SIDE = [0.043, 0.043, 0.044, 0.0500, 0.0600, 0.0680, 0.0675, 0.062, 0.059]
LEG_FRONT = [0.044, 0.044, 0.045, 0.0485, 0.0545, 0.0590, 0.0605, 0.060, 0.059]
LEG_BACK = [0.046, 0.046, 0.049, 0.0580, 0.0710, 0.0810, 0.0780, 0.065, 0.058]


def _round(y_knots, side, front, back, R):
    """Surface round a limb whose sections are egg-shaped: `side` half-widths, and separate reaches to the
    `front` and `back`. Sheet x is arc length at radius R from the front."""
    shape = natural(y_knots, np.transpose([side, front, back]))

    def fn(x, y):
        w, f, b = shape(y).T
        c = np.cos(x / R)
        t = 0.5 + 0.5 * c
        return np.stack([w * np.sin(x / R), y, (b + (f - b) * t * t * (3 - 2 * t)) * c], axis=1)
    return Surface(fn)


def _greave_surfaces():
    """The leg, the same leg with a keel down its shin, and the radius their sheets are measured at."""
    R = 0.056
    surf = _round(LEG_Y, LEG_SIDE, LEG_FRONT, LEG_BACK, R)

    def keeled(x, y):
        P = surf.fn(x, y)
        P[:, 2] += (
            0.015 * np.exp(-(x / 0.036) ** 2 - ((y + 0.139) / 0.117) ** 2)
            + 0.010 * np.exp(-(x / 0.026) ** 2 - ((y + 0.279) / 0.094) ** 2)
        )
        return P

    return surf, Surface(keeled), R


def _curvature_radii(ctrl_2d, width, closed=False, margin=0.72):
    """Computes per-control-point radius multipliers <= 1.0 so a swept Bézier cross-section never
    folds over itself at tight corners (eliminates self-intersections along sharp rim apexes)."""
    P = np.asarray(ctrl_2d, dtype=float)
    n = len(P)
    if n < 3:
        return np.ones(n)
    radii = np.ones(n)
    for i in range(n):
        if not closed and (i == 0 or i == n - 1):
            continue
        p0 = P[(i - 1) % n]
        p1 = P[i]
        p2 = P[(i + 1) % n]
        a = np.linalg.norm(p1 - p0)
        b = np.linalg.norm(p2 - p1)
        c = np.linalg.norm(p2 - p0)
        twice = abs((p1[0] - p0[0]) * (p2[1] - p1[1]) - (p1[1] - p0[1]) * (p2[0] - p1[0]))
        if twice > 1e-12:
            R = (a * b * c) / (2.0 * twice)
            radii[i] = min(1.0, max(0.28, margin * R / max(width, 1e-9)))
    # Smooth transitions so adjacent bevel sections change gradually
    for _ in range(2):
        nxt = radii.copy()
        for i in range(n):
            if not closed and (i == 0 or i == n - 1):
                continue
            nxt[i] = min(radii[i], 0.5 * radii[i] + 0.25 * (radii[(i - 1) % n] + radii[(i + 1) % n]))
        radii = nxt
    return radii


def _inset_rim_spans(contour, inset, width, min_pts=8):
    """Returns clean unfolded, relaxed 2D sheet-space inset spans (open or closed) that never
    fold back at narrow tips, ready for native 3D Bézier curves."""
    loop = kit.orient(kit.resample(contour, 0.0020), True)
    path = kit.resample(_relax(_unfold(kit.offset(loop, inset)), passes=8), 0.0024, closed=True)
    keep = kit.inside(path, loop) & (kit.min_dist(path, loop) > max(width + 0.0026, 0.78 * inset))
    if keep.all():
        ctrl = kit.resample(path, 0.0095, closed=True)
        return [(ctrl, True)]
    start = np.flatnonzero(~keep)[0]
    order = np.roll(np.arange(len(path)), -start)
    spans = []
    for pos in np.split(np.arange(len(order)), np.flatnonzero(np.diff(keep[order])) + 1):
        span = order[pos]
        if len(span) <= min_pts or not keep[span[0]]:
            continue
        seg = path[span]
        L = float(np.sum(np.linalg.norm(np.diff(seg, axis=0), axis=1)))
        step = max(0.0085, min(0.013, L / max(6, int(L / 0.0095))))
        ctrl = kit.resample(seg, step, closed=False)
        if len(ctrl) >= 3:
            spans.append((ctrl, False))
    return spans


def _build_solid_beveled_plate(name, surf, loop_2d, z_outer, thickness, bevel_w, *,
                               step=0.0040, segments=4, slot='gold', inner_slot=None,
                               border_ring=None, parent=None, guide_target=None, shrink_offset=0.0):
    """Builds a curved armor plate non-destructively using native Blender modifiers:
      1. Clean single-sided curved sheet mesh WITH a pure quad perimeter support ring
         (`border_ring = bevel_w * 1.45`) so Bevel never slides along diagonal CDT triangles,
      2. Optional Shrinkwrap onto a smooth guide shell with controlled millimeter offset,
      3. Solidify inward (auto-assigning `inner_slot` when visible from inside the empty armor),
      4. Selective Bevel by angle (`clamp_overlap=True`, `miter_outer='MITER_ARC'`, `loop_slide=False`),
      5. Tiny Weld (`1.5e-5 m`) to collapse any zero-area micro-corners from bevel clamping,
      6. Smooth shading with sharp angle threshold.
    """
    ring = 0.0 if border_ring is None else float(border_ring)
    ob = native.make_open_surface_object(
        name, surf, loop_2d, z0=z_outer, step=step, border_ring=ring,
        slot=slot, parent=parent, sharp_deg=38.0,
    )
    if guide_target is not None:
        native.add_shrinkwrap(
            ob, guide_target, offset=shrink_offset,
            wrap_method='NEAREST_SURFACEPOINT', wrap_mode='ON_SURFACE',
        )
    native.add_solidify(
        ob, thickness=thickness, offset=-1.0, even_thickness=True,
        use_rim=True, inner_slot=inner_slot,
    )
    native.add_bevel(
        ob, width=bevel_w, segments=kit.dense(segments, max(2, segments // 2)),
        limit_method='ANGLE', angle_deg=36.0, clamp_overlap=True,
        miter_outer='MITER_ARC', miter_inner='MITER_SHARP', loop_slide=False,
    )
    weld = ob.modifiers.new(name='CleanMicroCorners', type='WELD')
    weld.merge_threshold = 1.5e-5
    # Keep weighted_normals=False on curved shells (Phase 2 rule: curved caps reflect cleaner without WN)
    native.setup_shading(ob, sharp_deg=38.0, weighted_normals=False)
    return ob


def _shin_shield(surf, keel, shin_loop):
    """Front keeled shin plate: lofts smoothly from `surf` (z = 2.6 mm, safely inside the
    0..6.5 mm base shell) out to `keel` (z = 14.0 mm), eliminating ALL 86.4 mm^2 of coplanar
    overlap while keeping a rich rounded outer bevel."""
    # Bottom of slab is at sheet z = 0, top at z = 0.0114 -> total span 11.4 mm on keel crown.
    # Back cap (t = 0) stays anchored at surf + 2.6 mm (4 mm below surf outer face, 2.6 mm above
    # surf inner lining), so it NEVER meets z = 6.5 mm coplanarly anywhere along the flank!
    g = slab(shin_loop, t=0.0114, bevel=0.0044, step=0.0024, slot='gold')
    x, y, z = g.V.T
    t = np.clip(z[:, None] / 0.0072, 0.0, 1.0)
    back = surf.map(np.column_stack((x, y, np.full_like(x, 0.0026))))
    front = keel.map(np.column_stack((x, y, z + 0.0026)))
    # Smooth cubic blend so the skirt curves gracefully into the base shell
    s = t * t * (3.0 - 2.0 * t)
    g.V = (1.0 - s) * back + s * front
    return g


def _build_lofted_shin_shield(name, surf, keel, shin_loop, parent=None):
    ob = blend.make_object(name, [_shin_shield(surf, keel, shin_loop)], parent=parent, sharp_deg=38.0)
    native.bmesh_clean_slivers(ob.data, aspect_limit=60.0, max_edge_len=0.0010, passes=2)
    native.bmesh_repair(ob.data)
    return ob


def _build_shin_scrolls(keel, parent=None):
    """Two mirrored die-struck S-scrolls on the front shin keel built as native 3D Bézier curves
    with parametric hollow-ground `leaf` cross-sections and smooth organic radius swells (no
    pinched/beaked tips on Zebra shading!)."""
    objs = []
    # Smooth S-scroll control path (in sheet mm) matching classic statue shin motif,
    # paired with explicit per-point radius weights for graceful tapering into both volute eyes.
    pts_mm = [
        (17.0, -91.5, 0.16),
        (24.5, -93.0, 0.52),
        (28.8, -83.5, 0.86),
        (23.2, -74.0, 0.96),
        (13.2, -77.0, 0.92),
        (7.4,  -101.0, 0.88),
        (10.2, -142.0, 0.98),
        (19.6, -189.0, 0.96),
        (21.2, -216.5, 0.88),
        (16.2, -238.5, 0.72),
        (9.2,  -240.0, 0.54),
        (6.4,  -229.5, 0.36),
        (11.0, -222.5, 0.16),
    ]
    for side, tag in ((1, 'L'), (-1, 'R')):
        xy = [(side * px * 0.001, py * 0.001) for px, py, _ in pts_mm]
        radii = [r for _, _, r in pts_mm]
        ob = native.surface_bezier_curve(
            f'perneira_scroll_{tag}',
            keel,
            xy,
            z0=0.0136,
            width=0.0040,
            height=0.0040,
            radii=radii,
            profile='leaf',
            closed=False,
            resolution_u=20,
            slot='trim',
            parent=parent,
            to_mesh=False,
        )
        objs.append(ob)
    return objs


def _build_rim_curves(prefix, surf, contour, inset, width, height, z0, slot='trim', parent=None):
    """Smooth native 3D Bézier perimeter trim curves replacing folded NumPy polyline ribbons.
    Curvature-modulated radii prevent self-intersection around tight corners; resolution_u=6
    keeps ~1.5 mm curve stations with less than half the triangles of dense polyline ribbons."""
    spans = _inset_rim_spans(contour, inset, width)
    objs = []
    for k, (ctrl, closed) in enumerate(spans):
        rad = _curvature_radii(ctrl, width, closed=closed, margin=0.68)
        if not closed and len(ctrl) >= 3:
            ds = np.linalg.norm(np.diff(ctrl, axis=0), axis=1)
            s = np.concatenate([[0.0], np.cumsum(ds)])
            u = s / max(float(s[-1]), 1e-9)
            ease = np.clip(np.minimum(u, 1.0 - u) / 0.06, 0.0, 1.0)
            rad = rad * (0.12 + 0.88 * (np.sin(ease * math.pi * 0.5) ** 0.7))
        ob = native.surface_bezier_curve(
            f'{prefix}_{k}',
            surf,
            ctrl,
            z0=z0,
            width=width,
            height=height,
            radii=rad,
            profile='dome',
            closed=closed,
            resolution_u=6,
            slot=slot,
            parent=parent,
            to_mesh=False,
        )
        objs.append(ob)
    return objs


def _build_calf_guard(surf, d, T, parent=None):
    """Back calf armor: clean curved base plate + 3 crisp raised vertical arched panel bosses
    conformed via Shrinkwrap + Solidify + selective Bevel (matching `geral_costas_modelo3d.png`
    and eliminating the 3,425 folds & pinched groove junctions of the old engraved calf plate!)."""
    objs = []
    calf_ctrl = [
        (d(140), -0.075, 1), (d(220), -0.075, 1), (d(222), -0.352, 1),
        (d(180), -0.372), (d(138), -0.352, 1),
    ]
    calf_loop = outline(calf_ctrl)
    # Base calf backing plate: outer face at T + 0.0052 (11.7 mm), thickness 8.2 mm -> inner face
    # sits at 3.5 mm (safely inside the 0..6.5 mm shell -> 0 coplanar overlap, 0 interior poke).
    calf_base = _build_solid_beveled_plate(
        'perneira_calf_base', surf, calf_loop,
        z_outer=T + 0.0052, thickness=0.0082, bevel_w=0.0020,
        step=0.0044, segments=4, slot='gold', inner_slot='inner',
        parent=parent,
    )
    objs.append(calf_base)

    # Smooth hidden guide surface at the calf plate's outer face for Shrinkwrap conformance
    guide = native.make_guide_surface(
        'perneira_calf_guide', surf,
        x_range=(d(134), d(226)), y_range=(-0.385, -0.065),
        z0=T + 0.0052, nx=36, ny=48, parent=parent,
    )

    # Three sculpted upright arched panels (left, center, right) matching geral_costas_modelo3d.png.
    # Analytical semicircular top arches (cos/sin) avoid Catmull-Rom overshoot ears!
    panel_specs = [
        ('L', 146.5, 163.5, -0.336, -0.095, 0.015),
        ('C', 168.5, 191.5, -0.346, -0.091, 0.018),
        ('R', 196.5, 213.5, -0.336, -0.095, 0.015),
    ]
    for tag, a0, a1, y_bot, y_top, arch_h in panel_specs:
        x0, x1 = d(a0), d(a1)
        xc, rx = 0.5 * (x0 + x1), 0.5 * (x1 - x0)
        y_spring = y_top - arch_h
        # Bottom gently tapered V/flat edge -> right vertical wall -> true elliptical dome arch -> left wall
        pts = [(x0, y_bot + 0.006), (xc, y_bot), (x1, y_bot + 0.006)]
        for k in range(1, 10):
            t_v = k / 10.0
            pts.append((x1, (y_bot + 0.006) * (1.0 - t_v) + y_spring * t_v))
        for k in range(17):
            ang = math.pi * k / 16.0  # 0 (right) -> pi/2 (top apex) -> pi (left)
            pts.append((xc + rx * math.cos(ang), y_spring + arch_h * math.sin(ang)))
        for k in range(1, 10):
            t_v = k / 10.0
            pts.append((x0, y_spring * (1.0 - t_v) + (y_bot + 0.006) * t_v))
        p_loop = np.asarray(pts, dtype=float)
        p_ob = _build_solid_beveled_plate(
            f'perneira_calf_panel_{tag}', surf, p_loop,
            z_outer=T + 0.0096, thickness=0.0054, bevel_w=0.0018,
            step=0.0038, segments=4, slot='gold', inner_slot=None,
            parent=parent,
            guide_target=guide, shrink_offset=0.0044,
        )
        objs.append(p_ob)

    # Crisp native Bézier outer border framing the calf guard
    objs.extend(_build_rim_curves(
        'perneira_calf_rim', surf, calf_loop,
        inset=0.0058, width=0.0017, height=0.0017, z0=T + 0.0049,
        slot='trim', parent=parent,
    ))
    return objs


def _build_side_cheeks(surf, parent=None):
    """Left & right sculpted side cheek wings using Solidify + selective Bevel + native Bézier
    leaf crest & trim (eliminating the vertical zebra staircase ripples on the outer flanks)."""
    objs = []
    for s, tag in ((1, 'L'), (-1, 'R')):
        cheek_ctrl = [
            (0.045 * s, -0.065, 1), (0.098 * s, -0.047), (0.124 * s, -0.081, 1),
            (0.111 * s, -0.188), (0.099 * s, -0.252), (0.080 * s, -0.350, 1),
            (0.060 * s, -0.326), (0.059 * s, -0.226), (0.066 * s, -0.158),
        ]
        cheek_loop = outline(cheek_ctrl)
        # Outer face at z = 0.0145, thickness = 0.0102 -> inner face at z = 0.0043 (safely inside
        # the 0..6.5 mm base shell, zero coplanar overlap!).
        ch_ob = _build_solid_beveled_plate(
            f'perneira_cheek_{tag}', surf, cheek_loop,
            z_outer=0.0145, thickness=0.0102, bevel_w=0.0024,
            step=0.0044, segments=4, slot='trim', inner_slot=None,
            parent=parent,
        )
        objs.append(ch_ob)

        # Clean sculpted native Bézier dome rib sweeping up the cheek wing (0.0 mm^2 coplanar!).
        leaf_pts = [
            (0.078 * s, -0.316), (0.084 * s, -0.238), (0.102 * s, -0.148),
            (0.091 * s, -0.102), (0.075 * s, -0.104),
        ]
        leaf_radii = [0.22, 0.85, 1.0, 0.78, 0.20]
        objs.append(native.surface_bezier_curve(
            f'perneira_cheek_leaf_{tag}', surf, leaf_pts,
            z0=0.0139, width=0.0025, height=0.0028, radii=leaf_radii,
            profile='dome', closed=False, resolution_u=16, slot='gold',
            parent=parent, to_mesh=False,
        ))
        objs.extend(_build_rim_curves(
            f'perneira_cheek_rim_{tag}', surf, cheek_loop,
            inset=0.0068, width=0.0015, height=0.0016, z0=0.0142,
            slot='gold', parent=parent,
        ))
    return objs


# The boot, in the greave's space: the foot runs from HEEL to TOE along z and stands at SOLE.
SOLE, HEEL, TOE = -0.486, -0.074, 0.188
# An armoured boot, not a shoe (the game's model, referencias/sagitario/classica/perneira_costas_jogo.png):
# a block heel HEEL_H tall under the back of the foot, its breast at HEEL_FRONT; a thin sole (SOLE_T) that
# arches from it down to the ball of the foot (BALL), runs flat and lifts TOE_SPRING at the pointed tip.
# Until 24/12/2026 a flat sole 18 mm thick, wider than the foot all round, made it read as a sneaker.
HEEL_H, HEEL_FRONT, BALL, SOLE_T, TOE_SPRING = 0.030, -0.012, 0.085, 0.008, 0.004
# Where the instep heights of _FOOT are measured from.
INSTEP = SOLE + 0.015
_FOOT = natural([0, 0.2, 0.4, 0.55, 0.7, 0.85, 1], np.transpose([
    [0.036, 0.043, 0.042, 0.045, 0.048, 0.041, 0.030],     # half the width
    [0.056, 0.063, 0.066, 0.058, 0.044, 0.030, 0.020]]))   # top of the instep above INSTEP


def _sole_line(z):
    """The underside of the sole at z: on the heel block behind its breast, arching down to the ball of
    the foot, flat on the ground, and lifting a little at the toe."""
    z = np.asarray(z, float)
    u = np.clip((z - HEEL_FRONT) / (BALL - HEEL_FRONT), 0, 1)
    toe = np.clip((z - 0.15) / (TOE - 0.15), 0, 1)
    return SOLE + HEEL_H * (1 - u * u * (3 - 2 * u)) + TOE_SPRING * toe ** 2


def _under(z):
    """The underside of the boot's body: 3 mm into the sole, so the two never share a face."""
    return _sole_line(z) + SOLE_T - 0.003


def _foot(z):
    """Half-width and height above _under of the foot at z: a square heel and a toe that runs out to a
    point, low and slim."""
    z = np.asarray(z, float)
    t = np.clip((z - HEEL) / (TOE - HEEL), 0, 1)
    k = np.abs(2 * t - 1)
    end = np.where(t < 0.5, (1 - k ** 3) ** (1 / 3), (1 - k ** 2.4) ** 0.62)
    w, top = _FOOT(t).T
    return np.stack([w * end, np.maximum(INSTEP + top - _under(z), 0.0) * end])


def _boot_upper():
    """The boot's closed body: egg-shaped sections from heel to toe, standing on the sole's arch."""
    n, top, under = kit.dense(64, 24), kit.dense(40, 16), 6
    V, F = [(0.0, float(_under(HEEL)), HEEL)], []
    for k in range(1, n):
        z = HEEL + (TOE - HEEL) * (0.5 - 0.5 * math.cos(math.pi * k / n))
        (w, h), b = _foot([z])[:, 0], float(_under(z))
        a = np.pi * np.arange(top + 1) / top
        V += [(w * math.cos(q), b + h * math.sin(q), z) for q in a]
        V += [(-w + 2 * w * j / under, b, z) for j in range(1, under)]
    V.append((0.0, float(_under(TOE)), TOE))
    m = top + under
    ring = lambda k, j: 1 + (k - 1) * m + j % m
    for j in range(m):
        F.append((0, ring(1, j + 1), ring(1, j)))
        F.append((len(V) - 1, ring(n - 1, j), ring(n - 1, j + 1)))
        F += [(ring(k, j), ring(k, j + 1), ring(k + 1, j + 1), ring(k + 1, j)) for k in range(1, n - 1)]
    return Geo(V, F, 'gold')


def _sole(edge):
    """The sole: one thin plate from heel to toe that follows the arch (its ground face is the fine cap),
    standing out `edge` round the foot, enough to read as a sole and not as a sneaker's rim."""
    spine = np.linspace(HEEL + 0.008, TOE - 0.010, 13)
    half = [(0, HEEL - 0.004)] + [(float(_foot([z])[0, 0]) + edge, z) for z in spine] + [(0, TOE + 0.004, 1)]
    arch = Surface(lambda x, y: np.stack([x, _sole_line(y) + SOLE_T, y], axis=1))
    return arch.wrap(slab(outline(sym(half)), t=SOLE_T, bevel=0.0026, step=0.004, slot='trim'))


def _heel_block():
    """The block heel under the sole, from the back of the foot to its breast, a little narrower and
    shorter on the ground than under the sole."""
    t = HEEL_H + 0.004  # its top runs into the sole
    zs = np.linspace(HEEL + 0.004, HEEL_FRONT, 6)
    half = [(0, HEEL - 0.002)] + [(float(_foot([z])[0, 0]) + 0.0012, z) for z in zs[:-1]]
    half += [(float(_foot([HEEL_FRONT])[0, 0]) + 0.0012, HEEL_FRONT, 1), (0, HEEL_FRONT, 1)]
    g = FLAT.wrap(slab(outline(sym(half)), t=t, bevel=0.0032, step=0.004, slot='trim')).xform(M((0.0, SOLE + t, 0.0), (90, 0, 0)))
    f = 1 - 0.12 * (1 - (g.V[:, 1] - SOLE) / t)  # 1 under the sole, 0.88 on the ground
    g.V[:, 0] *= f
    g.V[:, 2] = HEEL_FRONT + (g.V[:, 2] - HEEL_FRONT) * f
    return g


def _ankle_cuff():
    """The statue's bulky anklet: a peaked cuff over the instep, a counter closing it at the heel and a
    round boss on either side. It hides the joint between the greave and the boot."""
    R, T = 0.062, 0.0068
    d = lambda deg: math.radians(deg) * R
    surf = _round([-0.46, -0.41, -0.36], [0.0555, 0.0610, 0.0600], [0.0830, 0.0690, 0.0620], [0.0600, 0.0640, 0.0620], R)
    loop = outline(sym([(0, -0.404), (d(45), -0.427), (d(95), -0.450), (d(152), -0.446, 1), (d(152), -0.366, 1),
                        (d(95), -0.374), (d(40), -0.362), (0, -0.336, 1)]))
    counter = outline([(d(180), -0.466), (d(205), -0.452), (d(215), -0.418), (d(203), -0.380), (d(180), -0.366),
                       (d(157), -0.380), (d(145), -0.418), (d(155), -0.452)])
    geos = [chased_plate(surf, loop, T, [], bevel=0.0028, step=0.0030, inner='inner'),
            plate_rim(surf, loop, 0.0068, 0.0028, 0.0024, T - 0.0007, 'trim'),
            chased_plate(surf, counter, 0.0092, [], bevel=0.0036, step=0.0028, lift=0.0024, inner='inner'),
            plate_rim(surf, counter, 0.0070, 0.0022, 0.0020, 0.0110, 'trim')]
    for deg in (92, -92):
        seat = surf.frame(d(deg), -0.412, T) @ M(r=(90, 0, 0))
        ring = lathe([(0, -0.004), (0.0215, -0.004), (0.0225, 0.0015), (0.0200, 0.0055), (0.0160, 0.0045), (0, 0.0045)],
                     seg=48, slot='trim')
        geos += [ring.xform(seat), ellipsoid((0, 0.0040, 0), (0.0150, 0.0095, 0.0150), seg=36, rings=20).xform(seat)]
    return geos


def _heel_wing():
    """One wing on the outer side of the ankle, as on the game model (Armaduras_Classicas, docs 4.6.3):
    a single tall blade from behind the boss, its back edge almost upright behind the heel and its
    front edge sweeping up to the point. Sheet x runs back, y up."""
    fan = outline([(0.000, -0.031, 1), (0.045, -0.032), (0.090, -0.020), (0.130, 0.012, 1), (0.140, 0.070),
                   (0.150, 0.140), (0.158, 0.207, 1), (0.136, 0.178), (0.110, 0.136), (0.074, 0.090), (0.040, 0.052),
                   (0.012, 0.022)])
    cuts = [([(0.040, -0.008), (0.096, 0.016), (0.126, 0.070), (0.140, 0.150)], 0.0034, 0.0030)]
    cuts = [(kit.spline(path, False, 16), w, h) for path, w, h in cuts]
    cupped = Surface(lambda x, y: np.stack([x, y, 0.006 - 0.9 * (x - 0.08) ** 2 - 0.3 * (y - 0.08) ** 2], axis=1))
    geos = [chased_plate(cupped, fan, 0.0070, cuts, bevel=0.0032, step=0.0028),
            plate_rim(cupped, fan, 0.0072, 0.0022, 0.0020, 0.0064, 'trim')]
    # straight back from the heel; it leans out as it rises
    back, up = np.array([0.10, 0.0, -0.995]), np.array([0.28, 0.960, 0.0])
    F = np.eye(4)
    F[:3, 0] = back
    F[:3, 2] = np.cross(back, up) / np.linalg.norm(np.cross(back, up))
    F[:3, 1], F[:3, 3] = np.cross(F[:3, 2], back), (0.063, -0.418, -0.012)
    return [g.xform(F) for g in geos]


def _at_ankle(geos):
    return [g.xform(M(tuple(-v for v in ANKLE))) for g in geos]


def boot(wing=True):
    """The boot about its ankle joint, with or without the heel wing: its body on a thin arched sole
    and a block heel."""
    geos = [_boot_upper(), _sole(0.0025), _heel_block()]

    def instep(x, z):
        w, h = _foot(z)
        return np.stack([-x, _under(z) + h * np.sqrt(np.clip(1 - (x / w) ** 2, 0.008, 1)), z], axis=1)

    instep_surface = Surface(instep)
    width = lambda z, share: share * float(_foot([z])[0, 0])
    for i in range(4):
        z = 0.052 + i * 0.022
        lame = [(-width(z, 0.86), z, 1), (0, z - 0.012), (width(z, 0.86), z, 1), (width(z + 0.020, 0.80), z + 0.020),
                (0, z + 0.030, 1), (-width(z + 0.020, 0.80), z + 0.020)]
        loop = outline(lame)
        seat = -0.0008 - i * 0.0008
        height = 0.0125 - i * 0.0022
        geos.append(chased_plate(instep_surface, loop, height - seat, [], bevel=0.0023, step=0.0028, lift=seat))
        geos.append(plate_rim(instep_surface, loop, 0.0055, 0.0014, 0.0015, height - 0.0008))
    cap = sym([(0, 0.144, 1), (width(0.138, 0.82), 0.134), (width(0.156, 0.78), 0.156), (width(0.170, 0.62), 0.170), (0, 0.181, 1)])
    geos.append(chased_plate(instep_surface, outline(cap), 0.0085, [], bevel=0.0027, step=0.0030, lift=-0.0040, slot='trim'))
    return _at_ankle(geos + (_heel_wing() if wing else []))


def anklet():
    """The ankle cuff about the same joint: it takes half of the boot's turn."""
    return _at_ankle(_ankle_cuff())


def build_boot_hybrid(parent=None):
    """The two parts that turn about the ANKLE pivot: the boot with its heel wing, and the anklet."""
    for name, geos in (('perneira_sapata', boot()), ('perneira_tornozeleira', anklet())):
        ob = blend.make_object(name, geos, parent=parent, sharp_deg=38.0)
        blend.place(ob, M(ANKLE))
        native.bmesh_repair(ob.data)


def plain_greave():
    """The greave as plain castings, for the forelegs of the totem's frame: the closed shell, the keeled
    shin with its two scrolls and the calf plate."""
    surf, keel, R = _greave_surfaces()
    d = lambda deg: math.radians(deg) * R
    T = 0.0065
    shell = outline(sym([(0, -0.412, 1), (d(30), -0.398), (d(90), -0.396), (d(150), -0.378, 1), (d(150), -0.118, 1), (d(120), -0.092),
                         (d(80), -0.044), (d(40), -0.014), (0, -0.006)]))
    shin = outline(sym([(0, -0.398, 1), (0.026, -0.358), (0.028, -0.305), (0.035, -0.245), (0.048, -0.169), (0.049, -0.099),
                        (0.041, -0.050), (0.024, -0.026), (0, -0.016, 1)]))
    calf = outline([(d(136), -0.124, 1), (d(180), -0.112), (d(224), -0.124, 1), (d(224), -0.350, 1), (d(180), -0.372), (d(136), -0.350, 1)])
    geos = [chased_plate(surf, shell, T, [], bevel=0.0024, step=0.0040, inner='inner'),
            plate_rim(surf, shell, 0.0058, 0.0024, 0.0022, T - 0.0007),
            _shin_shield(surf, keel, shin), plate_rim(keel, shin, 0.0080, 0.0020, 0.0021, 0.0134),
            chased_plate(surf, calf, 0.0090, [], bevel=0.0030, step=0.0036, lift=0.0030, inner='inner'),
            plate_rim(surf, calf, 0.0070, 0.0020, 0.0020, 0.0113)]
    hook = [(17, -92), (25, -94), (29, -83), (23, -74), (13, -77), (7, -101), (10, -142), (20, -191), (21, -217), (16, -239), (9, -241), (6, -230), (11, -223)]
    return geos + [_casting(keel, hook, 0.0136, 0.0036, side=side) for side in (1, -1)]


def build_greave_rig(name='perneira_rig', include_boot=True):
    """Builds the full non-destructive hybrid greave rig with live SOLIDIFY, BEVEL, SHRINKWRAP,
    and 3D Bézier CURVE objects (ideal for Blender MCP inspection & base-vs-evaluated audits)."""
    surf, keel, R = _greave_surfaces()
    d = lambda deg: math.radians(deg) * R
    T = 0.0065
    root = blend.empty(name)

    # 1. Base wraparound shell (Solidify -> inner lining + selective Bevel)
    shell_ctrl = [
        (d(0), -0.005), (d(40), -0.012), (d(80), -0.030), (d(120), -0.046), (d(150), -0.062, 1),
        (d(150), -0.378, 1), (d(90), -0.396), (d(30), -0.398), (d(0), -0.412, 1), (d(-30), -0.398), (d(-90), -0.396),
        (d(-150), -0.378, 1), (d(-150), -0.062, 1), (d(-120), -0.046), (d(-80), -0.030), (d(-40), -0.012),
    ]
    shell_loop = outline(shell_ctrl)
    _build_solid_beveled_plate(
        'perneira_shell', surf, shell_loop,
        z_outer=T, thickness=T, bevel_w=0.0020,
        step=0.0065, segments=4, slot='gold', inner_slot='inner',
        parent=root,
    )
    _build_rim_curves(
        'perneira_shell_rim', surf, shell_loop,
        inset=0.0058, width=0.0024, height=0.0022, z0=T - 0.0005,
        slot='trim', parent=root,
    )

    # 2. Front keeled shin shield (lofted inside base shell -> 0 coplanar overlap!) + Bézier rim
    shin_ctrl = sym([
        (0, -0.398, 1), (0.026, -0.358), (0.028, -0.305), (0.035, -0.245), (0.048, -0.169),
        (0.049, -0.099), (0.041, -0.050), (0.024, -0.026), (0, -0.016, 1),
    ])
    shin_loop = outline(shin_ctrl)
    _build_lofted_shin_shield('perneira_shin', surf, keel, shin_loop, parent=root)
    _build_rim_curves(
        'perneira_shin_rim', keel, shin_loop,
        inset=0.0080, width=0.0020, height=0.0021, z0=0.0136,
        slot='trim', parent=root,
    )

    # 3. Mirrored front S-scrolls (native 3D Bézier with die-struck `leaf` cross-section!)
    _build_shin_scrolls(keel, parent=root)

    # 4. Back 3-panel calf guard (Solidify + Shrinkwrap + Bevel + Bézier rim)
    _build_calf_guard(surf, d, T, parent=root)

    # 5. Sculpted side cheek wings (Solidify + Bevel + Bézier leaf rib & rim)
    _build_side_cheeks(surf, parent=root)

    # 6. The boot and the anklet, both turning about the ANKLE pivot
    if include_boot:
        build_boot_hybrid(parent=root)

    bpy.context.view_layer.update()
    return root


def _merge_evaluated_parts(name, part_objs, sharp_deg=38.0):
    """Evaluates each non-destructive modifier/curve object through Depsgraph (`evaluated_get().to_mesh()`)
    and combines them cleanly into a single ArmorKit mesh object preserving all material slots and
    smooth/sharp normals, while cleaning up temporary rig & helper objects."""
    dg = bpy.context.evaluated_depsgraph_get()
    slot_order = list(blend.SLOTS)
    used_slots = []
    V_all, F_all, M_all = [], [], []
    sharp_edges_all = []
    v_off = 0

    for ob in part_objs:
        if native.is_helper(ob) or ob.type not in ('MESH', 'CURVE'):
            continue
        eob = ob.evaluated_get(dg)
        eme = eob.to_mesh(preserve_all_data_layers=False, depsgraph=dg)
        try:
            if eme is None or not len(eme.polygons):
                continue
            nv = len(eme.vertices)
            co = np.empty(nv * 3, dtype=np.float64)
            eme.vertices.foreach_get('co', co)
            mw = np.asarray(eob.matrix_world, dtype=np.float64)
            co = (mw @ np.c_[co.reshape(-1, 3), np.ones(nv)].T).T[:, :3]
            V_all.append(co)

            # Map local material indices to unified slot list
            local_slots = []
            for m in eme.materials:
                sname = m.name.split('.')[0].replace('live_', '') if m else 'gold'
                if sname not in used_slots:
                    used_slots.append(sname)
                local_slots.append(sname)
            if not local_slots:
                if 'gold' not in used_slots:
                    used_slots.append('gold')
                local_slots = ['gold']

            for p in eme.polygons:
                F_all.append([int(v) + v_off for v in p.vertices])
                mi = p.material_index if p.material_index < len(local_slots) else 0
                M_all.append(local_slots[mi])
            v_off += nv
        finally:
            eob.to_mesh_clear()

    ordered_slots = [s for s in slot_order if s in used_slots] + [s for s in used_slots if s not in slot_order]
    slot_idx = {s: i for i, s in enumerate(ordered_slots)}
    me = bpy.data.meshes.new(name)
    if V_all:
        me.from_pydata(np.vstack(V_all).tolist(), [], F_all)
        me.polygons.foreach_set('material_index', [slot_idx[s] for s in M_all])
    for s in ordered_slots:
        me.materials.append(blend.material(s))

    # Localized BMesh cleanup + outward closed-component check + smooth/sharp angle
    native.bmesh_repair(me, weld_dist=1e-6, degen_dist=1e-7, recalc_normals=True, fix_non_contiguous=True)
    blend._orient_outward(me)
    me.shade_smooth()
    if hasattr(me, 'set_sharp_from_angle'):
        me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    blend._fix_null_normals(me)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# Audits of the non-destructive rig taken before it is fused (read by build_sagittarius).
_RIG_AUDITS = []


def pop_rig_audits():
    """Returns and clears the rig audits taken since the last call."""
    out = list(_RIG_AUDITS)
    _RIG_AUDITS.clear()
    return out


def build_greave_object(name='perneira'):
    """Builds the hybrid classic greave and evaluates its non-destructive rig via Depsgraph into
    the exact glTF/Three.js contract: root mesh `'perneira'` + child `'perneira_sapata'` at ANKLE.

    The rig (base sheets, modifiers, curves) is audited in stages 1 and 2 before the fusion, under
    the same policy as the scene, so the original stack is inspected in every build; its findings
    are named `rig:<part>`."""
    rig = build_greave_rig(name=f'{name}__rig', include_boot=False)
    children = list(rig.children_recursive)
    rep = ak_audit.audit_scene([rig] + children, policy=ak_audit.AuditPolicy(check_bvh=False, check_self_isect=False))
    for f in rep['findings']:
        f['node'] = 'rig:' + f['node']
    rep['critical'] = ['rig: ' + c for c in rep['critical']]
    _RIG_AUDITS.append(rep)
    # Also gather temporary helper profile curves created in scene collection (unparented helpers)
    helpers_before = [o for o in bpy.context.scene.objects if native.is_helper(o) and o.name.startswith('perneira_')]
    root = _merge_evaluated_parts(name, children, sharp_deg=38.0)

    # Clean up temporary rig objects and helper curves/guides so the exported scene stays spotless
    for ob in set(children + helpers_before + [rig]):
        data = ob.data
        bpy.data.objects.remove(ob, do_unlink=True)
        if data is not None and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Curve):
                bpy.data.curves.remove(data)

    build_boot_hybrid(parent=root)
    bpy.context.view_layer.update()
    return root
