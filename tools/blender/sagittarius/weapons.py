"""Cast display bow and arrow. The grip, nocks and arrow axis match the viewer poses."""
import math

import numpy as np

from armorkit.kit import Geo, M, Surface, dense, lathe, spiral, spline, tube
from .common import chase_depth, chased_plate, interp, outline, plate_rim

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


def _limb():
    stations, centers, widths, depths = np.array(LIMB).T
    y = np.linspace(stations[0], stations[-1], dense(640, 160), endpoint=False)
    around = np.linspace(0, math.tau, dense(150, 48), endpoint=False)
    cross, face = np.cos(around)[None, :], np.sin(around)[None, :]
    width = interp(y, stations, widths)[:, None]
    center = interp(y, stations, centers)[:, None]
    depth = interp(y, stations, depths)[:, None]
    y, cross = np.broadcast_arrays(y[:, None], cross)
    z = center + cross * width
    # Angular planes at the edges, a longitudinal crown and a secondary bevel.
    edge = np.abs(cross)
    shoulder = np.sqrt(np.maximum(0, 1 - edge ** 5))
    crown = 1.0 - 0.20 * edge ** 0.82 + 0.075 * np.exp(-((edge - 0.80) / 0.085) ** 2)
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
    # Width is expressed as a fraction of the local limb. Convert only that axis before cutting.
    unit = np.array([0.048, 1])
    cuts = chase_depth(np.stack([cross, y], axis=-1).reshape(-1, 2) * unit,
                       [(p * unit, w * 0.048, d) for p, w, d in marks]).reshape(y.shape)
    x = np.sign(face) * np.maximum(0, depth * shoulder * crown - cuts * shoulder)
    vertices = np.stack([x, y, z], axis=-1).reshape(-1, 3).tolist()
    vertices.append((0, stations[-1], centers[-1]))
    ring = len(around)
    faces = [tuple(range(ring - 1, -1, -1))]
    for i in range(len(y) - 1):
        for j in range(ring):
            k = (j + 1) % ring
            faces.append((i * ring + j, i * ring + k, (i + 1) * ring + k, (i + 1) * ring + j))
    last = (len(y) - 1) * ring
    faces.extend((last + j, last + (j + 1) % ring, len(vertices) - 1) for j in range(ring))
    return Geo(vertices, faces, 'gold')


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
    geos = [tube([(0, 0, 0.006), (0, 0, 0.864)], 0.0063, sides=28, step=0.012, slot='gold')]
    # Blade with a central ridge, hooked shoulders and matching facets on its reverse.
    head = outline([(0, -0.022, 1), (0.026, 0.024), (0.044, 0.034, 1), (0.033, 0.076),
                    (0.019, 0.119), (0, 0.176, 1), (-0.019, 0.119), (-0.033, 0.076),
                    (-0.044, 0.034, 1), (-0.026, 0.024)])
    face = Surface(lambda x, y: np.stack([x, y, 0.013 * np.exp(-(x / 0.017) ** 2) *
                                          np.sin(np.pi * np.clip((y + 0.03) / 0.215, 0, 1)) - 0.004], axis=1))
    marks = [(spline([(s * 0.032, 0.046), (s * 0.023, 0.076), (s * 0.010, 0.119), (0, 0.158)], False, 10),
              0.002, 0.0025) for s in (-1, 1)]
    for sign in (-1, 1):
        g = chased_plate(face, head, 0.007, marks, bevel=0.002, step=0.0015, slot='trim')
        geos.append(g.xform(M(s=(1, 1, sign))).xform(M((0, 0, 0.82), (90, 0, 0))))
    for z, r in [(0.008, 0.010), (0.146, 0.009), (0.752, 0.009), (0.814, 0.014)]:
        geos.append(lathe([(0.006, -0.008), (r, -0.006), (r, 0.005), (0.006, 0.011)], seg=32,
                          closed_profile=True, slot='trim').xform(M((0, 0, z), (90, 0, 0))))
    vane = outline([(0, 0, 1), (0.021, 0.015, 1), (0.019, 0.043), (0.011, 0.110), (0, 0.131, 1)])
    vane_surf = Surface(lambda x, y: np.stack([x, y, -2.5 * (x - 0.008) ** 2], axis=1))
    ribs = [(spline([(0.003, 0.022 + i * 0.011), (0.007, 0.027 + i * 0.011),
                     (0.016 - i * 0.0013, 0.037 + i * 0.011)], False, 6), 0.0014, 0.0015) for i in range(6)]
    for k in range(3):
        rotate = M(r=(0, 0, k * 120)) @ M((0.004, 0, 0.017), (90, 0, 0))
        cast = chased_plate(vane_surf, vane, 0.005, ribs, bevel=0.0018, step=0.0014)
        edge = plate_rim(vane_surf, vane, 0.0045, 0.001, 0.0011, 0.0044, 'trim')
        geos += [g.xform(rotate) for g in (cast, edge)]
    return geos
