"""Hand-drawn contours and depth profiles for the cast centaur on Pandora's door."""

import numpy as np

from armorkit.kit import M, min_dist, resample, ribbon, slab, spline, stroke, tube
from .common import groove_guides, outline


def _edge_distance(xy, contour, blur):
    """Distance to the outline with its ridge rounded. Along the middle of a limb the plain distance
    has a crease, and the hex grid turns a crease into a row of teeth; averaging over a disc that
    never reaches the outline rounds it and leaves the slopes as they are."""
    d = min_dist(xy, contour)
    r = np.minimum(blur, 0.55 * d)
    ring = [min_dist(xy + r[:, None] * (np.cos(a), np.sin(a)), contour) for a in np.arange(8) * np.pi / 4]
    return (d + np.sum(ring, axis=0)) / 9


def _cast(contour, base, rise, shoulder, masses=(), cuts=(), slot='gold', step=0.0031):
    """Sculpt the face of a casting. Volumes and chase marks share the same continuous skin."""
    cuts = [(spline(path, False, 7), width, h) for path, width, h in cuts]
    guides = groove_guides([c for c in cuts if c[1] < 0.005])  # the grid already follows the wide, soft clefts
    # High-relief sculpting displaces cap vertices vertically into steep hills/cuts; keep an
    # explicit dense grid tied to `step` rather than using slab()'s coarse flat-plate cap grid.
    g = slab(contour, t=0.004, bevel=0.0018, step=step, grid=step * 1.15, slot=slot, guides=guides if len(guides) else None)
    cap = g.V[:, 2] > 0.002
    xy = g.V[cap, :2]
    d = _edge_distance(xy, resample(contour, step * 0.35), shoulder * 0.25)
    f = np.clip(d / shoulder, 0, 1)
    f = (f * (2 - f)) ** 0.74
    x, y = xy.T
    depth = np.full(len(x), rise)
    for cx, cy, sx, sy, h in masses:
        depth += h * np.exp(-((x - cx) / sx) ** 2 - ((y - cy) / sy) ** 2)
    for path, width, h in cuts:
        d = min_dist(xy, resample(path, width * 0.35, False))
        depth -= h * np.exp(-np.square(d / width))
    g.V[cap, 2] += f * np.maximum(depth, 0.0)
    return g.xform(M((0, 0, base)))


# How much deeper the lower layers (tail, far legs, ground) sit in the door than the barrel, so
# that no two castings share the plane of their undersides.
SINK = 0.0005


def centaur_relief(z0):
    # The far legs and tail are lower than the barrel. Hooves are shaped into their silhouettes.
    tail = [(-0.122, 0.007), (-0.174, 0.017), (-0.203, -0.019), (-0.207, -0.085),
            (-0.217, -0.137, 1), (-0.196, -0.120), (-0.187, -0.152, 1), (-0.176, -0.101),
            (-0.185, -0.048), (-0.160, -0.031), (-0.134, -0.038)]
    tail_cuts = [([(-0.171 - i * 0.006, -0.013), (-0.187 - i * 0.007, -0.064),
                   (-0.188 - i * 0.006, -0.112)], 0.0024, 0.003) for i in range(3)]
    geos = [_cast(outline(tail), -SINK, 0.013 + SINK, 0.015, cuts=tail_cuts, slot='trim')]
    far = [
        [(-0.096, -0.03), (-0.052, -0.051), (-0.053, -0.113), (-0.035, -0.151),
         (-0.052, -0.201), (-0.025, -0.222, 1), (-0.061, -0.224, 1), (-0.072, -0.21),
         (-0.06, -0.154), (-0.079, -0.132), (-0.112, -0.074)],
        [(0.025, -0.026), (0.074, -0.042), (0.102, -0.09), (0.14, -0.113), (0.156, -0.163),
         (0.179, -0.174, 1), (0.148, -0.185, 1), (0.13, -0.146), (0.095, -0.134), (0.058, -0.121), (0.036, -0.081)],
    ]
    geos += [_cast(outline(leg), -SINK, 0.012 + SINK, 0.015, slot='trim') for leg in far]
    silhouette = [(-0.193, -0.027), (-0.176, 0.019), (-0.121, 0.036), (-0.062, 0.027),
                  (-0.012, 0.034), (0.035, 0.055), (0.057, 0.103), (0.084, 0.109), (0.106, 0.05),
                  (0.108, 0.004), (0.089, -0.049), (0.068, -0.077), (0.027, -0.093), (-0.041, -0.089),
                  (-0.080, -0.074), (-0.135, -0.078), (-0.173, -0.069)]
    masses = [(-0.149, -0.021, 0.046, 0.051, 0.014), (-0.039, -0.019, 0.070, 0.053, 0.011),
              (0.071, -0.018, 0.036, 0.060, 0.015), (0.077, 0.066, 0.025, 0.036, 0.010)]
    cuts = [([(-0.104, -0.011), (-0.09, -0.036), (-0.099, -0.055)], 0.006, 0.006),
            ([(0.032, 0.016), (0.019, -0.016), (0.03, -0.050)], 0.006, 0.006),
            ([(-0.074, -0.059), (-0.028, -0.068), (0.005, -0.061)], 0.004, 0.004)]
    geos.append(_cast(outline(silhouette), 0, 0.020, 0.028, masses, cuts))

    near = [
        ([(-0.181, -0.020), (-0.158, 0.008), (-0.122, -0.002), (-0.103, -0.036), (-0.114, -0.080), (-0.152, -0.127), (-0.146, -0.156),
          (-0.164, -0.208), (-0.14, -0.225, 1), (-0.183, -0.225, 1), (-0.183, -0.205), (-0.169, -0.156), (-0.177, -0.116)],
         (-0.146, -0.046), [(-0.171, -0.202), (-0.168, -0.211), (-0.152, -0.213)]),
        ([(0.036, -0.012), (0.056, 0.016), (0.083, 0.006), (0.091, -0.030), (0.086, -0.068), (0.067, -0.115), (0.065, -0.176),
          (0.08, -0.201), (0.099, -0.219, 1), (0.062, -0.224, 1), (0.05, -0.206), (0.045, -0.158), (0.043, -0.117), (0.034, -0.073)],
         (0.063, -0.034), [(0.058, -0.204), (0.072, -0.207), (0.080, -0.214)]),
    ]
    for leg, (x, y), hoof in near:
        # the thigh stands proud of the barrel all round, a plate of its own instead of a chance crossing
        geos.append(_cast(outline(leg), 0.008, 0.018, 0.014, [(x, y, 0.036, 0.048, 0.019)], [(hoof, 0.0025, 0.004)]))

    # Cuirass and raised greaves follow the anatomy instead of flattening the silhouette.
    bard = [(-0.119, 0.011), (-0.082, 0.018), (-0.016, 0.021), (0.031, 0.033, 1), (0.011, 0.004),
            (0.009, -0.033), (-0.043, -0.057), (-0.092, -0.041), (-0.106, -0.016)]
    geos.append(_cast(outline(bard), 0.028, 0.013, 0.022, cuts=[
        ([(-0.101, 0.001), (-0.081, -0.013), (-0.046, -0.032), (-0.002, -0.015)], 0.0032, 0.005),
        ([(-0.065, 0.007), (-0.03, 0.001), (0.004, 0.014)], 0.0031, 0.004),
    ], slot='trim'))
    torso = [(0.046, 0.033), (0.091, 0.049), (0.099, 0.103), (0.088, 0.13), (0.049, 0.134),
             (0.023, 0.105), (0.044, 0.083), (0.040, 0.059)]
    geos.append(_cast(outline(torso), 0.023, 0.019, 0.017, [(0.068, 0.098, 0.024, 0.028, 0.013)], cuts=[
        ([(0.051, y), (0.066, y - 0.004), (0.087, y + 0.005)], 0.0025, 0.004) for y in (0.056, 0.069, 0.084)
    ], slot='trim'))

    profile = [(0.06, 0.122), (0.053, 0.153), (0.058, 0.177), (0.077, 0.19), (0.096, 0.181),
               (0.102, 0.163), (0.115, 0.152, 1), (0.106, 0.148, 1), (0.108, 0.137),
               (0.102, 0.125), (0.084, 0.122), (0.077, 0.111)]
    geos.append(_cast(outline(profile), 0.0222, 0.0238, 0.013, [
        (0.09, 0.145, 0.011, 0.025, 0.006), (0.106, 0.155, 0.007, 0.009, 0.005),
    ], [([(0.083, 0.162), (0.096, 0.161), (0.100, 0.157)], 0.002, 0.007),
        ([(0.099, 0.139), (0.106, 0.139)], 0.0017, 0.005)], step=0.0014))
    helm = [(0.043, 0.132), (0.043, 0.17), (0.056, 0.195), (0.056, 0.222, 1), (0.076, 0.201),
            (0.092, 0.197), (0.112, 0.18, 1), (0.097, 0.168), (0.070, 0.17), (0.065, 0.146), (0.055, 0.131)]
    geos.append(_cast(outline(helm), 0.030, 0.023, 0.013, cuts=[
        ([(0.051, 0.149), (0.055, 0.177), (0.068, 0.186), (0.096, 0.180)], 0.002, 0.004),
    ], slot='trim', step=0.0016))
    for path, widths, base, h in [
        ([(0.054, 0.107), (0.125, 0.112), (0.186, 0.137)], [0.033, 0.019, 0.018], 0.021, 0.017),
        # the draw arm in two plates: a single stroke folds over itself at so tight an elbow
        ([(0.076, 0.115), (0.044, 0.1165), (0.016, 0.116)], [0.028, 0.023, 0.018], 0.026, 0.016),
        ([(0.016, 0.117), (0.036, 0.1325), (0.055, 0.147)], [0.018, 0.017, 0.013], 0.0275, 0.018),
    ]:
        geos.append(_cast(stroke(spline(path, False, 10), widths), base, h, 0.011, slot='trim', step=0.0022))

    bow = spline([(0.163, 0.274), (0.178, 0.247), (0.192, 0.185), (0.187, 0.137),
                  (0.203, 0.086), (0.194, 0.026), (0.178, -0.004)], False, 10)
    geos.append(_cast(stroke(bow, [0.004, 0.017, 0.013, 0.021, 0.014, 0.016, 0.004]),
                      0.008, 0.013, 0.009, slot='pale', step=0.0018))
    # one straight run per half of the string: a line cannot turn that sharply at the nock
    for i, tip in enumerate([(0.163, 0.274), (0.178, -0.004)]):
        geos.append(ribbon(np.array([tip, (0.054, 0.146)]), 0.0017, 0.004, z0=0.009 - 0.0003 * i, step=0.009, taper=0, slot='trim'))
    # drawn to the cheek: over the face, then down to the bow hand it rests on
    geos.append(tube([(0.067, 0.146, 0.0615), (0.216, 0.155, 0.0305)], 0.0023, sides=14, slot='pale'))
    head = [(0.208, 0.144, 1), (0.236, 0.157, 1), (0.206, 0.166, 1), (0.213, 0.155, 1)]
    geos.append(_cast(outline(head, 3), 0.0265, 0.005, 0.006, slot='pale', step=0.0018))
    ground = stroke(spline([(-0.207, -0.245), (-0.110, -0.241), (0.021, -0.247), (0.130, -0.240), (0.205, -0.245)], False, 8),
                    [0.003, 0.012, 0.015, 0.012, 0.003])
    geos.append(_cast(ground, -SINK, 0.007 + SINK, 0.008, slot='trim'))
    return [g.xform(M((0, 0, z0))) for g in geos]
