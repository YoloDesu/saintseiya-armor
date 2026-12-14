"""Builds the Sanctuary plinth shared by every cloth and exports it as a Draco GLB.

    blender -b --factory-startup --python-exit-code 1 -P tools/blender/build_pedestal.py -- \
        --out public/models/pedestal.glb --lite public/models/pedestal-lite.glb [--preview DIR]

A round Greek crepidoma in marble: a moulded footing, a step and an upper drum carrying a
running key (meander) frieze inlaid in gold. The top is a polished marble floor with gold rings
and the zodiac: twelve signs inlaid around the cloth, each its own node (pedestal_signo0 is
Aries ... pedestal_signo11 is Pisces) so the viewer can light the sign of the open cloth.
Three.js space, metres, top surface at y = 0, footing down to y = -0.22. Materials: marble, gold
and stone (the dark bands behind the frieze and the zodiac, so the gold reads against them).
"""
import argparse
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

from armorkit import bake, blend, kit  # noqa: E402
from armorkit.kit import Surface, ellipse, lathe, ribbon, slab, spline  # noqa: E402

TOP_R = 1.06       # radius of the floor
DRUM_R = 1.075     # upper drum (frieze)
STEP_R = 1.20      # middle step
FOOT_R = 1.30      # footing
SIGN_R = 0.80      # zodiac ring radius on the floor
SIGN_SIZE = 0.125
FRONT = 8          # Sagittarius faces the viewer's default camera; the others follow around the ring
FRONT_DEG = 35.5   # azimuth of the default camera (armor-viewer DEFAULT_AZIMUTH = 0.62 rad)

# ---------------------------------------------------------------- marble body


def profile():
    """Section (r, y) of the plinth, from the centre of the base out and up to the centre of the
    floor, always climbing on the outside. Arcs are the classical mouldings; the floor gets rings
    for the occlusion bake."""
    h = math.pi / 2
    p = []

    def arc(cx, cy, r, a0, a1, n=6):
        p.extend((cx + r * math.cos(a), cy + r * math.sin(a)) for a in np.linspace(a0, a1, n)[1:])

    p += [(0.0, -0.22), (FOOT_R - 0.008, -0.22)]
    arc(FOOT_R - 0.008, -0.212, 0.008, -h, 0.0)                 # chamfered foot
    p += [(FOOT_R, -0.200)]
    arc(FOOT_R, -0.191, 0.009, -h, h, 9)                        # torus
    p += [(FOOT_R - 0.006, -0.178), (STEP_R + 0.010, -0.176)]   # fillet, tread of the footing
    arc(STEP_R + 0.010, -0.166, 0.010, -h, -math.pi, 5)         # cove up into the step
    p += [(STEP_R, -0.140)]
    arc(STEP_R, -0.131, 0.009, -h, h * 0.85, 8)                 # ovolo crowning the step
    p += [(STEP_R - 0.006, -0.121), (DRUM_R + 0.010, -0.120)]   # tread of the step
    arc(DRUM_R + 0.010, -0.110, 0.010, -h, -math.pi, 5)         # cove up into the drum
    p += [(DRUM_R, -0.024)]                                     # drum: the frieze zone
    arc(DRUM_R, -0.016, 0.008, -h, 0.0, 5)                      # cyma under the floor
    arc(DRUM_R + 0.002, -0.006, 0.006, 0.0, h, 5)               # rounded rim, up to the floor
    rings = np.arange(TOP_R - 0.012, 0.0, -0.02)
    p += [(float(r), 0.0) for r in rings] + [(0.0, 0.0)]
    return p


def body():
    return lathe(profile(), seg=256, slot='marble')

# ---------------------------------------------------------------- inlays


def floor_surface(lift=0.0):
    """The floor seen from above: sheet x is world x, sheet y is world -z, normal up."""
    return Surface(lambda x, y: np.stack([x, np.full_like(x, lift), -y], axis=1))


def drum_surface(lift=0.0):
    """The drum seen from outside: sheet x is arc length from the front, y is height."""
    r = DRUM_R + lift
    return Surface(lambda x, y: np.stack([r * np.sin(x / DRUM_R), y, r * np.cos(x / DRUM_R)], axis=1))


BAND_T = 0.0012  # thickness of the dark stone bands


def _line(surf, pts, w, h=0.0012, closed=False, step=0.003):
    return surf.wrap(ribbon(np.asarray(pts, float), w, h, z0=0.0, step=step, closed=closed, taper=0.02 if not closed else 0, slot='gold'))


def frieze():
    """Running key between two bands, inlaid in gold on a band of dark stone around the drum."""
    y0, y1 = -0.098, -0.040
    circ = 2 * math.pi * DRUM_R
    band = [(-circ / 2, y0 - 0.006, 1), (circ / 2, y0 - 0.006, 1), (circ / 2, y1 + 0.0135, 1), (-circ / 2, y1 + 0.0135, 1)]
    stone = drum_surface().wrap(slab(spline(band, True, 2), t=BAND_T, bevel=0.0005, step=0.006, slot='stone'))
    surf = drum_surface(BAND_T)
    n = round(circ / 0.07)
    w = circ / n
    geos = [stone] + [_line(surf, [(-circ / 2, y), (circ / 2, y)], 0.005, h=0.002, step=0.004) for y in (y0, y1 + 0.0075)]
    key = [(0.5, 0.0), (0.5, 3.4), (4.4, 3.4), (4.4, 0.9), (2.2, 0.9), (2.2, 2.2)]
    for k in range(n):
        u0 = -circ / 2 + k * w
        pts = [(u0 + gx * w / 5, y0 + gy * (y1 - y0) / 4) for gx, gy in key]
        geos.append(_line(surf, pts, 0.0048, h=0.002, step=0.002))
    return geos


def floor_rings():
    surf = floor_surface()
    # the zodiac runs on a ring of dark stone
    outer, inner = SIGN_R + 0.105, SIGN_R - 0.105
    geos = [surf.wrap(slab(ellipse(0, 0, outer, outer, n=720), holes=[ellipse(0, 0, inner, inner, n=600)],
                           t=BAND_T, bevel=0.0005, step=0.008, slot='stone'))]
    band_top = floor_surface(BAND_T)
    for r, w in ((outer, 0.006), (inner, 0.006)):
        geos.append(_line(band_top, ellipse(0, 0, r, r, n=720), w, h=0.0016, closed=True, step=0.006))
    for r, w in ((TOP_R - 0.03, 0.006), (TOP_R - 0.055, 0.0035), (0.34, 0.004)):
        geos.append(_line(surf, ellipse(0, 0, r, r, n=720), w, closed=True, step=0.006))
    surf = band_top
    # diamonds between the signs
    for i in range(12):
        a = math.radians((i - FRONT) * 30 + 15 + FRONT_DEG)
        cx, cy = SIGN_R * math.sin(a), -SIGN_R * math.cos(a)
        d = [(cx + 0.016 * math.sin(a), cy - 0.016 * math.cos(a), 1), (cx + 0.008 * math.cos(a), cy + 0.008 * math.sin(a), 1),
             (cx - 0.016 * math.sin(a), cy + 0.016 * math.cos(a), 1), (cx - 0.008 * math.cos(a), cy - 0.008 * math.sin(a), 1)]
        geos.append(surf.wrap(slab(spline(d, True, 2), t=0.0016, bevel=0.0006, step=0.003, slot='gold')))
    return geos

# ---------------------------------------------------------------- the zodiac


def _circle(cx, cy, r):
    return [tuple(p) for p in ellipse(cx, cy, r, r, n=40)] + [tuple(ellipse(cx, cy, r, r, n=40)[0])]


# Each sign as strokes in a unit box ([-0.5, 0.5], y up). Open polylines are smoothed as splines.
GLYPHS = [
    # Aries: the ram's horns over a stem
    [[(0, -0.45), (0, 0.06), (-0.06, 0.3), (-0.2, 0.42), (-0.36, 0.36), (-0.4, 0.18), (-0.28, 0.08)],
     [(0, 0.06), (0.06, 0.3), (0.2, 0.42), (0.36, 0.36), (0.4, 0.18), (0.28, 0.08)]],
    # Taurus: the head and horns
    [_circle(0, -0.16, 0.22), [(-0.42, 0.42), (-0.3, 0.2), (0, 0.08), (0.3, 0.2), (0.42, 0.42)]],
    # Gemini: the twin pillars
    [[(-0.36, 0.42), (0, 0.34), (0.36, 0.42)], [(-0.36, -0.42), (0, -0.34), (0.36, -0.42)],
     [(-0.14, 0.36), (-0.14, -0.36)], [(0.14, 0.36), (0.14, -0.36)]],
    # Cancer: the two claws
    [_circle(-0.2, 0.12, 0.1), [(-0.2, 0.22), (0.08, 0.3), (0.4, 0.12)],
     _circle(0.2, -0.12, 0.1), [(0.2, -0.22), (-0.08, -0.3), (-0.4, -0.12)]],
    # Leo: the mane and tail
    [_circle(-0.24, -0.2, 0.12), [(-0.17, -0.1), (-0.14, 0.24), (0.04, 0.42), (0.24, 0.3), (0.2, 0.0), (0.1, -0.3), (0.24, -0.42), (0.4, -0.32)]],
    # Virgo: the maiden's m with its loop
    [[(-0.42, 0.28), (-0.34, 0.36), (-0.3, 0.2), (-0.3, -0.4)], [(-0.3, 0.18), (-0.2, 0.36), (-0.1, 0.2), (-0.1, -0.4)],
     [(-0.1, 0.18), (0.0, 0.36), (0.1, 0.2), (0.1, -0.2), (0.2, -0.42)], [(0.1, -0.02), (0.3, 0.06), (0.36, -0.14), (0.22, -0.3), (0.06, -0.44)]],
    # Libra: the scales
    [[(-0.42, -0.3), (0.42, -0.3)], [(-0.42, -0.06), (-0.12, -0.06), (-0.2, 0.14), (0, 0.32), (0.2, 0.14), (0.12, -0.06), (0.42, -0.06)]],
    # Scorpio: the m with the sting
    [[(-0.42, 0.28), (-0.34, 0.36), (-0.3, 0.2), (-0.3, -0.4)], [(-0.3, 0.18), (-0.2, 0.36), (-0.1, 0.2), (-0.1, -0.4)],
     [(-0.1, 0.18), (0.0, 0.36), (0.1, 0.2), (0.1, -0.3), (0.24, -0.36), (0.38, -0.26)], [(0.27, -0.16), (0.38, -0.26), (0.34, -0.39)]],
    # Sagittarius: the arrow
    [[(-0.38, -0.38), (0.38, 0.38)], [(0.06, 0.38), (0.38, 0.38), (0.38, 0.06)], [(-0.26, 0.02), (0.02, -0.26)]],
    # Capricorn: the sea-goat
    [[(-0.42, 0.3), (-0.32, 0.38), (-0.22, 0.1), (-0.12, -0.38)],
     [(-0.12, -0.38), (-0.02, 0.24), (0.1, 0.38), (0.2, 0.14), (0.16, -0.08), (0.3, -0.3), (0.42, -0.14), (0.3, 0.02), (0.16, -0.08)]],
    # Aquarius: the waters
    [[(-0.42, 0.06), (-0.25, 0.22), (-0.08, 0.06), (0.08, 0.22), (0.25, 0.06), (0.42, 0.22)],
     [(-0.42, -0.24), (-0.25, -0.08), (-0.08, -0.24), (0.08, -0.08), (0.25, -0.24), (0.42, -0.08)]],
    # Pisces: the two fish
    [[(-0.3, 0.42), (-0.12, 0.0), (-0.3, -0.42)], [(0.3, 0.42), (0.12, 0.0), (0.3, -0.42)], [(-0.42, 0.0), (0.42, 0.0)]],
]


def sign(i):
    """Sign i (0 = Aries) at its place on the ring, upright for someone standing outside."""
    surf = floor_surface(BAND_T)
    a = math.radians((i - FRONT) * 30 + FRONT_DEG)
    cx, cy = SIGN_R * math.sin(a), -SIGN_R * math.cos(a)
    up = np.array([-math.sin(a), math.cos(a)])
    right = np.array([math.cos(a), math.sin(a)])
    geos = []
    for stroke in GLYPHS[i]:
        pts = np.array([np.array([cx, cy]) + SIGN_SIZE * (gx * right + gy * up) for gx, gy in stroke])
        closed = np.allclose(pts[0], pts[-1])
        path = pts[:-1] if closed else spline([tuple(p) for p in pts], False, 10)
        geos.append(_line(surf, path, 0.0058, h=0.0016, closed=closed, step=0.0016))
    return geos

# ---------------------------------------------------------------- build


def build():
    root = blend.make_object('pedestal', [body()] + frieze() + floor_rings())
    for i in range(12):
        blend.make_object(f'pedestal_signo{i}', sign(i), parent=root)
    return root


def verify(path):
    import json
    import struct
    with open(path, 'rb') as fh:
        data = fh.read()
    length, _ = struct.unpack_from('<II', data, 12)
    doc = json.loads(data[20:20 + length])
    names = {n.get('name') for n in doc['nodes']}
    missing = [n for n in ['pedestal'] + [f'pedestal_signo{i}' for i in range(12)] if n not in names]
    assert not missing, f'missing nodes: {missing}'
    mats = {m.get('name') for m in doc['materials']}
    assert mats == {'marble', 'gold', 'stone'}, f'unexpected materials: {mats}'
    prims = [p for m in doc['meshes'] for p in m['primitives']]
    assert all('COLOR_0' in p['attributes'] and 'KHR_draco_mesh_compression' in p['extensions'] for p in prims)
    tris = sum(doc['accessors'][p['indices']]['count'] // 3 for p in prims)
    print(f'[verify] {len(names)} nodes, {tris:,} triangles: OK', flush=True)


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--out')
    ap.add_argument('--preview')
    ap.add_argument('--views', default='0:28,35:12,0:70')
    ap.add_argument('--size', type=int, default=900)
    ap.add_argument('--lite', help='also export a coarser copy for phones and modest GPUs')
    ap.add_argument('--lite-detail', type=float, default=1.6,
                    help='kit DETAIL of the lite copy: it is rebuilt coarser, not decimated (decimation\n'
                         'folds the half-millimetre bevels of the inlays and the marble shows the bent normals)')
    args = ap.parse_args(argv)
    import bpy  # noqa: F401  (Blender only)
    root = make(args.preview, args.views, args.size)
    if args.out:
        export(args.out)
    if args.lite:
        kit.DETAIL = args.lite_detail
        make(None, args.views, args.size)
        export(args.lite)
    _ = root


def make(preview, views, size):
    """Builds, audits and bakes the plinth at the kit's current DETAIL."""
    blend.reset()
    root = build()
    objs = [root] + list(root.children_recursive)
    problems = blend.audit(objs)
    assert not problems, 'mesh audit failed:\n' + '\n'.join(problems)
    print(f'[pedestal] DETAIL {kit.DETAIL}: {blend.count_tris(objs):,} tris', flush=True)
    bake.bake_groups(bake.groups_for([root], together=('pedestal',)))
    if preview:
        os.makedirs(preview, exist_ok=True)
        cams = [tuple(float(v) for v in p.split(':')) for p in views.split(',')]
        blend.render_views(objs, os.path.join(preview, 'pedestal'), cams, size)
    return root


def export(path):
    blend.export_glb(os.path.abspath(path))
    print(f'[export] {path} {os.path.getsize(path) / 1e6:.2f} MB', flush=True)
    verify(os.path.abspath(path))


if __name__ == '__main__':
    main()
