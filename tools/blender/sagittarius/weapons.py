"""Cast display bow and arrow. The grip, nocks and arrow axis match the viewer poses."""
import math

import numpy as np

from armorkit.kit import Geo, M, Surface, _cap, _hex, coarse, dense, lathe, min_dist, orient, spiral, spline, tube
from .common import chase_depth, chased_plate, groove_guides, interp, outline, plate_rim

TIP = (0.62, -0.16)

# Length station, sweep in the sagittal plane, half-width and half-thickness.
# The two recurves round the string pivots and end in thin, forward-swept horns.
LIMB = [(0.055, 0.001, 0.023, 0.015), (0.095, 0.013, 0.033, 0.021),
        (0.148, 0.029, 0.054, 0.025), (0.235, 0.061, 0.045, 0.020),
        (0.328, 0.066, 0.032, 0.018), (0.423, 0.047, 0.036, 0.017),
        (0.520, 0.005, 0.040, 0.014), (0.575, -0.064, 0.035, 0.012),
        (0.620, -0.147, 0.025, 0.010), (0.658, -0.160, 0.017, 0.008),
        (0.691, -0.126, 0.012, 0.006), (0.716, -0.066, 0.009, 0.0045),
        (0.746, -0.011, 0.006, 0.0025), (0.754, 0.019, 0.000, 0.000)]


# Sheet unit of the limb faces: the cross coordinate (-1..1 edge to edge) is laid out in metres
# at the limb's typical half-width, so the engravings are drawn and meshed in near-isotropic space.
UNIT = 0.048


def _limb_marks():
    """The engravings of one limb face as (path, width, depth) in (cross, length) coordinates;
    widths are fractions of the face's half-width."""
    marks = []
    for x in (-0.78, 0.78):
        marks.append((np.array([(x, 0.107), (x, 0.555), (x * 0.63, 0.613)]), 0.086, 0.0020))
    for cy, rx, ry, sign in [(0.167, 0.51, 0.048, 1), (0.31, 0.51, 0.063, -1), (0.464, 0.49, 0.061, 1)]:
        # Curl inside a drawn-out flame. Use isotropic millimetres in the unwrapped face.
        line = spiral(0, cy, 1, 0.10, 1.13, start=math.pi * 0.5, sign=sign, n=96)
        line[:, 0] *= rx * 0.048
        line[:, 1] = cy + (line[:, 1] - cy) * ry
        marks.append((line / np.array([0.048, 1]), 0.090, 0.0031))
    for p in [[(-0.55, 0.114), (-0.63, 0.165), (-0.31, 0.208), (0.58, 0.22), (0.56, 0.28)],
              [(-0.6, 0.287), (-0.53, 0.342), (0.38, 0.366), (0.58, 0.407), (0.49, 0.456)],
              [(-0.56, 0.469), (-0.40, 0.52), (0.34, 0.542), (0.34, 0.575)]]:
        marks.append((spline(p, False, 18), 0.073, 0.0023))
    unit = np.array([UNIT, 1.0])
    return [(np.asarray(p) * unit, w * UNIT, d) for p, w, d in marks]


def _limb():
    """One limb: two cast faces (front and back) meeting in rounded edges. Each face is meshed
    like a chased plate (a constrained triangulation with rows of points along every engraving),
    not as a plain grid: grooves cut into a grid came out stair-stepped."""
    stations, centers, widths, depths = np.array(LIMB).T
    marks = _limb_marks()
    h = min(coarse(0.0020), 0.0050)
    y0, y1 = stations[0], 0.750  # the last millimetres close in a fan on the point
    ys = np.linspace(y0, y1, max(24, int(round((y1 - y0) / h))) + 1)
    # The edge rounds over steeply: lines of points at the cosine spacing of the ring.
    step = math.tau / dense(110, 44)
    edge_c = [math.cos(k * step) for k in range(1, 40) if math.cos(k * step) > 0.925]
    lines = [np.stack([np.full(len(ys), sx * c * UNIT), ys], axis=1) for c in edge_c for sx in (-1, 1)]
    U = UNIT
    across = np.concatenate([[-U], -np.array(edge_c[::-1]) * U, np.array(edge_c) * U, [U]])
    xs = np.unique(np.concatenate([np.linspace(-U, U, max(6, int(round(2 * U / h))) + 1), across]))
    bottom = np.stack([xs, np.full(len(xs), y0)], axis=1)
    right = np.stack([np.full(len(ys) - 2, U), ys[1:-1]], axis=1)
    top = np.stack([xs[::-1], np.full(len(xs), y1)], axis=1)
    left = np.stack([np.full(len(ys) - 2, -U), ys[::-1][1:-1]], axis=1)
    bnd = orient(np.vstack([bottom, right, top, left]), True)
    g = h * 1.15
    grid = _hex(np.array([-U, y0]), np.array([U, y1]), g)
    band = edge_c[-1] * U - g * 0.4
    grid = grid[np.abs(grid[:, 0]) < band]
    guides = groove_guides(marks)
    if len(guides):
        grid = grid[min_dist(grid, guides) > g * 0.7]
        guides = guides[(np.abs(guides[:, 0]) < U * 0.999) & (guides[:, 1] > y0 + 1e-4) & (guides[:, 1] < y1 - 1e-4)]
    interior = np.vstack([grid, guides] + [L[1:-1] for L in lines])
    interior = interior[min_dist(interior, bnd) > 2e-5]
    uv, tris, _ = _cap(bnd, [bnd], interior, 1e-6)
    cross = np.clip(uv[:, 0] / U, -1, 1)
    y = uv[:, 1]
    width, center, depth = (interp(y, stations, v) for v in (widths, centers, depths))
    # Angular planes at the edges, a longitudinal crown and a secondary bevel.
    edge = np.abs(cross)
    shoulder = np.sqrt(np.maximum(0, 1 - edge ** 5))
    crown = 1.0 - 0.20 * edge ** 0.82 + 0.075 * np.exp(-((edge - 0.80) / 0.085) ** 2)
    cuts = chase_depth(uv, marks)
    lift = np.maximum(0, depth * shoulder * crown - cuts * shoulder)
    z = center + cross * width
    n = len(uv)
    V = np.vstack([np.stack([lift, y, z], axis=1), np.stack([-lift, y, z], axis=1)])
    # (cross, length) is counter-clockwise seen from -x: the front face (+x) is wound the other way
    F = [tuple(t) for t in tris[:, ::-1].tolist()] + [tuple(t) for t in (tris + n).tolist()]
    # Close the end inside the grip with a flat cap and the point with a fan.
    def rim(at):
        idx = np.flatnonzero(np.abs(y - at) < 1e-6)
        idx = idx[np.argsort(uv[idx, 0])]
        return list(idx) + [i + n for i in idx[::-1][1:-1]]
    F.append(tuple(rim(y0)))
    apex = len(V)
    V = np.vstack([V, [(0.0, stations[-1], centers[-1])]])
    loop = rim(y1)
    F.extend((loop[(k + 1) % len(loop)], loop[k], apex) for k in range(len(loop)))
    return Geo(V.tolist(), F, 'gold')


def bow():
    blade = _limb()
    geos = [blade, blade.copy().xform(M(s=(1, -1, 1)))]
    handle = [(0, -0.094), (0.022, -0.094), (0.027, -0.083), (0.024, -0.061),
              (0.020, -0.044), (0.017, -0.022), (0.016, 0), (0.017, 0.022),
              (0.020, 0.044), (0.024, 0.061), (0.027, 0.083), (0.022, 0.094), (0, 0.094)]
    geos.append(lathe(handle, seg=56, rz=0.91, slot='gold'))
    for s in (-1, 1):
        for y in (0.063, 0.083):
            ferrule = lathe([(0.021, -0.004), (0.025, -0.003), (0.027, 0), (0.025, 0.003),
                             (0.022, 0.004)], seg=48, closed_profile=True, rz=0.92, slot='trim')
            geos.append(ferrule.xform(M((0, s * y, 0.001))))
        # Nock collars are recessed into the limbs, flush with the knot in the display string.
        for x in (-1, 1):
            boss = lathe([(0, 0), (0.009, 0), (0.010, 0.003), (0.007, 0.004), (0, 0.004)],
                         seg=32, slot='trim')
            geos.append(boss.xform(M((0.008 * x, s * TIP[0], TIP[1]), (0, 0, -90 * x))))
    for start in (0, math.pi):
        angle = np.linspace(start, start + math.tau * 5, 160)
        y = np.linspace(-0.052, 0.052, len(angle))
        r = 0.017 + 0.0042 * (y / 0.052) ** 2
        path = np.stack([r * np.cos(angle), y, 0.91 * r * np.sin(angle)], axis=1)
        geos.append(tube(path, 0.0017, sides=10, slot='dark'))
    return geos


def arrow():
    geos = [tube([(0, 0, 0.006), (0, 0, 0.864)], 0.0063, sides=20, step=0.06, slot='gold')]
    # Blade with a central ridge, hooked shoulders and matching facets on its reverse.
    head = outline([(0, -0.022, 1), (0.026, 0.024), (0.044, 0.034, 1), (0.033, 0.076),
                    (0.019, 0.119), (0, 0.176, 1), (-0.019, 0.119), (-0.033, 0.076),
                    (-0.044, 0.034, 1), (-0.026, 0.024)])
    face = Surface(lambda x, y: np.stack([x, y, 0.013 * np.exp(-(x / 0.017) ** 2) *
                                          np.sin(np.pi * np.clip((y + 0.03) / 0.215, 0, 1))], axis=1))
    marks = [(spline([(s * 0.032, 0.046), (s * 0.023, 0.076), (s * 0.010, 0.119), (0, 0.158)], False, 10),
              0.002, 0.0025) for s in (-1, 1)]
    for sign in (-1, 1):
        # each half ends at the blade's middle plane, so their side walls meet without overlapping
        g = chased_plate(face, head, 0.0034, marks, bevel=0.0016, step=0.0026, slot='trim')
        geos.append(g.xform(M(s=(1, 1, sign))).xform(M((0, 0, 0.82), (90, 0, 0))))
    for z, r in [(0.008, 0.010), (0.146, 0.009), (0.752, 0.009), (0.814, 0.014)]:
        geos.append(lathe([(0.006, -0.008), (r, -0.006), (r, 0.005), (0.006, 0.011)], seg=24,
                          closed_profile=True, slot='trim').xform(M((0, 0, z), (90, 0, 0))))
    vane = outline([(0, 0, 1), (0.021, 0.015, 1), (0.019, 0.043), (0.011, 0.110), (0, 0.131, 1)])
    vane_surf = Surface(lambda x, y: np.stack([x, y, -2.5 * (x - 0.008) ** 2], axis=1))
    ribs = [(spline([(0.003, 0.022 + i * 0.011), (0.007, 0.027 + i * 0.011),
                     (0.016 - i * 0.0013, 0.037 + i * 0.011)], False, 6), 0.0014, 0.0015) for i in range(6)]
    for k in range(3):
        rotate = M(r=(0, 0, k * 120)) @ M((0.004, 0, 0.017), (90, 0, 0))
        cast = chased_plate(vane_surf, vane, 0.005, ribs, bevel=0.0018, step=0.0026)
        edge = plate_rim(vane_surf, vane, 0.0039, 0.0009, 0.0011, 0.0044, 'trim')
        geos += [g.xform(rotate) for g in (cast, edge)]
    return geos
