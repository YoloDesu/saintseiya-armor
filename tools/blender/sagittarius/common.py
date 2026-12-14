"""Shared measurements and surfaces for the Sagittarius cloth (three.js space, metres).
Joint positions match src/app/cloths/sagittarius/model/sagittarius.model.ts so the web poses fit."""
import math

import numpy as np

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
    return interp(y, TORSO_Y, TORSO_W)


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
        Z = Z - bump(ax, y, 0.085, 0.07, 0.07, 0.08, 0.02, 1.6)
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


def plate_rim(surf, contour, inset, width, height, z, slot='trim'):
    """Break a rim where the plate narrows too far to support its full width."""
    loop = orient(resample(contour, 0.0018), True)
    # the inset path folds at tips narrower than the inset; a rim run along the fold turns
    # inside out there (dark specks at star points and crest tips)
    path = resample(_relax(_unfold(offset(loop, inset))), 0.0018, closed=True)
    keep = inside(path, loop) & (min_dist(path, loop) > max(width + 0.0025, 0.76 * inset))
    if keep.all():
        return surf.wrap(ribbon(path, width, height, z0=z, closed=True, slot=slot))
    start = np.flatnonzero(~keep)[0]
    order = np.roll(np.arange(len(path)), -start)
    spans = np.split(order, np.flatnonzero(np.diff(keep[order])) + 1)
    return merge([
        surf.wrap(ribbon(path[span], width, height, z0=z, taper=0.24, slot=slot))
        for span in spans if len(span) > 7 and keep[span[0]]
    ], slot)


def plate_rivets(surf, contour, inset, every, z, r=0.0038, h=None, slot='pale'):
    loop = orient(resample(contour, 0.0018), True)
    path = resample(offset(loop, inset), every)
    path = path[inside(path, loop) & (min_dist(path, loop) > r + 0.003)]
    base = stud_geo(r, h if h is not None else r * 0.8, seg=16, slot=slot)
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
    is cut into follow its walls instead of crossing them (a groove cut into a plain grid comes
    out stair-stepped). Thirteen rows across each groove in the full model, seven in coarser
    builds (lite)."""
    rows = (-1.5, -1.1, -0.9, -0.7, -0.45, -0.2, 0.0, 0.2, 0.45, 0.7, 0.9, 1.1, 1.5) if coarse(1.0) == 1.0 \
        else (-1.5, -0.9, -0.45, 0.0, 0.45, 0.9, 1.5)
    guides = []
    for path, width, _, closed in map(_mark, marks):
        samples = resample(path, min(coarse(width * 0.45), width * 0.9), closed=closed)
        tangents = np.gradient(samples, axis=0)
        normal = np.stack([-tangents[:, 1], tangents[:, 0]], axis=1)
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
        guides.extend(samples + normal * width * k for k in rows)
    return np.vstack(guides) if guides else np.zeros((0, 2))


def chased_plate(surf, contour, thickness, marks, *, bevel=0.003, step=0.002, lift=0, slot='gold', inner=None, panel=None):
    """Cut grooves into the top cap of a wrapped casting, leaving the inside intact.
    panel: inset of an engraved line that follows the outline."""
    marks = list(marks)
    if panel:
        marks += panel_line(contour, panel)
    guides = groove_guides(marks)
    g = slab(contour, t=thickness, bevel=bevel, step=step, slot=slot, guides=guides if len(guides) else None, inner=inner)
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
