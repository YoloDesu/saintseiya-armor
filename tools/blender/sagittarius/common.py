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


def torso_w(y):
    # the close-up finish (classic peitoral) uses the tangent-continuous curve, see interp_c1
    return (interp_c1 if kit.PREMIUM else interp)(y, TORSO_Y, TORSO_W)


def chest_surface(lift=0.0, pecs=True):
    def fn(x, y):
        th = x / R0
        w = torso_w(y) + lift
        X = w * np.sin(th)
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
        w = torso_w(y) + lift
        X = w * np.sin(th)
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
