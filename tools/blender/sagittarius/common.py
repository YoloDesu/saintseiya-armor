"""Shared measurements and surfaces for the Sagittarius cloth (three.js space, metres).
Joint positions match src/app/cloths/sagittarius/model/sagittarius.model.ts so the web poses fit."""
import math

import numpy as np

from armorkit.kit import Surface, inside, merge, min_dist, offset, orient, resample, ribbon, spline, stud_geo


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
    path = offset(loop, inset)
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
    base = stud_geo(r, h if h is not None else r * 0.8, seg=12, slot=slot)
    return merge([base.copy().xform(surf.frame(x, y, z)) for x, y in path], slot)
