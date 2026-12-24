"""The classic Virgo cloth's pieces, shapes first (docs/pipeline-das-armaduras.md, 4.12).

Each plate is cut from its measured outline and wrapped on its measured surface (surfaces.py), its inner
face `t` under the measurement so the outer face keeps the reference's. The glove and the boot are closed
lofts of the measured sections; the helmet, which the game model leaves out, is drawn from the figure of
the object form and the anime (a closed cap on the measured head, two horns and long side guards).

Every piece is built in its own frame (surfaces.FRAMES): the trunk's plates from the chest joint, the
belt and the skirt from the waist, the helmet from the middle of the head, each limb guard from its upper
joint with -y down the bone. The right-side pieces are the left ones mirrored by the viewer.
"""
import math

import numpy as np

from armorkit import kit
from armorkit.kit import Geo, M

from . import surfaces as sf

STEP = 0.004  # outline sampling of the plates
BEVEL = 0.0026
# cap points this close to a side are dropped: the limb guards' measured outlines run dead straight up
# the seam of their window, and a grid point on that line splits it and cracks the cap against the bevel
EDGE_GAP = 0.0016


def plate(surface, frame, loop, t, holes=(), inset=None, lift=0.0, radius=None, bevel=BEVEL, slot='gold', clear=None):
    """A plate cut from `loop` (sheet coordinates of `surface`) and wrapped on it, in `frame`.
    Its inner face lies `inset` (default t) under the measurement, minus `lift` (surfaces.surface: clear)."""
    surf = sf.surface(surface, frame, inset=(t if inset is None else inset) - lift, radius=radius, clear=clear)
    g = kit.slab(loop, holes=holes, t=t, bevel=min(bevel, t * 0.45), step=STEP, slot=slot, inner='inner', edge_gap=EDGE_GAP)
    return surf.wrap(g)


def measured(piece, frame, t, lo=None, hi=None, **kw):
    """A plate on its measured outline, cut at sheet y `lo` / `hi` where it would run into the next piece."""
    loop, holes = sf.outline(piece)
    if lo is not None or hi is not None:
        loop = sf.clip(loop, lo=lo, hi=hi)
    return plate(sf.DATA['pieces'][piece]['surface'], frame, loop, t, holes, **kw)


# ---------------------------------------------------------------- trunk

# the cuirass ends under the belt, above the tops of the skirt's flaps
CUIRASS_LO = -0.19


def chest():
    return [measured('peitoral', 'tronco', 0.007, lo=CUIRASS_LO)]


def back():
    return [measured('dorsal', 'tronco', 0.007, lo=CUIRASS_LO)]


def shoulder():
    """The pauldron: a broad wing over the shoulder that runs down into its half of the V on the chest and
    on the back, lifted clear of the cuirass under it."""
    # cut short of the middle, where the two halves of the V meet, and kept 6 mm clear of the cuirass
    return [measured('ombreira', 'tronco', 0.008, hi=-0.003, lift=0.002, clear=('tronco', 0.006))]


def shoulder_cap():
    """The cap on the top of the arm, under the pauldron."""
    return [measured('calota', 'tronco', 0.006, clear=('tronco', 0.006))]


# ---------------------------------------------------------------- waist

BELT = (0.112, 0.160)  # the band's height over the waist joint
BELT_LIFT = 0.010  # its inner face over the measurement: clear of the cuirass and the skirt under it


def belt():
    """A band round the top of the skirt, over the bottom of the cuirass, with the bow-shaped buckle of the
    front flap and a gem in its middle."""
    f = sf.field('cinto')
    lo, hi = BELT
    a0, a1 = math.radians(-178.5), math.radians(178.5)
    band = np.array([[a0 * f.R0, lo], [a1 * f.R0, lo], [a1 * f.R0, hi], [a0 * f.R0, hi]])
    parts = [plate('cinto', 'quadril', band, 0.005, lift=BELT_LIFT)]
    # the buckle: the front flap above the band's lower edge, on the band
    loop, _ = sf.outline('saiote_frente')
    top = sf.clip(loop, lo=lo + 0.012)
    buckle = sf.surface('cinto', 'quadril', inset=-0.0105)
    g = kit.slab(top, t=0.004, bevel=0.0016, step=0.003, slot='trim', edge_gap=EDGE_GAP)
    parts.append(buckle.wrap(g))
    parts += kit.gem_on(buckle, 0.0, 0.142, 0.004, r=0.011, h=0.008, seg=10)
    return parts


def under_belt(t, inset):
    """Radius of a skirt flap tucked under the belt: from 3 cm below the band, eased in until the flap's
    outer face runs 6 mm inside the band's inner face (the skirt and the belt share the waist's axis; the
    band's inner cap is coarse in the lite copy and sags between its points)."""
    belt = sf.field('cinto')
    room = BELT_LIFT - 0.005 - 0.006 + inset - t

    def radius(theta, h, r):
        w = np.clip((h - (BELT[0] - 0.03)) / 0.03, 0.0, 1.0)
        w = w * w * (3 - 2 * w)
        return r + w * (np.minimum(r, belt.radius(theta, h) + room) - r)
    return radius


def skirt():
    """Four flaps: the front one pointed between the legs, a broad one over each hip with two points at its
    hem, and a pointed one at the back. Their tops go under the belt."""
    cut = BELT[0] + 0.018
    parts = []
    flap = lambda surface, loop, inset: plate(surface, 'quadril', sf.clip(loop, hi=cut, square=0.012), 0.006,
                                              inset=inset, radius=under_belt(0.006, inset))
    front, _ = sf.outline('saiote_frente')
    parts.append(flap('saiote_frente', front, 0.006))
    side, _ = sf.outline('saiote_lado')
    left = flap('saiote_lado', side, 0.004)
    parts += [left, left.copy().mirror_x()]
    rear, _ = sf.outline('saiote_tras')
    parts.append(flap('saiote_tras', rear, 0.003))
    return parts


# ---------------------------------------------------------------- limbs

def upper_arm():
    """Round the arm above the elbow, rising to a point up the outside of the arm."""
    # cut above the elbow, where the forearm guard begins, and short of the pauldron's underside
    return [measured('bracal', 'bracal', 0.005, lo=-0.200, hi=-0.020)]


def forearm():
    return [measured('bracelete', 'bracelete', 0.005, hi=-0.012)]


def thigh():
    """From the middle of the thigh to over the knee, rising to a point at the front."""
    # it ends where the greave's kneecap begins
    return [measured('coxal', 'coxal', 0.006, lo=-0.32)]


def greave():
    """From over the knee, with its kneecap, down to the ankle."""
    return [measured("perneira", "perneira", 0.006)]


def _ring_faces(n_rows, n_cols, off=0):
    F = []
    for i in range(n_rows - 1):
        for j in range(n_cols):
            a, b = off + i * n_cols + j, off + i * n_cols + (j + 1) % n_cols
            F.append((a, b, b + n_cols, a + n_cols))
    return F


def loft(name, frame, h0, h1, t, cap0, cap1, radius=None, cols=64, step=0.004):
    """A closed shell lofted through the measured sections of `name` from station h0 to h1, closed by a
    dome of length cap (m) at either end, or left open (cap None) with a rim `t` thick and a short
    lining inside. radius(theta, h, r) reshapes the sections."""
    f = sf.field(name)
    fr = sf.FRAMES[frame] if isinstance(frame, str) else frame
    th = np.linspace(0, 2 * math.pi, cols, endpoint=False)
    n = max(3, int(abs(h1 - h0) / step) + 1)
    hs = np.linspace(h0, h1, n)
    sign = 1.0 if h1 > h0 else -1.0

    def section(h, shrink=1.0, dr=0.0):
        r = f.radius(th, np.full_like(th, h))
        if radius is not None:
            r = radius(th, np.full_like(th, h), r)
        # shrink toward the section's centre (a dome closing the end)
        P = f.point(th, np.full_like(th, h), r - dr)
        c = P.mean(axis=0)
        return fr.local(c + (P - c) * shrink)

    rows = []

    def dome(h_end, length, outward):
        k = 7
        out = []
        for i in range(1, k + 1):
            a = (math.pi / 2) * i / k
            hh = h_end + outward * length * math.sin(a)
            out.append(section(h_end, max(math.cos(a), 0.04)) + (fr.local(f.point([0], [hh], [0])) - fr.local(f.point([0], [h_end], [0])))[0])
        return out

    if cap0:
        rows += dome(h0, cap0, -sign)[::-1]
    rows += [section(h) for h in hs]
    if cap1:
        rows += dome(h1, cap1, sign)
    V = list(np.vstack(rows))
    F = _ring_faces(len(rows), cols)
    # close the ends: a fan to the tip of a dome, or a rim and lining on an open end
    for end, cap, idx in ((0, cap0, 0), (1, cap1, len(rows) - 1)):
        ring = [idx * cols + j for j in range(cols)]
        if cap:
            c = len(V)
            V.append(np.asarray(rows[idx]).mean(axis=0))
            for j in range(cols):
                a, b = ring[j], ring[(j + 1) % cols]
                F.append((c, b, a) if end == 0 else (c, a, b))
        else:
            h = h0 if end == 0 else h1
            inward = sign if end == 0 else -sign
            inner = [section(h, dr=t), section(h + inward * 0.018, dr=t)]
            base = len(V)
            V += list(np.vstack(inner))
            lining = [ring, [base + j for j in range(cols)], [base + cols + j for j in range(cols)]]
            for r0, r1 in zip(lining, lining[1:]):
                for j in range(cols):
                    a, b, c2, d = r0[j], r0[(j + 1) % cols], r1[(j + 1) % cols], r1[j]
                    F.append((a, b, c2, d) if end == 1 else (d, c2, b, a))
            c = len(V)
            V.append(np.asarray(inner[1]).mean(axis=0))
            last = lining[-1]
            for j in range(cols):
                a, b = last[j], last[(j + 1) % cols]
                F.append((c, a, b) if end == 1 else (c, b, a))
    return Geo(np.array(V), F, 'gold')


def gauntlet():
    """The glove: the measured hand, closed over the fingertips, open at the wrist."""
    # from just under the wrist, where the forearm guard ends
    return [loft('manopla', 'manopla', -0.006, -0.128, 0.004, None, 0.016)]


ANKLE_TOP = 0.052  # how far the closed boot rises over the foot's axis (the greave comes down to it)


def boot():
    """The boot: heel block, arch and pointed toe as measured, closed at the heel and at the toe and over the
    instep, under the greave's lower edge. Built from the ankle, its pivot."""
    def radius(th, h, r):
        top = np.cos(th) > 0.2  # the upper half reads the leg rising out of the boot: keep it under the greave
        return np.where(top, np.minimum(r, ANKLE_TOP / np.maximum(np.cos(th), 0.2) ** 0.5), r)
    # past -0.24 the reference only covers the sole of the toe (the rest of the field is filled in): the toe
    # closes there, toward the low centre of the last section
    return [loft('bota', 'bota', -0.03, -0.240, 0.004, 0.016, 0.05, radius=radius)]


# ---------------------------------------------------------------- helmet

def spline3(ctrl, samples=10):
    """Open Catmull-Rom through 3D points (kit.spline is 2D)."""
    P = np.asarray(ctrl, float)
    out = []
    for i in range(len(P) - 1):
        p0 = P[i - 1] if i > 0 else 2 * P[0] - P[1]
        p3 = P[i + 2] if i + 2 < len(P) else 2 * P[-1] - P[-2]
        for k in range(samples):
            out.append(kit._cr(p0, P[i], P[i + 1], p3, k / samples))
    out.append(P[-1])
    return np.array(out)


CAP_R = 0.119  # the hair at the back flows away from the head: the cap keeps to the skull


def _cap_radius(th, psi, r):
    return np.minimum(r, CAP_R) + 0.004


def helmet():
    f = sf.field('cabeca')
    sheet = lambda th, psi: (math.radians(th) * f.R0, math.radians(psi) * f.R0)
    parts = []
    cap = [sheet(*p) for p in (
        (0, 0), (5, 12), (11, 34), (20, 58), (28, 76), (60, 79), (110, 79), (150, 74), (166, 52), (174, 24),
        (176, 0), (174, -24), (166, -52), (150, -74), (110, -79), (60, -79), (28, -76), (20, -58), (11, -34),
        (5, -12))]
    parts.append(plate('cabeca', 'cabeca', kit.spline(cap, True, 8), 0.005, inset=0.0, radius=_cap_radius))
    # a ridge up the middle, from the brow to the crown, and the gem on the brow
    ridge = [sheet(*p) for p in ((3, 0), (30, 5.5), (95, 4.5), (110, 0), (95, -4.5), (30, -5.5))]
    on_cap = sf.surface('cabeca', 'cabeca', inset=-0.005, radius=_cap_radius)
    parts.append(on_cap.wrap(kit.slab(kit.spline(ridge, True, 8), t=0.004, bevel=0.0016, step=0.003, edge_gap=EDGE_GAP)))
    parts += kit.gem_on(on_cap, *sheet(15, 0), 0.004, r=0.0105, h=0.008, seg=10)
    # two horns from the top of the brow, up and out, the tips turning in
    for side in (1, -1):
        root = on_cap.fn(np.array([sheet(46, -24 * side)[0]]), np.array([sheet(46, -24 * side)[1]]))[0]
        ctrl = np.array([root - (0.010 * side, 0.006, 0.004), root, root + (0.038 * side, 0.028, 0.008),
                         root + (0.090 * side, 0.080, 0.004), root + (0.122 * side, 0.142, -0.004),
                         root + (0.124 * side, 0.200, -0.012), root + (0.098 * side, 0.246, -0.018)])
        path = spline3(ctrl, 10)
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
        r = 0.0175 * (1 - 0.85 * (L / L[-1]) ** 0.8)
        parts.append(kit.tube(path, r, sides=14, ellip=(1.0, 0.75), up=(0, 0, 1)))
    # long guards down the sides of the face, flaring a little to the jaw
    for side in (1, -1):
        def fn(x, y):
            th = x / 0.13
            r = 0.129 + np.maximum(0.0, -0.02 - y) * 0.16
            return np.stack([r * np.sin(th), y, r * np.cos(th)], axis=1)
        guard = kit.Surface(fn)
        out = [(math.radians(a) * 0.13, h) for a, h in (
            (54, 0.046), (88, 0.052), (120, 0.040), (116, -0.02), (106, -0.09), (96, -0.118), (84, -0.112),
            (76, -0.07), (66, -0.01), (56, 0.02))]
        if side == -1:
            out = [(-x, y) for x, y in out[::-1]]
        parts.append(guard.wrap(kit.slab(kit.spline(out, True, 8), t=0.005, bevel=0.0022, step=STEP, inner='inner', edge_gap=EDGE_GAP)))
    return parts
