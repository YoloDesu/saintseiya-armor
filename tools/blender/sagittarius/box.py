"""Caixa de Pandora of Sagittarius: a slightly tapered gold chest with a framed front door carrying
the centaur archer in high relief, baroque scrolls, corner pilasters, a star-crowned lid and
leather straps. Three rigid parts, each with its origin on its hinge so the viewer can open them:
  caixa_corpo  origin (0, 0, 0) on the floor
  caixa_tampa  origin on the lid hinge (0, H, -D/2), swings back
  caixa_frente origin on the door hinge (0, BASE, D/2), drops forward
"""
import math

import numpy as np

from armorkit.kit import (
    FLAT, M, ellipse, ellipsoid, lathe, merge, offset, orient, resample, ribbon, slab, spiral, spline, star, stroke,
    stud_geo, studs, tube,
)
from .common import outline

H, D, WT, WB = 0.82, 0.46, 0.64, 0.56
BASE = 0.045
T = 0.03
ALPHA = math.atan((WT - WB) / 2 / H)


def width_at(y):
    return WB + (WT - WB) * y / H


def _panel_outline(inset, y0, y1):
    w0 = width_at(y0) / 2 - inset
    w1 = width_at(y1) / 2 - inset
    return [(-w0, y0, 1), (w0, y0, 1), (w1, y1, 1), (-w1, y1, 1)]


def _frame(outer, inner_inset, t, slot='trim'):
    loop = orient(resample(outline(outer, 2), 0.004), True)
    hole = offset(loop, inner_inset)
    return slab(loop, holes=[hole], t=t, bevel=min(0.004, t * 0.45), step=0.006, slot=slot)


def _balls(points, r=0.009, slot='pale', z=0.0):
    return [ellipsoid((x, y, z), (r, r, r * 0.8), seg=14, rings=10, slot=slot) for x, y in points]


def _scroll(cx, cy, r, turns, start, sign, w=0.0075, h=0.0075, z=0.0, slot='trim'):
    return ribbon(spiral(cx, cy, r, r * 0.16, turns, start=start, sign=sign, n=70), w, h, z0=z, taper=0.12, slot=slot)


# ---------------------------------------------------------------- centaur archer relief


def centaur_relief(z0=0.0):
    """High relief in its own frame (metres, centred); built from pillowy layered strokes."""
    out = []

    def blob(loop, t, slot='gold', bevel=None, lift=0.0):
        # sculpted bas-relief: moderate depth, crisp contour line and a softened edge
        t = t * 0.95
        out.append(slab(loop, t=t, bevel=bevel or t * 0.36, step=0.004, slot=slot).xform(M((0, 0, z0 + lift))))
        ring = offset(orient(resample(np.asarray(loop)[:, :2], 0.003), True), 0.0035)
        out.append(ribbon(ring, 0.0014, 0.0016, z0=z0 + lift + t - 0.0004, closed=True, step=0.004, seg=3, slot='pale'))

    blob(ellipse(-0.035, -0.03, 0.105, 0.052, rot=-0.08), 0.022)
    blob(ellipse(-0.11, -0.02, 0.056, 0.06), 0.026)
    blob(ellipse(0.052, -0.022, 0.046, 0.056), 0.024)
    legs = [
        ([(0.06, -0.06), (0.1, -0.09), (0.126, -0.12), (0.112, -0.152)], [0.03, 0.02, 0.016, 0.014]),
        ([(0.048, -0.06), (0.058, -0.14), (0.064, -0.222)], [0.03, 0.018, 0.015]),
        ([(-0.13, -0.05), (-0.156, -0.11), (-0.14, -0.162), (-0.15, -0.222)], [0.04, 0.024, 0.016, 0.015]),
        ([(-0.094, -0.06), (-0.1, -0.13), (-0.085, -0.172), (-0.09, -0.222)], [0.034, 0.02, 0.015, 0.014]),
    ]
    for path, w in legs:
        blob(stroke(spline(path, False, 8), w), 0.016)
        end = path[-1]
        blob(ellipse(end[0] + 0.004, end[1] - 0.004, 0.012, 0.008), 0.018, slot='trim')
    blob(stroke(spline([(-0.16, -0.012), (-0.2, -0.04), (-0.212, -0.1), (-0.19, -0.152)], False, 10), [0.026, 0.022, 0.016, 0.004]), 0.012, slot='pale')
    # human half
    # muscle masses on the horse: shoulder, haunch and belly
    blob(ellipse(0.03, -0.012, 0.034, 0.03, rot=0.3), 0.01, lift=0.02)
    blob(ellipse(-0.115, -0.006, 0.04, 0.038), 0.01, lift=0.022)
    blob(ellipse(-0.04, -0.05, 0.06, 0.018, rot=-0.08), 0.008, lift=0.03, slot='pale')
    blob(stroke([(0.064, -0.004), (0.07, 0.05), (0.076, 0.1)], [0.05, 0.056, 0.064]), 0.024)
    blob(ellipse(0.07, 0.07, 0.022, 0.018), 0.008, lift=0.022, slot='pale')
    blob(stroke([(0.05, 0.11), (0.066, 0.13), (0.1, 0.12)], [0.014, 0.018, 0.012]), 0.01, lift=0.022, slot='trim')
    for k in range(3):
        out.append(ribbon(np.array([(0.058, 0.03 - k * 0.018), (0.082, 0.032 - k * 0.018)]), 0.0022, 0.003, z0=z0 + 0.026, taper=0.2, slot='trim'))
    for k in range(4):
        out.append(ribbon(spline([(-0.205 + k * 0.004, -0.03 - k * 0.012), (-0.215, -0.08 - k * 0.01), (-0.2, -0.13)], False, 8), 0.002, 0.003, z0=z0 + 0.011, taper=0.3, slot='trim'))
    blob(ellipse(0.08, 0.146, 0.021, 0.026), 0.024)
    blob(stroke([(0.076, 0.168), (0.072, 0.21)], [0.012, 0.002]), 0.012, slot='trim')
    for k in (-1, 1):
        blob(stroke([(0.08 + 0.012 * k, 0.16), (0.08 + 0.03 * k, 0.188)], [0.008, 0.002]), 0.01, slot='trim')
    blob(stroke([(0.09, 0.09), (0.135, 0.11), (0.176, 0.124)], [0.02, 0.016, 0.014]), 0.016)
    blob(stroke([(0.056, 0.094), (0.012, 0.104), (0.046, 0.126)], [0.02, 0.016, 0.014]), 0.016)
    # bow, string, arrow
    bow = spline([(0.168, 0.272), (0.186, 0.2), (0.192, 0.125), (0.186, 0.05), (0.168, -0.022)], False, 12)
    blob(stroke(bow, [0.006, 0.01, 0.013, 0.01, 0.006]), 0.012, slot='pale')
    for (x, y, s) in [(0.168, 0.272, 1), (0.168, -0.022, -1)]:
        out.append(ribbon(spiral(x - 0.008, y + 0.008 * s, 0.01, 0.002, 1.0, start=0, sign=s, n=30), 0.0025, 0.003, z0=z0 + 0.01, taper=0.2, slot='pale'))
    for a, b in [((0.168, 0.27), (0.046, 0.126)), ((0.046, 0.126), (0.168, -0.02))]:
        out.append(ribbon(np.array([a, b]), 0.0018, 0.0022, z0=z0 + 0.002, taper=0.02, slot='pale'))
    out.append(ribbon(np.array([(0.046, 0.126), (0.228, 0.132)]), 0.0032, 0.004, z0=z0 + 0.012, taper=0.04, slot='trim'))
    blob(np.array([(0.226, 0.118), (0.258, 0.133), (0.226, 0.148), (0.232, 0.133)]), 0.012, slot='pale')
    for path in ([(-0.14, 0.02), (-0.1, 0.03), (-0.06, 0.02)], [(-0.12, -0.06), (-0.09, -0.04), (-0.07, -0.06)],
                 [(0.02, 0.01), (0.04, -0.02), (0.035, -0.05)], [(-0.03, -0.075), (0.02, -0.078)],
                 [(0.066, 0.04), (0.07, 0.065), (0.083, 0.08)], [(0.12, 0.112), (0.14, 0.104)]):
        out.append(ribbon(spline(path, False, 6), 0.0016, 0.0018, z0=z0 + 0.02, taper=0.3, step=0.003, seg=3, slot='trim'))
    # ground cartouche under the hooves
    blob(stroke([(-0.17, -0.244), (0.0, -0.25), (0.17, -0.244)], 0.018), 0.01, slot='trim')
    for s in (-1, 1):
        out.append(_scroll(0.19 * s, -0.236, 0.024, 1.3, math.pi if s > 0 else 0, s, z=z0, slot='trim'))
    return out


# ---------------------------------------------------------------- parts


def body():
    geos = []
    # plinth with mouldings
    pl = [(-(WB / 2 + 0.028), -(D / 2 + 0.028), 1), ((WB / 2 + 0.028), -(D / 2 + 0.028), 1), ((WB / 2 + 0.028), (D / 2 + 0.028), 1), (-(WB / 2 + 0.028), (D / 2 + 0.028), 1)]
    plinth = slab(outline(pl, 2), t=BASE, bevel=0.008, step=0.012, slot='gold')
    ploop = orient(resample(outline(pl, 2), 0.004), True)
    pdeco = [ribbon(offset(ploop, 0.012), 0.004, 0.004, z0=BASE - 0.001, closed=True, slot='trim')]
    for g in [plinth] + pdeco:
        geos.append(g.xform(M((0, 0, 0), (-90, 0, 0))))
    # back panel (decorated face toward -z)
    back = _panel_outline(0.0, BASE, H)
    bgeos = [slab(outline(back, 2), t=T, bevel=0.006, step=0.012, slot='gold'), _frame(_panel_outline(0.02, BASE + 0.02, H - 0.02), 0.026, 0.01).xform(M((0, 0, T - 0.002)))]
    bl = orient(resample(outline(_panel_outline(0.06, BASE + 0.06, H - 0.06), 2), 0.004), True)
    bgeos.append(ribbon(bl, 0.004, 0.004, z0=T - 0.001, closed=True, slot='trim'))
    for s in (-1, 1):
        bgeos.append(_scroll(0.12 * s, 0.62, 0.05, 1.6, math.pi / 2, s, z=T - 0.001))
        bgeos.append(_scroll(0.12 * s, 0.24, 0.05, 1.6, -math.pi / 2, -s, z=T - 0.001))
    bgeos.append(ribbon(np.array([(0.0, 0.16), (0.0, 0.7)]), 0.005, 0.005, z0=T - 0.001, taper=0.2, slot='trim'))
    bgeos += _balls([(0.0, 0.43)], r=0.022, slot='pale', z=T)
    for g in bgeos:
        geos.append(g.xform(M((0, 0, -D / 2 + T), (0, 180, 0))))
    # side panels
    for s in (-1, 1):
        side = [(-(D / 2 - 0.002), BASE, 1), ((D / 2 - 0.002), BASE, 1), ((D / 2 - 0.002), H, 1), (-(D / 2 - 0.002), H, 1)]
        sg = [slab(outline(side, 2), t=T, bevel=0.006, step=0.012, slot='gold')]
        inner = [(-(D / 2 - 0.03), BASE + 0.03, 1), ((D / 2 - 0.03), BASE + 0.03, 1), ((D / 2 - 0.03), H - 0.03, 1), (-(D / 2 - 0.03), H - 0.03, 1)]
        sg.append(_frame(inner, 0.022, 0.01).xform(M((0, 0, T - 0.002))))
        cx = 0.0
        for (yy, st, sg_) in [(0.66, math.pi / 2, 1), (0.66, math.pi / 2, -1), (0.22, -math.pi / 2, 1), (0.22, -math.pi / 2, -1)]:
            sg.append(_scroll(cx + 0.09 * sg_, yy, 0.045, 1.5, st, sg_ if yy > 0.4 else -sg_, z=T - 0.001))
        sg.append(ribbon(spline([(cx, 0.14), (cx - 0.03, 0.3), (cx, 0.43), (cx + 0.03, 0.56), (cx, 0.72)], False, 10), 0.005, 0.005, z0=T - 0.001, taper=0.2, slot='trim'))
        ring = lathe([(0.062, -0.012), (0.074, 0.0), (0.062, 0.012), (0.05, 0.0)], seg=40, closed_profile=True, slot='trim').xform(M((cx, 0.56, T + 0.035), (90, 0, 0)))
        boss = lathe([(0.0, 0.0), (0.03, 0.0), (0.034, 0.01), (0.022, 0.03), (0.0, 0.036)], seg=24, slot='pale').xform(M((cx, 0.62, T), (90, 0, 0)))
        sg += [ring, boss]
        sg += _balls([(cx - 0.12, 0.43), (cx + 0.12, 0.43)], r=0.012, z=T)
        for g in sg:
            # sheet x runs along depth: rotate so the panel faces ±x, then tilt with the taper
            g.xform(M(r=(0, 90 * s, 0)))
            g.xform(M((s * WB / 2 - s * T, 0, 0), (0, 0, -s * math.degrees(ALPHA))))
            geos.append(g)
    # corner pilasters with capitals
    for sx in (-1, 1):
        for sz in (-1, 1):
            a = np.array([sx * (WB / 2 + 0.004), BASE, sz * (D / 2 + 0.002)])
            b = np.array([sx * (WT / 2 + 0.004), H, sz * (D / 2 + 0.002)])
            geos.append(tube([a, b], 0.022, sides=20, slot='trim'))
            for k, (p, r) in enumerate([(a + (b - a) * 0.02, 0.03), (a + (b - a) * 0.08, 0.026), (a + (b - a) * 0.92, 0.026), (a + (b - a) * 0.98, 0.03)]):
                geos.append(lathe([(r, -0.008), (r + 0.006, 0.0), (r, 0.008), (r - 0.004, 0.0)], seg=24, closed_profile=True, slot='pale').xform(M(tuple(p))))
            geos.append(ellipsoid(tuple(b + np.array([0, 0.012, 0])), (0.028, 0.02, 0.028), seg=20, rings=12, slot='pale'))
    # dark interior
    liner = lambda w, h: slab(outline([(-w / 2, -h / 2, 1), (w / 2, -h / 2, 1), (w / 2, h / 2, 1), (-w / 2, h / 2, 1)], 2), t=0.002, bevel=0.0008, step=0.05, slot='dark')
    geos.append(liner(WB - 0.04, H - 0.06).xform(M((0, (H + BASE) / 2, -D / 2 + T + 0.001))))
    geos.append(liner(WB - 0.04, D - 0.06).xform(M((0, BASE + 0.001, 0), (-90, 0, 0))))
    # leather straps on the back, riveted top and bottom
    for sx in (-1, 1):
        path = [(sx * 0.14, 0.16, -D / 2 - 0.004), (sx * 0.14, 0.32, -D / 2 - 0.06), (sx * 0.14, 0.52, -D / 2 - 0.07), (sx * 0.14, 0.7, -D / 2 - 0.004)]
        P = spline([(p[1], p[2]) for p in path], False, 10)
        pts = [(sx * 0.14, y, z) for y, z in P]
        geos.append(tube(pts, 0.006, sides=10, ellip=(3.2, 1.0), up=(1, 0, 0), slot='dark'))
        for p in (pts[0], pts[-1]):
            geos.append(stud_geo(0.012, 0.008, slot='pale').xform(M((p[0], p[1], p[2] - 0.006), (0, 180, 0))))
    return geos


def lid():
    """Built around the hinge: origin at (0, H, -D/2); the lid spans toward +z."""
    geos = []
    w = WT / 2 + 0.024
    d = D / 2 + 0.024
    LT = 0.05
    top = [(-w, -d, 1), (w, -d, 1), (w, d, 1), (-w, d, 1)]
    parts = [slab(outline(top, 2), t=LT, bevel=0.01, step=0.012, slot='gold')]
    loop = orient(resample(outline(top, 2), 0.004), True)
    parts.append(ribbon(offset(loop, 0.016), 0.0045, 0.0045, z0=LT - 0.001, closed=True, slot='trim'))
    inner = [(-w + 0.06, -d + 0.06, 1), (w - 0.06, -d + 0.06, 1), (w - 0.06, d - 0.06, 1), (-w + 0.06, d - 0.06, 1)]
    parts.append(_frame(inner, 0.02, 0.012).xform(M((0, 0, LT - 0.002))))
    parts.append(slab(outline(star(0, 0, 0.17, 0.06, 8), 1), t=0.012, bevel=0.004, step=0.006, slot='trim').xform(M((0, 0, LT - 0.002))))
    parts.append(slab(outline(star(0, 0, 0.12, 0.05, 4, rot=math.pi / 4), 1), t=0.01, bevel=0.0035, step=0.005, slot='pale').xform(M((0, 0, LT + 0.009))))
    parts.append(lathe([(0.0, 0.0), (0.05, 0.0), (0.054, 0.01), (0.044, 0.024), (0.022, 0.034), (0.0, 0.037)], seg=40, slot='trim').xform(M((0, 0, LT + 0.016), (90, 0, 0))))
    for k in range(8):
        a = math.pi * k / 4 + math.pi / 8
        parts.append(stud_geo(0.007, 0.006, slot='trim').xform(M((0.1 * math.cos(a), 0.1 * math.sin(a), LT + 0.008))))
    parts.append(lathe([(0.075, -0.006), (0.084, 0.0), (0.075, 0.006), (0.068, 0.0)], seg=48, closed_profile=True, slot='pale').xform(M((0, 0, LT + 0.012), (90, 0, 0))))
    for sx in (-1, 1):
        for sy in (-1, 1):
            parts.append(stud_geo(0.018, 0.014, slot='pale').xform(M((sx * (w - 0.034), sy * (d - 0.034), LT - 0.001))))
            parts.append(_scroll(sx * (w - 0.11), sy * (d - 0.1), 0.035, 1.3, math.atan2(sy, sx) + math.pi, 1, z=LT - 0.001))
    for g in parts:
        # lay the slab flat (sheet y -> -z), lift onto the box and move the origin to the hinge
        g.xform(M((0, 0, 0), (-90, 0, 0)))
        geos.append(g.xform(M((0, 0, D / 2))))
    return geos


def front():
    """The door: origin on its bottom hinge (0, BASE, D/2); decorated face toward +z."""
    geos = []
    y0, y1 = BASE, H - 0.004
    door = _panel_outline(0.024, y0, y1)
    parts = [slab(outline(door, 2), t=T, bevel=0.006, step=0.01, slot='gold')]
    fr = _panel_outline(0.04, y0 + 0.018, y1 - 0.02)
    parts.append(_frame(fr, 0.03, 0.014).xform(M((0, 0, T - 0.002))))
    fl = orient(resample(outline(fr, 2), 0.004), True)
    parts.append(ribbon(offset(fl, 0.015), 0.0045, 0.004, z0=T + 0.0115, closed=True, slot='pale'))
    parts += _balls([(x, y) for x, y, _ in fr], r=0.013, slot='pale', z=T + 0.012)
    # baroque scrolls around the relief
    for s in (-1, 1):
        parts.append(_scroll(0.15 * s, 0.67, 0.05, 1.6, -math.pi / 2, s, w=0.01, h=0.01, z=T - 0.001))
        parts.append(ribbon(spline([(0.04 * s, 0.75), (0.1 * s, 0.735), (0.15 * s, 0.72), (0.2 * s, 0.67), (0.21 * s, 0.6)], False, 10), 0.0095, 0.0095, z0=T - 0.001, slot='trim'))
        parts.append(_scroll(0.175 * s, 0.2, 0.038, 1.4, math.pi / 2, -s, w=0.009, h=0.009, z=T - 0.001))
        parts.append(ribbon(spline([(0.06 * s, 0.11), (0.13 * s, 0.12), (0.19 * s, 0.15), (0.205 * s, 0.24)], False, 10), 0.009, 0.009, z0=T - 0.001, slot='trim'))
        parts += _balls([(0.21 * s, 0.59), (0.205 * s, 0.25), (0.08 * s, 0.745), (0.115 * s, 0.645), (0.14 * s, 0.17)], r=0.011, z=T)
    parts += _balls([(0.0, 0.752), (0.0, 0.108)], r=0.011, z=T)
    for g in centaur_relief(z0=T - 0.001):
        parts.append(g.xform(M((0.0, 0.43, 0.0), (0, 0, 0), (1.18, 1.18, 1.0))))
    # bottom moulding (the latch)
    latch = [(-0.07, y0 + 0.006, 1), (0.07, y0 + 0.006, 1), (0.07, y0 + 0.026, 1), (-0.07, y0 + 0.026, 1)]
    parts.append(slab(outline(latch, 2), t=0.01, bevel=0.003, step=0.006, slot='pale').xform(M((0, 0, T - 0.002))))
    for g in parts:
        g.xform(M((0, 0, D / 2 - T)))
        geos.append(g.xform(M((0, -BASE, -D / 2))))
    return geos
