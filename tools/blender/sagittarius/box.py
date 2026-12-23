"""Caixa de Pandora of Sagittarius: a slightly tapered gold chest with a framed front door carrying
the centaur archer in high relief, baroque scrolls, corner pilasters, a star-crowned lid and
leather straps. Three rigid parts, each with its origin on its hinge so the viewer can open them:
  caixa_corpo  origin (0, 0, 0) on the floor
  caixa_tampa  origin on the lid hinge (0, H, -D/2), swings back
  caixa_frente origin on the door hinge (0, BASE, D/2), drops forward
"""
import math

import numpy as np

from armorkit import kit
from armorkit.kit import (
    FLAT, M, ellipse, ellipsoid, lathe, orient, resample, ribbon, slab, spiral, spline, star, stroke,
    studs, tube,
)
from .common import outline
from .relief import centaur_relief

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


def _plate(contour, castings, t, base=0.0, **kw):
    """A slab standing at `base`, meshed for a clean contact shadow round the castings on its face."""
    contour = np.asarray(contour)
    guides = kit.contact_rows(castings, base + t, contour.min(axis=0), contour.max(axis=0)) if castings else None
    return slab(contour, t=t, guides=guides, edge_gap=0.0012, **kw).xform(M((0, 0, base)))


def _frame(outer, inset, t, slot='trim', base=0.0, castings=()):
    """Raised frame along a panel outline, `inset` wide. Both loops turn their corners with a radius
    wider than the bevel: on a square corner the bevel gathers its points within a few micrometres,
    and the slivers between them are dropped as degenerate and leave pinholes."""
    bevel = min(0.004, t * 0.45)
    with kit.premium(True):
        return _plate(_border(outer, 0, bevel + 0.0025), castings, t, base, holes=[_border(outer, inset, 0.003)],
                      bevel=bevel, step=0.008, grid=0.022, slot=slot)


def _border(corners, inset, r, step=0.0015):
    """The line of a raised border: a convex panel outline moved in by `inset`, its corners turned
    with radius `r`. A ribbon cannot follow a square corner (the inner half of its section folds
    over itself there), so `r` has to stay wider than the ribbon."""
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


def _balls(points, r=0.009, slot='pale', z=0.0):
    return [ellipsoid((x, y, z), (r, r, r * 0.8), seg=14 + int(900 * r), rings=12, slot=slot) for x, y in points]


def _dome(r, h, slot='pale'):
    """A round-headed rivet along +z. These are up to 36 mm wide: kit.stud_geo's eight sides show."""
    head = [(r * math.cos(a), h * (0.15 + 0.85 * math.sin(a))) for a in np.linspace(0, math.pi / 2, 9)[:-1]]
    return lathe([(0.0, 0.0), (r, 0.0)] + head + [(0.0, h)], seg=20 + int(900 * r), slot=slot).xform(M(r=(90, 0, 0)))


def _scroll(cx, cy, r, turns, start, sign, w=0.0075, h=0.0075, z=0.0, slot='trim'):
    return ribbon(spiral(cx, cy, r, r * 0.16, turns, start=start, sign=sign, n=70), w, h, z0=z, taper=0.12, slot=slot)


def _constellation(cx, cy, scale):
    """The stars of Sagittarius as the sky shows them (the Teapot asterism), cast from their
    catalogue positions (checked against Wikipedia's list of stars in Sagittarius): right ascension
    grows to the left and declination upwards, `scale` metres a degree, and the brighter the star
    the larger its stud."""
    stars = {  # right ascension and declination in degrees (J2000), visual magnitude
        'gamma': (271.452, -30.424, 2.98), 'delta': (275.249, -29.828, 2.70), 'epsilon': (276.043, -34.385, 1.85),
        'lambda': (276.993, -25.422, 2.81), 'phi': (281.414, -26.991, 3.17), 'sigma': (283.816, -26.297, 2.05),
        'tau': (286.735, -27.670, 3.32), 'zeta': (285.653, -29.880, 2.60)}
    place = lambda ra, dec: np.array([cx + (279.0 - ra) * math.cos(math.radians(29.5)) * scale, cy + (dec + 29.5) * scale])
    at = {name: (place(ra, dec), 0.0096 - 0.0018 * mag) for name, (ra, dec, mag) in stars.items()}
    geos = [ellipsoid((p[0], p[1], T - 0.0005), (r, r, r * 0.8), seg=20, rings=12, slot='pale') for p, r in at.values()]
    for pair in ('gamma delta', 'gamma epsilon', 'delta epsilon', 'delta lambda', 'delta phi', 'lambda phi',
                 'phi sigma', 'sigma tau', 'tau zeta', 'zeta phi', 'zeta epsilon'):
        (p, rp), (q, rq) = (at[name] for name in pair.split())
        u = (q - p) / np.linalg.norm(q - p)
        geos.append(ribbon(np.array([p + u * (rp + 0.0012), q - u * (rq + 0.0012)]), 0.0015, 0.0018, z0=T - 0.0004, taper=0.12, slot='trim'))
    return geos


def _hinge_knuckles(runs, y, z, pin=False):
    geos = [tube([(-0.153, y, z), (0.153, y, z)], 0.0075, sides=24, slot='dark')] if pin else []
    for x0, x1 in runs:
        length = x1 - x0
        profile = [(0.007, 0), (0.012, 0), (0.015, 0.004), (0.015, length - 0.004),
                   (0.012, length), (0.007, length)]
        geos.append(lathe(profile, seg=28, closed_profile=True, slot='trim').xform(M((x0, y, z), (0, 0, -90))))
    return geos


# ---------------------------------------------------------------- parts


def body():
    geos = []
    # plinth with mouldings
    pl = [(-(WB / 2 + 0.028), -(D / 2 + 0.028), 1), ((WB / 2 + 0.028), -(D / 2 + 0.028), 1), ((WB / 2 + 0.028), (D / 2 + 0.028), 1), (-(WB / 2 + 0.028), (D / 2 + 0.028), 1)]
    pdeco = [ribbon(_border(pl, 0.012, 0.010), 0.004, 0.004, z0=BASE - 0.001, closed=True, slot='trim')]
    plinth = _plate(outline(pl, 2), pdeco, BASE, bevel=0.008, step=0.014, grid=0.030, slot='gold')
    for g in [plinth] + pdeco:
        geos.append(g.xform(M((0, 0, 0), (-90, 0, 0))))
    # back panel (decorated face toward -z)
    # let into the side walls and the plinth: flush faces would fight for the same plane
    back = _panel_outline(0.003, BASE - 0.003, H)
    bgeos = [_frame(_panel_outline(0.02, BASE + 0.02, H - 0.02), 0.026, 0.01, base=T - 0.002)]
    bgeos.append(ribbon(_border(_panel_outline(0.06, BASE + 0.06, H - 0.06), 0, 0.010), 0.004, 0.004, z0=T - 0.001, closed=True, slot='trim'))
    for s in (-1, 1):
        bgeos.append(_scroll(0.12 * s, 0.62, 0.05, 1.6, math.pi / 2, s, z=T - 0.001))
        bgeos.append(_scroll(0.12 * s, 0.24, 0.05, 1.6, -math.pi / 2, -s, z=T - 0.001))
    bgeos.append(ribbon(np.array([(0.0, 0.16), (0.0, 0.7)]), 0.005, 0.005, z0=T - 0.001, taper=0.2, slot='trim'))
    bgeos += _balls([(0.0, 0.43)], r=0.022, slot='pale', z=T)
    bgeos.append(_plate(outline(back, 2), bgeos, T, bevel=0.006, step=0.014, grid=0.026, slot='gold'))
    for g in bgeos:
        geos.append(g.xform(M((0, 0, -D / 2 + T), (0, 180, 0))))
    # side panels
    for s in (-1, 1):
        side = [(-(D / 2 - 0.002), BASE - 0.004, 1), ((D / 2 - 0.002), BASE - 0.004, 1), ((D / 2 - 0.002), H, 1), (-(D / 2 - 0.002), H, 1)]
        inner = [(-(D / 2 - 0.03), BASE + 0.03, 1), ((D / 2 - 0.03), BASE + 0.03, 1), ((D / 2 - 0.03), H - 0.03, 1), (-(D / 2 - 0.03), H - 0.03, 1)]
        sg = [_frame(inner, 0.022, 0.01, base=T - 0.002)]
        cx = 0.0
        for (yy, st, sg_) in [(0.66, math.pi / 2, 1), (0.66, math.pi / 2, -1), (0.22, -math.pi / 2, 1), (0.22, -math.pi / 2, -1)]:
            sg.append(_scroll(cx + 0.09 * sg_, yy, 0.045, 1.5, st, sg_ if yy > 0.4 else -sg_, z=T - 0.001))
        sg.append(ribbon(spline([(cx, 0.14), (cx - 0.03, 0.3), (cx, 0.43), (cx + 0.03, 0.56), (cx, 0.72)], False, 10), 0.005, 0.005, z0=T - 0.001, taper=0.2, slot='trim'))
        ring = lathe([(0.062 + 0.012 * math.sin(a), -0.012 * math.cos(a)) for a in np.linspace(0, math.tau, 13)[:-1]],
                     seg=64, closed_profile=True, slot='trim').xform(M((cx, 0.56, T + 0.035), (90, 0, 0)))
        boss = lathe([(0.0, -0.0015), (0.03, -0.0015), (0.034, 0.01), (0.022, 0.03), (0.0, 0.036)], seg=24, slot='pale').xform(M((cx, 0.62, T), (90, 0, 0)))
        sg += [ring, boss]
        sg += _balls([(cx - 0.12, 0.43), (cx + 0.12, 0.43)], r=0.012, z=T)
        # Cast inserts below the handles, with an incised arrow and a beaded border.
        lip = ellipse(0, 0.381, 0.086, 0.083, n=64)
        insert = [ribbon(lip, 0.004, 0.004, z0=T + 0.003, closed=True, slot='trim')]
        insert.append(studs(FLAT, ellipse(0, 0.381, 0.071, 0.068, n=64), every=0.034, z=T + 0.0044, r=0.0028, h=0.0025))
        shaft = stroke([(-0.034, 0.345), (0.034, 0.415)], 0.010)
        cross = stroke([(-0.036, 0.38), (0.000, 0.344)], 0.010)
        tip = outline([(0.001, 0.418, 1), (0.045, 0.426, 1), (0.043, 0.386, 1), (0.031, 0.407, 1)], 3)
        for k, mark in enumerate((tip, shaft, cross)):  # each at its own height: they cross
            insert.append(slab(mark, t=0.0085 - 0.0007 * k, bevel=0.0026, step=0.0035, slot='pale').xform(M((0, 0, T + 0.004 - 0.0002 * k))))
        medal = ellipse(0, 0.381, 0.089, 0.086, n=64)
        sg += insert + [_plate(medal, insert, 0.009, T - 0.003, bevel=0.0042, step=0.0055, slot='dark')]
        sg.append(_plate(outline(side, 2), sg, T, bevel=0.006, step=0.014, grid=0.026, slot='gold'))
        for g in sg:
            # sheet x runs along depth: rotate so the panel faces ±x, then tilt with the taper
            g.xform(M(r=(0, 90 * s, 0)))
            g.xform(M((s * WB / 2 - s * T, 0, 0), (0, 0, -s * math.degrees(ALPHA))))
            geos.append(g)
    # Fluted columns with turned capitals.
    for sx in (-1, 1):
        for sz in (-1, 1):
            a = np.array([sx * (WB / 2 + 0.004), BASE, sz * (D / 2 + 0.002)])
            b = np.array([sx * (WT / 2 + 0.004), H, sz * (D / 2 + 0.002)])
            geos.append(tube([a - (b - a) * 0.004, b], 0.020, sides=36, slot='gold'))  # foot let into the plinth
            for i in range(12):
                angle = i * math.tau / 12
                shift = 0.019 * np.array([math.cos(angle), 0, math.sin(angle)])
                start = a + 0.075 * (b - a) + shift
                end = b - 0.075 * (b - a) + shift
                geos.append(tube([start, start + (end - start) * 0.035, end - (end - start) * 0.035, end],
                                 [0.0015, 0.0037, 0.0037, 0.0015], sides=8, slot='trim'))
            for p, r in [(a + (b - a) * 0.02, 0.03), (a + (b - a) * 0.08, 0.026), (a + (b - a) * 0.92, 0.026), (a + (b - a) * 0.98, 0.03)]:
                collar = [(r - 0.004, -0.008), (r, -0.008), (r + 0.0048, -0.0022), (r + 0.0056, 0.0), (r + 0.0048, 0.0022), (r, 0.008), (r - 0.004, 0.008)]
                geos.append(lathe(collar, seg=40, closed_profile=True, slot='pale').xform(M(tuple(p))))
            geos.append(ellipsoid(tuple(b + np.array([0, 0.012, 0])), (0.028, 0.02, 0.028), seg=20, rings=12, slot='pale'))
    # dark interior
    liner = lambda w, h: slab(outline([(-w / 2, -h / 2, 1), (w / 2, -h / 2, 1), (w / 2, h / 2, 1), (-w / 2, h / 2, 1)], 2), t=0.002, bevel=0.0008, step=0.05, slot='dark')
    geos.append(liner(WB - 0.04, H - 0.06).xform(M((0, (H + BASE) / 2, -D / 2 + T + 0.001))))
    geos.append(liner(WB - 0.04, D - 0.06).xform(M((0, BASE + 0.001, 0), (-90, 0, 0))))
    for s in (-1, 1):
        side_liner = liner(D - 0.076, H - 0.098).xform(M((0, (H + BASE) / 2, 0), (0, -90 * s, 0)))
        geos.append(side_liner.xform(M((s * (WB / 2 - T - 0.001), 0, 0), (0, 0, -s * math.degrees(ALPHA)))))
    geos += _hinge_knuckles([(-0.145, -0.097), (-0.047, -0.004), (0.004, 0.047), (0.097, 0.145)], H, -D / 2, pin=True)
    geos += _hinge_knuckles([(-0.145, -0.097), (-0.047, -0.004), (0.004, 0.047), (0.097, 0.145)], BASE, D / 2, pin=True)
    # leather straps on the back, riveted top and bottom
    for sx in (-1, 1):
        path = [(sx * 0.14, 0.16, -D / 2 - 0.004), (sx * 0.14, 0.32, -D / 2 - 0.06), (sx * 0.14, 0.52, -D / 2 - 0.07), (sx * 0.14, 0.7, -D / 2 - 0.004)]
        P = spline([(p[1], p[2]) for p in path], False, 10)
        pts = [(sx * 0.14, y, z) for y, z in P]
        geos.append(tube(pts, 0.006, sides=10, ellip=(3.2, 1.0), up=(1, 0, 0), slot='dark'))
        for direction in (-1, 1):
            stitch = [(x + 0.014 * direction, y, z - 0.0043) for x, y, z in pts]
            for k in range(2, len(stitch) - 2, 2):
                geos.append(tube(stitch[k:k + 2], 0.0009, sides=6, slot='trim'))
        for p in (pts[0], pts[-1]):
            geos.append(_dome(0.012, 0.008).xform(M((p[0], p[1], p[2] - 0.006), (0, 180, 0))))
    return geos


def lid():
    """Built around the hinge: origin at (0, H, -D/2); the lid spans toward +z."""
    geos = []
    w = WT / 2 + 0.024
    d = D / 2 + 0.024
    LT = 0.05
    top = [(-w, -d, 1), (w, -d, 1), (w, d, 1), (-w, d, 1)]
    parts = [ribbon(_border(top, 0.016, 0.012), 0.0045, 0.0045, z0=LT - 0.001, closed=True, slot='trim')]
    inner = [(-w + 0.06, -d + 0.06, 1), (w - 0.06, -d + 0.06, 1), (w - 0.06, d - 0.06, 1), (-w + 0.06, d - 0.06, 1)]
    parts.append(_frame(inner, 0.02, 0.012, base=LT - 0.002))
    # the star crown, from the top layer down: each plate is meshed round what stands on it
    crown = [lathe([(0.0, 0.0), (0.05, 0.0), (0.054, 0.01), (0.044, 0.024), (0.022, 0.034), (0.0, 0.037)], seg=40, slot='trim').xform(M((0, 0, LT + 0.016), (90, 0, 0)))]
    crown.append(_plate(outline(star(0, 0, 0.12, 0.05, 4, rot=math.pi / 4), 1), crown, 0.01, LT + 0.009, bevel=0.0035, step=0.005, slot='pale'))
    crown.append(lathe([(0.076 + 0.007 * math.sin(a), -0.006 * math.cos(a)) for a in np.linspace(0, math.tau, 13)[:-1]],
                       seg=64, closed_profile=True, slot='pale').xform(M((0, 0, LT + 0.012), (90, 0, 0))))
    crown.append(_plate(outline(star(0, 0, 0.17, 0.06, 8), 1), crown, 0.012, LT - 0.002, bevel=0.004, step=0.006, slot='trim'))
    parts += crown
    for k in range(8):
        a = math.pi * k / 4 + math.pi / 8
        parts.append(_dome(0.007, 0.006, slot='trim').xform(M((0.1 * math.cos(a), 0.1 * math.sin(a), LT - 0.001))))
    for sx in (-1, 1):
        for sy in (-1, 1):
            parts.append(_dome(0.018, 0.014).xform(M((sx * (w - 0.036), sy * (d - 0.036), LT - 0.001))))
            parts.append(_scroll(sx * (w - 0.127), sy * (d - 0.125), 0.035, 1.3, math.atan2(sy, sx) + math.pi, 1, z=LT - 0.001))
    parts.append(_plate(outline(top, 2), parts, LT, bevel=0.01, step=0.014, grid=0.024, slot='gold'))
    for g in parts:
        # lay the slab flat (sheet y -> -z), lift onto the box and move the origin to the hinge
        g.xform(M((0, 0, 0), (-90, 0, 0)))
        geos.append(g.xform(M((0, 0, D / 2))))
    return geos + _hinge_knuckles([(-0.093, -0.051), (0.051, 0.093)], 0, 0)


def front():
    """The door: origin on its bottom hinge (0, BASE, D/2); decorated face toward +z."""
    geos = []
    y0, y1 = BASE, H - 0.004
    door = _panel_outline(0.024, y0, y1)
    fr = _panel_outline(0.04, y0 + 0.018, y1 - 0.02)
    # on the frame's border: its bead, the corner balls and the lock plate
    parts = [ribbon(_border(fr, 0.015, 0.012), 0.0045, 0.004, z0=T + 0.0115, closed=True, slot='pale')]
    parts += _balls([(x, y) for x, y, _ in fr], r=0.013, slot='pale', z=T + 0.012)
    key = outline([(0, 0.724, 1), (0.035, 0.747), (0.038, 0.777), (0, 0.788),
                   (-0.038, 0.777), (-0.035, 0.747)])
    hole = slab(stroke([(0, 0.748), (0, 0.770)], [0.012, 0.009]),
                t=0.002, bevel=0.0007, step=0.002, slot='dark').xform(M((0, 0, T + 0.0184)))
    parts += [_plate(key, [hole], 0.0203, T - 0.001, bevel=0.004, step=0.004, slot='trim'), hole]
    parts.append(_frame(fr, 0.03, 0.014, base=T - 0.002, castings=parts))
    # One unbroken line per corner, from the lock (or the bead below) into its volute. Everything
    # stays inside the frame: an ornament across it would hit the corner columns as the door drops.
    for s in (-1, 1):
        crown = np.vstack([spline([(0.052 * s, 0.738), (0.100 * s, 0.7475), (0.150 * s, 0.747), (0.196 * s, 0.745)], False, 10)[:-1],
                           spiral(0.196 * s, 0.716, 0.029, 0.005, 1.6, start=math.pi / 2, sign=-s, n=60)])
        parts.append(ribbon(crown, 0.0058, 0.008, z0=T - 0.001, taper=0.16, slot='trim'))
        foot = np.vstack([spline([(0.020 * s, 0.118), (0.060 * s, 0.106), (0.100 * s, 0.1085), (0.140 * s, 0.1035), (0.184 * s, 0.103)], False, 10)[:-1],
                          spiral(0.184 * s, 0.121, 0.018, 0.004, 1.4, start=-math.pi / 2, sign=s, n=50)])
        parts.append(ribbon(foot, 0.005, 0.0065, z0=T - 0.001, taper=0.16, slot='trim'))
        parts += _balls([(0.222 * s, 0.655)], r=0.008, z=T)
    parts += _balls([(0.0, 0.112)], r=0.010, z=T)
    parts += _constellation(-0.122, 0.600, 0.0115)
    for g in centaur_relief(z0=T - 0.001):
        parts.append(g.xform(M((0.0, 0.402, 0.0), (0, 0, 0), (0.98, 0.98, 1.0))))
    # Hinge leaf between the knuckles.
    latch = [(-0.045, y0 + 0.006, 1), (0.045, y0 + 0.006, 1), (0.045, y0 + 0.026, 1), (-0.045, y0 + 0.026, 1)]
    parts.append(slab(outline(latch, 2), t=0.01, bevel=0.003, step=0.006, slot='pale').xform(M((0, 0, T - 0.002))))
    parts.append(_plate(outline(door, 2), parts, T, bevel=0.006, step=0.012, grid=0.014, slot='gold'))
    for g in parts:
        g.xform(M((0, 0, D / 2 - T)))
        geos.append(g.xform(M((0, -BASE, -D / 2))))
    return geos + _hinge_knuckles([(-0.093, -0.051), (0.051, 0.093)], 0, 0)
