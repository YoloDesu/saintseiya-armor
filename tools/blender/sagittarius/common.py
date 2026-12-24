"""Shared measurements and surfaces for the Sagittarius cloth (three.js space, metres).
Joint positions match src/app/cloths/sagittarius/model/sagittarius.model.ts so the web poses fit."""
import math

import numpy as np

from armorkit import kit
from armorkit.kit import Surface, coarse, inside, merge, min_dist, offset, orient, resample, ribbon, slab, spline, stud_geo


def interp(x, xs, ys):
    """Smooth 1D Catmull-Rom interpolation (clamped)."""
    xs = np.asarray(xs, float)
    ys = np.asarray(ys, float)
    x = np.clip(np.asarray(x, float), xs[0], xs[-1])
    i = np.clip(np.searchsorted(xs, x) - 1, 0, len(xs) - 2)
    t = (x - xs[i]) / (xs[i + 1] - xs[i])
    p0 = ys[np.maximum(i - 1, 0)]
    p1 = ys[i]
    p2 = ys[i + 1]
    p3 = ys[np.minimum(i + 2, len(ys) - 1)]
    return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)


def interp_c1(x, xs, ys):
    """interp() made tangent-continuous. interp() is a uniform Catmull-Rom over knots that are
    not evenly spaced, so its slope jumps at every knot (by 0.19 at y = 0.20 on the torso
    width): the surface it shapes folds along those lines, polished plates show a break in the
    reflection, and reliefs wrapped out along the normals show a seam across them. This is a
    cubic Hermite through the same knots whose tangent at each knot is the mean of interp()'s
    two one-sided slopes, the closest C1 curve to the original (0.7 mm at most on the torso)."""
    xs = np.asarray(xs, float)
    ys = np.asarray(ys, float)
    h = np.diff(xs)
    p = np.concatenate([[ys[0]], ys, [ys[-1]]])  # clamped neighbours, as in interp()
    N = (p[2:] - p[:-2]) / 2  # Catmull-Rom tangent per unit of segment parameter
    left = np.concatenate([[N[0] / h[0]], N[1:] / h])
    right = np.concatenate([N[:-1] / h, [N[-1] / h[-1]]])
    m = 0.5 * (left + right)
    x = np.clip(np.asarray(x, float), xs[0], xs[-1])
    i = np.clip(np.searchsorted(xs, x) - 1, 0, len(xs) - 2)
    hh = xs[i + 1] - xs[i]
    t = (x - xs[i]) / hh
    return ((2 * t ** 3 - 3 * t ** 2 + 1) * ys[i] + (t ** 3 - 2 * t ** 2 + t) * hh * m[i] +
            (-2 * t ** 3 + 3 * t ** 2) * ys[i + 1] + (t ** 3 - t ** 2) * hh * m[i + 1])


def natural(knots, values):
    """Natural cubic spline (curvature-continuous) through the rows of `values`, straight past its ends."""
    x, y = np.asarray(knots, float), np.asarray(values, float)
    n, h, d = len(x), np.diff(x), np.diff(y, axis=0) / np.diff(x)[:, None]
    A, b = np.eye(n), np.zeros_like(y)
    for i in range(1, n - 1):
        A[i, i - 1:i + 2] = h[i - 1], 2 * (h[i - 1] + h[i]), h[i]
        b[i] = 6 * (d[i] - d[i - 1])
    m = np.linalg.solve(A, b)
    first, last = d[0] - h[0] * m[1] / 6, d[-1] + h[-1] * m[-2] / 6

    def fn(u):
        u = np.asarray(u, float)
        c = np.clip(u, x[0], x[-1])
        i = np.clip(np.searchsorted(x, c) - 1, 0, n - 2)
        p, q, w = (x[i + 1] - c)[:, None], (c - x[i])[:, None], h[i][:, None]
        v = (m[i] * p ** 3 + m[i + 1] * q ** 3) / (6 * w) + (y[i] / w - m[i] * w / 6) * p + (y[i + 1] / w - m[i + 1] * w / 6) * q
        return v + np.minimum(u - x[0], 0)[:, None] * first + np.maximum(u - x[-1], 0)[:, None] * last
    return fn


def sym(half):
    """Mirrors a half outline drawn on x >= 0 (from bottom centre to top centre) into a full loop."""
    left = [(-p[0], p[1]) + tuple(p[2:]) for p in reversed(half[1:-1])]
    return list(half) + left


def bump(x, y, cx, cy, rx, ry, amp, p=2.0):
    d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
    return amp * np.clip(1 - d, 0, None) ** p


# torso half-width by height (relative to the chest centre at y=1.30 in the worn pose)
TORSO_Y = [-0.30, -0.22, -0.15, -0.07, 0.03, 0.10, 0.15, 0.20, 0.24]
TORSO_W = [0.150, 0.146, 0.150, 0.168, 0.188, 0.190, 0.176, 0.14, 0.10]
R0 = 0.18
# How much broader than deep the torso is, against the plain section above. Measured on the shop
# statue with the breastplate's width as the unit: abdomen 0.77, belt 0.93 (docs, 4.6.2).
TORSO_X = [1.13, 1.13, 1.12, 1.10, 1.08, 1.08, 1.08, 1.05, 1.0]


def torso_w(y):
    # the close-up finish (classic peitoral) uses the tangent-continuous curve, see interp_c1
    return (interp_c1 if kit.PREMIUM else interp)(y, TORSO_Y, TORSO_W)


def torso_x(y):
    return interp_c1(y, TORSO_Y, TORSO_X) if kit.PREMIUM else 1.0


# The section of the game model's torso (Armaduras_Classicas, CLOTH_body2; docs 4.6.2), in this
# frame: half-width at the side, depth at the front and at the back. Every published piece is built
# with the close-up finish, so only the plain build keeps the section above. The upper chest slopes
# back under the hooded pauldrons, which rest on it at their front edge.
SEC_Y = [-0.30, -0.22, -0.153, -0.087, -0.02, 0.03, 0.07, 0.10, 0.15, 0.20, 0.24]
SEC_A = [0.146, 0.142, 0.157, 0.190, 0.214, 0.212, 0.205, 0.198, 0.183, 0.145, 0.100]
SEC_F = [0.118, 0.118, 0.147, 0.162, 0.156, 0.126, 0.093, 0.079, 0.068, 0.060, 0.055]
SEC_B = [0.115, 0.119, 0.133, 0.147, 0.153, 0.152, 0.140, 0.112, 0.096, 0.086, 0.075]
BACK_FLAT = 0.35  # the back is flatter than an ellipse: depth x (1 + BACK_FLAT sin^2)
WAIST_Y, WAIST_IN, WAIST_PULL = (-0.25, -0.10), 0.005, 0.08  # ...above the waist, where it is round


def section(y):
    """(half-width, front depth, back depth) of the premium torso at height y."""
    return interp_c1(y, SEC_Y, SEC_A), interp_c1(y, SEC_Y, SEC_F), interp_c1(y, SEC_Y, SEC_B)


def front_shift(y):
    """How far the premium chest moved forward from the plain one, at the centre line."""
    return section(y)[1] - 0.64 * interp_c1(y, TORSO_Y, TORSO_W)


def chest_surface(lift=0.0, pecs=True):
    def fn(x, y):
        th = x / R0
        if kit.PREMIUM:
            a, f, _ = section(y)
            return np.stack([(a + lift) * np.sin(th), y, (f + lift) * np.cos(th)], axis=1)
        w = torso_w(y) + lift
        X = w * torso_x(y) * np.sin(th)
        Z = w * 0.64 * np.cos(th)
        if pecs:
            ax = np.abs(X)
            # broad, flat-topped pectoral plates with a crisp lower edge (armour, not anatomy)
            pec = np.minimum(bump(ax, y, 0.088, 0.055, 0.11, 0.085, 0.034, 0.7), 0.019)
            Z = Z + pec * (Z > 0)
            Z = Z - bump(X, y, 0.0, 0.05, 0.016, 0.09, 0.005, 1.0) * (Z > 0)
        return np.stack([X, y, Z], axis=1)
    return Surface(fn)


def back_surface(lift=0.0):
    def fn(x, y):
        th = math.pi + x / R0
        if kit.PREMIUM:
            a, _, b = section(y)
            # the waist is round where the belt wraps it: below the shoulder blades the flat back eases
            # out, draws in a little and pulls in its corners (not at the seam with the chest), so the
            # loins stay inside the belt (totem, docs 4.6.3)
            u = np.clip((y - WAIST_Y[0]) / (WAIST_Y[1] - WAIST_Y[0]), 0.0, 1.0)
            u = u * u * (3 - 2 * u)
            pull = 1 - WAIST_PULL * (1 - u) * np.sin(2 * th) ** 2
            X = (a + lift) * np.sin(th) * pull
            Z = (b - WAIST_IN * (1 - u) + lift) * np.cos(th) * (1 + BACK_FLAT * u * np.sin(th) ** 2) * pull
            return np.stack([X, y, Z - bump(np.abs(X), y, 0.085, 0.07, 0.07, 0.08, 0.006, 2.4)], axis=1)
        w = torso_w(y) + lift
        X = w * torso_x(y) * np.sin(th)
        Z = w * 0.62 * np.cos(th)
        ax = np.abs(X)
        Z = Z - bump(ax, y, 0.085, 0.07, 0.07, 0.08, 0.02, 2.4 if kit.PREMIUM else 1.6)
        return np.stack([X, y, Z], axis=1)
    return Surface(fn)


def cylinder(radius_fn, rz=1.0, R=None, theta0=0.0):
    """Vertical elliptic cylinder around +y; sheet x is arc length at radius R from the front."""
    def fn(x, y):
        r = radius_fn(y) if callable(radius_fn) else np.full_like(x, radius_fn)
        th = theta0 + x / (R or float(np.mean(r)))
        return np.stack([r * np.sin(th), y, r * rz * np.cos(th)], axis=1)
    return Surface(fn)


def outline(ctrl, samples=10):
    return spline(ctrl, True, samples)


def turned(corners, inset, r, step=0.0015):
    """A convex outline moved in by `inset`, its corners turned with radius `r`. What follows the outline
    folds over itself on a sharp corner, so `r` has to stay wider than it: the half-width of a raised
    border's ribbon, or 4/3 of the bevel of a slab with fine_edge."""
    P = orient(np.array([c[:2] for c in corners], float), True)
    d = np.roll(P, -1, axis=0) - P
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    inward = np.stack([-d[:, 1], d[:, 0]], axis=1)
    line = P + inward * inset
    cross = lambda a, b: a[0] * b[1] - a[1] * b[0]
    loop = []
    for i in range(len(P)):
        a, b = d[i - 1], d[i]
        corner = line[i - 1] + a * cross(line[i] - line[i - 1], b) / cross(a, b)
        turn = math.atan2(cross(a, b), a @ b)
        centre = corner - a * r * math.tan(turn / 2) + inward[i - 1] * r
        start = math.atan2(-inward[i - 1][1], -inward[i - 1][0])
        loop += [centre + r * np.array([math.cos(start + turn * k / 12), math.sin(start + turn * k / 12)]) for k in range(13)]
    return resample(np.array(loop), step)


def clear_of(points, keepout):
    """True where a sheet-space point stays clear of every keep-out zone. keepout: a list of
    (path, clearance): a relief's centre line and how far from it nothing else may run (its
    half-width plus the other line's half-width plus a margin)."""
    ok = np.ones(len(points), bool)
    for path, clearance in keepout or ():
        ok &= min_dist(points, resample(np.asarray(path, float), 0.0006, closed=False)) > clearance
    return ok


def plate_rim(surf, contour, inset, width, height, z, slot='trim', clear=None):
    """Break a rim where the plate narrows too far to support its full width.
    clear: keep-out zones (see clear_of) where an ornament crosses the rim: the rim stops short
    of it with a short rounded taper instead of running into it (two tubes fused into a lump)."""
    loop = orient(resample(contour, 0.0018), True)
    # the inset path folds at tips narrower than the inset; a rim run along the fold turns
    # inside out there (dark specks at star points and crest tips)
    path = resample(_relax(_unfold(offset(loop, inset))), 0.0018, closed=True)
    keep = inside(path, loop) & (min_dist(path, loop) > max(width + 0.0025, 0.76 * inset))
    cleared = ~clear_of(path, clear) if clear else np.zeros(len(path), bool)
    keep &= ~cleared
    if keep.all():
        return surf.wrap(ribbon(path, width, height, z0=z, closed=True, slot=slot))
    start = np.flatnonzero(~keep)[0]
    order = np.roll(np.arange(len(path)), -start)
    out = []
    for pos in np.split(np.arange(len(order)), np.flatnonzero(np.diff(keep[order])) + 1):
        span = order[pos]
        if len(span) <= 7 or not keep[span[0]]:
            continue
        taper = 0.24
        ends = [order[(pos[0] - 1) % len(order)], order[(pos[-1] + 1) % len(order)]]
        if cleared[ends].any():
            # stopping at an ornament: a 5 mm taper, not a quarter of the span
            length = float(np.sum(np.linalg.norm(np.diff(path[span], axis=0), axis=1)))
            taper = min(0.24, 0.005 / max(length, 1e-6))
        out.append(surf.wrap(ribbon(path[span], width, height, z0=z, taper=taper, slot=slot)))
    return merge(out, slot)


def plate_rivets(surf, contour, inset, every, z, r=0.0038, h=None, slot='pale'):
    loop = orient(resample(contour, 0.0018), True)
    path = resample(offset(loop, inset), every)
    path = path[inside(path, loop) & (min_dist(path, loop) > r + 0.003)]
    base = stud_geo(r, h if h is not None else r * 0.8, seg=10, slot=slot)
    return merge([base.copy().xform(surf.frame(x, y, z)) for x, y in path], slot)


def _mark(m):
    """(path, width, depth[, closed])"""
    return (m[0], m[1], m[2], bool(m[3]) if len(m) > 3 else False)


def chase_depth(points, marks):
    """Depth of cut along scrollwork: a machined groove with a rounded floor and steep walls.
    Open strokes taper out at each stop; closed ones (panel lines) run all the way round."""
    cuts = np.zeros(len(points))
    for path, width, depth, closed in map(_mark, marks):
        samples = resample(path, width * 0.6, closed=closed)
        if closed:
            samples = np.vstack([samples, samples[:1]])
            tip = np.ones(len(samples))
        else:
            travel = np.linspace(0, 1, len(samples))
            tip = np.clip(np.minimum(travel, 1 - travel) / 0.15, 0.16, 1)
        # Restrict comparisons to the padded bounding box of this stroke.
        lo, hi = samples.min(axis=0) - width * 3, samples.max(axis=0) + width * 3
        near = np.all((points >= lo) & (points <= hi), axis=1)
        if not near.any():
            continue
        a = samples[:-1]
        edge = np.diff(samples, axis=0)
        denom = np.maximum(np.sum(edge * edge, axis=1), 1e-16)
        indices = np.flatnonzero(near)
        chunk = max(64, 2_000_000 // max(1, len(a)))
        for start in range(0, len(indices), chunk):
            ix = indices[start:start + chunk]
            vec = points[ix, None, :] - a[None, :, :]
            t = np.clip(np.sum(vec * edge[None, :, :], axis=2) / denom, 0, 1)
            scale = tip[:-1] + t * np.diff(tip)
            d = np.sqrt(np.sum((vec - t[:, :, None] * edge) ** 2, axis=2)) / (width * scale)
            wall = np.clip((d - 0.42) / 0.58, 0, 1)
            profile = 1 - wall * wall * (3 - 2 * wall)
            profile *= 1 - 0.18 * np.clip(d / 0.42, 0, 1) ** 2  # rounded floor
            weight = profile * scale
            cuts[ix] = np.maximum(cuts[ix], depth * weight.max(axis=1))
    return cuts


def _unfold(path):
    """Offsetting an outline inward folds the path back on itself where the outline turns
    tighter than the inset: 180-degree reversals a few microns long, and a groove cut along
    them comes out with a saw-tooth wall. Drop every point where the closed path turns back
    by more than 90 degrees until none is left."""
    P = np.asarray(path, float)
    for _ in range(400):
        if len(P) < 8:
            break
        a = P - np.roll(P, 1, axis=0)
        b = np.roll(P, -1, axis=0) - P
        la = np.linalg.norm(a, axis=1)
        lb = np.linalg.norm(b, axis=1)
        turn_back = np.einsum('ij,ij->i', a, b) < 0
        bad = turn_back | (la < 1e-7) | (lb < 1e-7)
        if not bad.any():
            break
        P = P[~bad]
    return P


def _relax(P, passes=4):
    """A few Laplacian passes on a closed path: rounds the corners the unfolding left."""
    for _ in range(passes):
        P = 0.5 * P + 0.25 * (np.roll(P, 1, axis=0) + np.roll(P, -1, axis=0))
    return P


def panel_line(contour, inset, width=0.0017, depth=0.0019):
    """Engraved line following a plate's outline, inset from the edge (the double outline of a
    figure's cast plates). Broken where the plate is too narrow to hold it."""
    loop = orient(resample(contour, 0.0015), True)
    path = resample(_relax(_unfold(offset(loop, inset))), 0.0015, closed=True)
    keep = inside(path, loop) & (min_dist(path, loop) > 0.8 * inset)
    if keep.all():
        return [(path, width, depth, True)]
    start = np.flatnonzero(~keep)[0]
    order = np.roll(np.arange(len(path)), -start)
    spans = np.split(order, np.flatnonzero(np.diff(keep[order])) + 1)
    return [(path[span], width, depth) for span in spans if len(span) > 12 and keep[span[0]]]


def groove_guides(marks):
    """Rows of mesh points running parallel to each engraving, so the triangles of the surface it
    is cut into follow its walls instead of crossing them. Nine mathematically aligned rows hit
    both floor knees (+/-0.42), mid-walls (+/-0.72) and wall lips (+/-1.02) in the full model
    (seven in lite). Longitudinal step stays strictly below the Delaunay cross-row flip limit
    (`dx < 2 * dy_min`, where `dy_min = 0.30 * width`), guaranteeing zero sawtooth diagonals."""
    rows = (-1.45, -1.02, -0.72, -0.42, 0.0, 0.42, 0.72, 1.02, 1.45) if coarse(1.0) == 1.0 \
        else (-1.45, -0.98, -0.45, 0.0, 0.45, 0.98, 1.45)
    guides = []
    for path, width, _, closed in map(_mark, marks):
        # Strictly < 2 * dy_min (0.60 * width for 9 rows; 0.90 * width for 7 rows in lite/medium)
        # so 2D Delaunay triangulation never bridges diagonally across a groove wall.
        step = min(coarse(width * 0.52), width * 0.85)
        samples = resample(path, step, closed=closed)
        tangents = np.gradient(samples, axis=0)
        normal = np.stack([-tangents[:, 1], tangents[:, 0]], axis=1)
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
        guides.extend(samples + normal * width * k for k in rows)
    return np.vstack(guides) if guides else np.zeros((0, 2))


def _keep_clear(marks, keepout):
    """Drops the stretches of engraved lines that would run under a relief (keep-out zones as in
    clear_of). A groove under a raised line leaves the line bridging a trench, and its walls
    show as a saw-tooth seam along the relief's foot."""
    out = []
    for mark in marks:
        path, width, depth, closed = _mark(mark)
        P = resample(path, 0.0012, closed=closed)
        ok = clear_of(P, [(p, c + width) for p, c in keepout])
        if ok.all():
            out.append((P, width, depth, closed))
            continue
        if closed:
            start = np.flatnonzero(~ok)[0]
            order = np.roll(np.arange(len(P)), -start)
        else:
            order = np.arange(len(P))
        for span in np.split(order, np.flatnonzero(np.diff(ok[order])) + 1):
            if len(span) > 6 and ok[span[0]]:
                out.append((P[span], width, depth))
    return out


def chased_plate(surf, contour, thickness, marks, *, bevel=0.003, step=0.002, lift=0, slot='gold', inner=None, panel=None,
                 keepout=None, prof=None, fine_edge=False):
    """Cut grooves into the top cap of a wrapped casting, leaving the inside intact.
    panel: inset of an engraved line that follows the outline.
    keepout: reliefs that will sit on this plate (see clear_of); no groove runs under them.
    fine_edge: uniform outline sampling in the full model (kit.slab)."""
    marks = list(marks)
    if panel:
        marks += panel_line(contour, panel)
    if keepout:
        marks = _keep_clear(marks, keepout)
    guides = groove_guides(marks)
    g = slab(contour, t=thickness, bevel=bevel, step=step, slot=slot, guides=guides if len(guides) else None, inner=inner, prof=prof,
             fine_edge=fine_edge)
    cap = g.V[:, 2] >= thickness - 1e-7
    xy = g.V[cap, :2]
    depth = chase_depth(xy, marks)
    active = depth > 0.00002
    distance = min_dist(xy[active], resample(contour, step * 0.55))
    clearance = min(thickness * 0.5, bevel)
    ease = np.clip((distance - clearance - 0.001) / 0.0045, 0, 1)
    depth[active] *= ease * ease * (3 - 2 * ease)
    g.V[cap, 2] -= depth
    g.V[:, 2] += lift
    return surf.wrap(g)
