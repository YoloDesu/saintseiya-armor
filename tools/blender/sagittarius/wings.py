"""Asa (wing: root, arm with two rows of coverts, articulated secondaries and long flame-shaped
primaries with barbs), plus the pauldron helpers the classic ombreira uses (classic.py)."""
import json
import math
from pathlib import Path

import numpy as np

from armorkit import kit
from armorkit.kit import FLAT, M, Geo, Surface, dense, gem_on, lathe, ribbon, slab, spiral, spline, studs, tube
from .common import chased_plate, outline, plate_rim, plate_rivets

# ---------------------------------------------------------------- pauldron


def _pad_surface(h0=0.074, R=0.135, up_out=3.6, up_in=1.6, u_out=0.12, u_in=-0.06, lift=0.0):
    """Sheet (u, v): u runs along the shoulder (outward), v toward the back. Normal points up."""
    def fn(u, v):
        vv = np.clip(v, -R * 0.97, R * 0.97)
        drape = R - np.sqrt(R * R - vv * vv)
        h = h0 + lift - drape * 0.9 + up_out * np.maximum(0, u - u_out) ** 2 + up_in * np.maximum(0, u_in - u) ** 2
        return np.stack([u, h, -v], axis=1)
    return Surface(fn)


def _rings(surf, ctrl, T, insets=(0.008, 0.014), w=(0.003, 0.0018), slot='trim'):
    return [plate_rim(surf, outline(ctrl), i, ww, ww * 0.85, T - 0.001, slot) for i, ww in zip(insets, w)]


# ---------------------------------------------------------------- wing

# Every feather's hinge under the arm, size and angle in each form; the site poses them from the same file.
LAYOUT = json.loads((Path(__file__).resolve().parents[3]
                     / 'src/app/cloths/sagittarius/model/wing.json').read_text(encoding='utf-8'))
FEATHERS, SECONDARIES = len(LAYOUT['primaries']), len(LAYOUT['secondaries'])


def _vane_section(barbs, tier='primary'):
    """Place exact columns on both walls and floor knees of every chased groove while keeping
    smooth inter-groove spans lean. All visible wing feathers (`primary`, `secondary`, `covert`)
    preserve full 6-column groove profiles on BOTH faces (rear coverts show their `-z` face from
    behind); only `small` ankle/hoof/tail tufts omit hidden underside groove columns."""
    upper_cols = (-0.034, -0.024, -0.013, 0.013, 0.024, 0.034)
    lower_cols = (-0.032, -0.022, -0.012, 0.012, 0.022, 0.032)

    def half(grooves, count, cols):
        samples = np.sin(np.linspace(0, math.pi / 2, dense(count, max(8, count // 2))))
        if barbs and grooves:
            for x in grooves:
                samples = samples[np.abs(samples - x) > 0.044]
                samples = np.r_[samples, x + np.array(cols)]
        # Do not stack columns within one 16-bit position step at the lip.
        return np.sort(samples[(samples < 0.996) | (samples == 1)])

    if tier == 'small':
        upper = half([0.34, 0.52, 0.70] if barbs else [], 10, (-0.033, -0.015, 0.015, 0.033))
        lower = half([], 8, ())
    elif tier == 'covert':
        upper = half([0.34, 0.52, 0.70], 13, upper_cols)
        lower = half([0.40, 0.62], 11, lower_cols)
    else:
        upper = half([0.34, 0.52, 0.70], 17, upper_cols)
        lower = half([0.40, 0.62], 13, lower_cols)
    u = np.r_[upper[:0:-1], -upper, -lower[-2:0:-1], lower[:-1]]
    return u[None, :], (np.arange(len(u)) < 2 * len(upper) - 1)[None, :]


def feather(L, w, curl=0.12, slot='gold', rib=True, barbs=True, fine=False, tier='primary'):
    """Polished cast blade feather, as on the collectible figure: lens-shaped section with a raised
    spine, a bevelled facet along both edges and (barbs=True) an engraved line between them.
    Thin crisp edges, a narrow root and a long pointed tip curling back by `curl`."""
    if tier == 'small':
        stations = dense(max(24 if not barbs else 34, int(L / 0.011)), 18)
        section = dense(38 if not barbs else 48, 22)
    else:
        stations = dense(max(48, int(L / 0.0085)), 26)
        section = dense(68, 34)
    s = np.linspace(0, 1, stations)[:, None]
    a = np.linspace(0, math.tau, section, endpoint=False)[None, :]
    u = np.broadcast_to(np.cos(a), (stations, section))
    top = np.sin(a) >= 0
    if fine:
        section_u, top = _vane_section(barbs, tier=tier)
        section = section_u.size
        # Smaller intervals at the ends, where the width changes fastest.
        s = s - 0.76 * np.sin(math.tau * s) / math.tau
        u = np.broadcast_to(section_u, (stations, section))
    au = np.abs(u)
    # planform: narrow quill, widest near a third of the length, long concave taper to the point
    body = np.clip(s / 0.08, 0, 1) ** 0.5
    if fine:
        body = 1 - (1 - np.minimum(s / 0.08, 1)) ** 3
    # The tip pole is at 1.004 L. Taper towards that pole, not to a
    # submillimetre ring one station earlier. Otherwise Draco welds adjacent
    # groove columns near the point on the longer feathers.
    falloff = 1 - s / 1.004 if fine else 1 - s
    hw = w * 0.66 * (0.34 + 0.66 * body) * falloff ** 0.62 * (1 + 0.9 * s * (1 - s))
    hw = np.maximum(hw, 0.0006)
    camber = 0.05 * L * np.sin(math.pi * s) * (1 - s) - curl * L * s ** 3
    x = camber + hw * u * np.where(u < 0, 0.78, 1.0)
    y = L * s + 0.006 * L * au ** 2 * (1 - s)
    T = min(0.0105, w * 0.11) * (1 - 0.65 * s ** 1.6)
    ring = np.sqrt(np.maximum(1 - u * u, 0))
    lens = 0.32 + 0.68 * (1 - au) ** 1.15
    spine = 0.85 * np.exp(-(u / 0.075) ** 2) if rib else 0.0
    facet = 0.22 * np.clip((au - 0.74) / 0.26, 0, 1)
    h_top = T * (lens + spine - facet)
    if barbs:
        # three engraved vanes per side, staggered like the cast feathers of the figure
        for at, start, stop, depth in ((0.34, 0.10, 0.80, 0.34), (0.52, 0.05, 0.90, 0.42), (0.70, 0.14, 0.72, 0.30)):
            fade = np.clip((s - start) / 0.05, 0, 1) * np.clip((stop - s) / 0.12, 0, 1)
            wall = np.clip((np.abs(au - at) / 0.032 - 0.45) / 0.55, 0, 1)
            h_top = h_top - T * depth * fade * (1 - wall * wall * (3 - 2 * wall))
    h_bot = T * (0.30 * lens + 0.35 * spine)
    if barbs:
        # the reverse is cast too: two shallow vanes either side of the spine
        for at, start, stop in ((0.40, 0.12, 0.78), (0.62, 0.18, 0.66)):
            fade = np.clip((s - start) / 0.05, 0, 1) * np.clip((stop - s) / 0.12, 0, 1)
            wall = np.clip((np.abs(au - at) / 0.03 - 0.45) / 0.55, 0, 1)
            h_bot = h_bot - T * 0.11 * fade * (1 - wall * wall * (3 - 2 * wall))
    z0 = 0.004 - 0.083 * y * y - 1.25 * x * x
    z = z0 + np.where(top, h_top, -h_bot) * ring
    vertices = np.stack([x, y, z], axis=-1).reshape(-1, 3).tolist()
    tip = len(vertices)
    vertices.append((camber[-1, 0], L * 1.004, 0.004 - 0.083 * L ** 2 - 1.25 * camber[-1, 0] ** 2))
    faces = [tuple(reversed(range(section)))]
    if fine:
        # Close the curved quill with a fan instead of one non-planar ngon.
        centre = len(vertices)
        vertices.append((0, 0, 0.004))
        faces = [(centre, (j + 1) % section, j) for j in range(section)]
    for i in range(stations - 1):
        for j in range(section):
            k = (j + 1) % section
            faces.append((i * section + j, i * section + k, (i + 1) * section + k, (i + 1) * section + j))
    last = (stations - 1) * section
    for j in range(section):
        faces.append((last + j, last + (j + 1) % section, tip))
    return [Geo(vertices, faces, slot)]


def blade(L, w, curl=0.1, slot='gold', tuck=0.0, tilt=15.0, slant=0.0):
    """Broad cast feather of the classic wing: two flat vanes either side of a crisp spine, parallel
    edges, and a tip cut on the slant toward the leading edge (local -x, outward once hung). It bends
    outward along its length by `curl` and is rolled by `tilt` degrees about its spine, so a row of
    them shingles, each inner blade over the next one out when seen from behind. `tuck` moves the
    quill forward into the arch, and `slant` shears the quill's end so that it follows the slope of the
    arm it hangs from. Plain on purpose: it is the ground for hand-made engraving."""
    n = dense(max(34, int(L / 0.024)), 18)
    s = np.linspace(0, 1, n + 1)[:-1]
    s = (s - 0.62 * np.sin(math.tau * s) / math.tau)[:, None]
    ease = lambda t: t * t * (3 - 2 * t)
    # A blade under the climbing side of the arm has its full width from the sheared end on. On the side
    # that comes down, almost along the blade, the quill opens within the thickness of the arm.
    root = 1 - 0.5 * min(max(-slant, 0), 1)
    h = w / 2 * (root + (1 - root) * ease(np.clip(s * L / 0.055, 0, 1))) * (0.95 + 0.10 * np.sin(math.pi * s))
    # the leading edge runs straight nearly to the point; the trailing edge sweeps across to it
    cut = max(0.62, 1 - 2.5 * w / L)  # the point is about as long as the blade is wide, whatever its length
    lead = -h + 0.45 * h * np.clip((s - 0.86) / 0.14, 0, 1) ** 1.7
    trail = h - 1.55 * h * np.clip((s - cut) / (1 - cut), 0, 1) ** 1.75
    top = [-1, -0.955, -0.80, -0.50, -0.22, -0.045, 0, 0.045, 0.22, 0.50, 0.80, 0.955, 1]
    low = [0.88, 0.45, 0, -0.45, -0.88]
    if kit.DETAIL > 1.5:
        top, low = [-1, -0.94, -0.5, -0.05, 0.05, 0.5, 0.94, 1], [0.6, 0, -0.6]
    u = np.array(top + low, float)[None, :]
    upper = (np.arange(u.size) < len(top))[None, :]
    au = np.abs(u)
    x = (lead + trail) / 2 + (trail - lead) / 2 * u
    T = min(0.0125, w * 0.110) * (1 - 0.45 * s ** 1.5)
    # hollow-ground vanes falling from the spine to a bevelled lip; the spine is rounded over 2-3 mm
    roof = 0.26 + 0.74 * np.clip(1 - np.sqrt(au * au + 0.0016) + 0.02, 0, 1) ** 1.45
    z = np.where(upper, T * roof, -T * (0.24 + 0.34 * (1 - au))) * np.where(au >= 1, 0, 1)
    z = z + math.tan(math.radians(tilt)) * x - 0.9 * x * x
    y = L * s + slant * x * (1 - ease(np.clip(s * L / 0.22, 0, 1)))
    z = z + 0.002 + tuck * np.exp(-(L * s / 0.062) ** 2) - 0.018 * y * y
    x = x - curl * L * s ** 2.3
    m = u.size
    V = np.stack([x, y, z], axis=-1).reshape(-1, 3).tolist()
    tip, root = len(V), len(V) + 1
    hx = -0.55 * float(h[-1, 0])
    V.append((hx - curl * L, L, 0.002 + math.tan(math.radians(tilt)) * hx - 0.018 * L * L))
    V.append((0, 0, 0.002 + tuck))
    F = [(root, (j + 1) % m, j) for j in range(m)]
    F += [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j)
          for i in range(n - 1) for j in range(m)]
    F += [((n - 1) * m + j, (n - 1) * m + (j + 1) % m, tip) for j in range(m)]
    return [Geo(V, F, slot)]


def _hung(f, **kw):
    return blade(f['length'], f['width'], curl=f['curl'], slant=f['slant'], **kw)


def primary(i):
    if kit.PREMIUM:
        return _hung(LAYOUT['primaries'][i])
    t = i / (FEATHERS - 1)
    return feather(0.50 + 0.63 * t ** 0.79, 0.112 + 0.050 * t, curl=0.076 + 0.098 * t)


def secondary(i):
    if kit.PREMIUM:
        # its quill leans into the arm with the covert behind it, or it would come out over that covert's top
        return _hung(LAYOUT['secondaries'][i], tuck=0.020)
    t = i / (SECONDARIES - 1)
    return feather(0.3 + 0.28 * t, 0.10, curl=0.095)


def wing_root():
    # domed on both faces, so the socket reads as a cast hinge from behind as well
    prof = [(0.0, -0.046), (0.016, -0.044), (0.030, -0.038), (0.041, -0.028), (0.046, -0.016),
            (0.046, 0.016), (0.041, 0.028), (0.030, 0.036), (0.0, 0.039)]
    g = lathe(prof, seg=40, slot='trim').xform(M(r=(90, 0, 0)))
    ring = lathe([(0.05, -0.006), (0.058, 0.0), (0.05, 0.006), (0.046, 0.0)], seg=32, closed_profile=True, slot='pale').xform(M(r=(90, 0, 0)))
    parts = [g, ring] + gem_on(FLAT, 0.0, 0.0, 0.03, r=0.016, h=0.01)
    return [p.xform(M(s=0.74)) for p in parts] if kit.PREMIUM else parts


def _statue_wing_arm():
    """The wing's shoulder: one full, smooth arm that climbs aslant from the hinge beside the spine to a
    high elbow out over the pauldron, turns over it and runs down the leading edge, with the short
    coverts hanging from it. The feathers hinge right under this line (wing.json)."""
    path = spline([(-0.004, -0.030), (0.034, 0.040), (0.084, 0.104), (0.143, 0.166), (0.203, 0.213), (0.262, 0.238),
                   (0.314, 0.226), (0.345, 0.178), (0.355, 0.104), (0.354, 0.030), (0.347, -0.040)], False, 10)
    t = np.linspace(0, 1, len(path))
    dome = 0.034  # the end beside the hinge closes round, over about its own radius
    fine = np.r_[dome * (1 - np.cos(np.linspace(0, math.pi / 2, dense(9, 5)))), t[t > dome * 1.1]]
    path = np.stack([np.interp(fine, t, path[:, k]) for k in (0, 1)], axis=1)
    P = np.stack([path[:, 0], path[:, 1], -0.12 * path[:, 0] ** 2 - 0.025 * np.maximum(0, path[:, 1]) ** 2 - 0.010], axis=1)
    R = np.interp(fine, [0, 0.10, 0.36, 0.58, 0.74, 0.90, 0.98, 1], [0.024, 0.031, 0.043, 0.046, 0.036, 0.023, 0.011, 0.003])
    R = R * np.sqrt(np.clip(1 - (1 - np.minimum(fine / dome, 1)) ** 2, 0.0004, 1))
    arm = tube(P, R, sides=44, ellip=(0.86, 1.0), up=(0, 0, 1), slot='gold')
    # a raised keel along both faces, the same spine the blades have
    sides = (len(arm.V) - 2) // len(P)
    a = np.arange(sides) * math.tau / sides
    keel = 1 + 0.17 * (np.exp(-(np.sin(a) / 0.15) ** 2))
    body = arm.V[:-2].reshape(len(P), sides, 3)
    arm.V[:-2] = (P[:, None] + (body - P[:, None]) * keel[None, :, None]).reshape(-1, 3)
    geos = [arm]
    # The shortest row of blades covers the shoulder on both faces, its quills tucked into the arch.
    for f in LAYOUT['coverts']:
        x, y, z = f['at']
        for depth, tuck, size in ((-0.046, 0.030, 1.0), (0.020, -0.022, 0.86)):
            g, = blade(f['length'] * size, f['width'], curl=f['curl'], tuck=tuck, slant=f['slant'])
            geos.append(g.xform(M((x, y, z + depth), (0, 0, f['worn'] - 90))))
    return geos


def wing_arm():
    """Upper frame of the wing (along +x from the root) with two rows of coverts underneath."""
    if kit.PREMIUM:
        return _statue_wing_arm()
    arm_ctrl = [(0.0, -0.043, 1), (0.09, -0.067), (0.29, -0.056), (0.43, -0.005), (0.58, 0.098, 1),
                (0.421, 0.082), (0.28, 0.12), (0.167, 0.119), (0.072, 0.085), (0.0, 0.041, 1)]
    bend = Surface(lambda x, y: np.stack([x, y, -0.12 * x * x + 0.007 * np.sin(x * 4.9)], axis=1))
    T = 0.016
    marks = [(spline([(0.030, 0), (0.114, 0.031), (0.254, 0.064), (0.425, 0.040),
                      (0.534, 0.081)], False, 19), 0.0042, 0.0056)]
    fine = kit.PREMIUM
    geos = [chased_plate(bend, outline(arm_ctrl), T, [] if fine else marks, bevel=0.004,
                         step=0.003, slot='gold', panel=None if fine else 0.026)]
    if not fine:
        geos += _rings(bend, arm_ctrl, T, slot='pale')
    # Raised crest plate: a flame sweeping out along the leading edge, with its own engraving.
    crest = [(0.03, 0.040, 1), (0.10, 0.082), (0.22, 0.110), (0.36, 0.104), (0.47, 0.098), (0.575, 0.112, 1),
             (0.47, 0.066), (0.36, 0.060), (0.24, 0.058), (0.13, 0.036), (0.06, 0.016)]
    up = Surface(lambda x, y: bend.fn(x, y) + np.array([0.0, 0.0, T - 0.003]))
    cmarks = [(spline([(0.07, 0.034), (0.18, 0.070), (0.32, 0.083), (0.45, 0.080), (0.55, 0.103)], False, 18),
               0.0030, 0.0040)]
    geos.append(chased_plate(up, outline(crest), 0.011, [] if fine else cmarks, bevel=0.0034, step=0.0028, slot='trim'))
    geos.append(plate_rim(up, outline(crest), 0.0065, 0.0019, 0.0019, 0.0102, 'gold'))
    # Metal scales overlapping along the lower edge of the beam, like the alula of a real wing.
    for k in range(6):
        cx = 0.085 + 0.074 * k
        cy = -0.070 + 0.010 * k
        sz = 0.078 - 0.005 * k
        if fine:
            sz = 0.056 - 0.001 * k
            cy = (-0.068, -0.065, -0.059, -0.05, -0.029, 0.003)[k]
        scale = [(cx - sz * 0.62, cy + sz * 0.30, 1), (cx, cy + sz * 0.46), (cx + sz * 0.62, cy + sz * 0.30, 1),
                 (cx + sz * 0.46, cy - sz * 0.30), (cx + sz * 0.10, cy - sz * 0.80, 1), (cx - sz * 0.34, cy - sz * 0.42)]
        lift = Surface(lambda x, y, k=k: bend.fn(x, y) + np.array([0.0, 0.0, T - 0.006 + 0.0022 * k]))
        if fine:
            lift = Surface(lambda x, y: bend.fn(x, y) + np.array([0.0, 0.0, T - 0.002]))
        loop = outline(scale)
        vein = spline([(cx, cy + sz * 0.28), (cx + sz * 0.05, cy - sz * 0.15), (cx + sz * 0.10, cy - sz * 0.62)], False, 10)
        geos.append(chased_plate(lift, loop, 0.007, [(vein, 0.0020, 0.0026)], bevel=0.0026, step=0.0022,
                                 slot='gold' if k % 2 else 'trim'))
        geos.append(plate_rim(lift, loop, 0.0045, 0.0014, 0.0015, 0.0064, 'pale'))
    if fine:
        scroll = spiral(0.094, -0.002, 0.029, 0.006, 1.3, start=math.pi, sign=1)
        geos.append(bend.wrap(ribbon(scroll, 0.003, 0.003, z0=T - 0.0008, taper=0.12, slot='pale')))
    else:
        geos.append(bend.wrap(ribbon(spiral(0.08, 0.005, 0.032, 0.006, 1.3, start=math.pi, sign=1), 0.003, 0.003, z0=T - 0.0008, taper=0.12, slot='pale')))
        geos.append(studs(bend, spline([(0.16, 0.022), (0.32, 0.030), (0.48, 0.034)], False, 8), every=0.04, z=T - 0.0006, closed=False))
    # Underside of the hinge beam, visible as the feathers fan out in Object mode.
    underside = Surface(lambda x, y: np.stack([x, -y, -0.12 * x * x + 0.001], axis=1))
    if fine:
        underside = Surface(lambda x, y: bend.fn(x, -y) + np.array([0, 0, 0.002]))
    shield = [(0.025, 0, 1), (0.104, -0.039), (0.277, -0.041), (0.415, -0.023), (0.528, -0.017, 1),
              (0.435, 0.012), (0.319, 0.020), (0.126, 0.021)]
    geos.append(chased_plate(underside, outline(shield), 0.007, [], bevel=0.0026, step=0.0036,
                             panel=None if fine else 0.012))
    geos.append(plate_rim(underside, outline(shield), 0.006, 0.0019, 0.002, 0.0062, 'pale'))
    for i in range(0 if fine else 6):
        x = 0.105 + i * 0.062
        vane = spline([(x - 0.035, -0.019), (x, -0.015), (x + 0.024, 0.002), (x + 0.046, 0.007)], False, 7)
        geos.append(underside.wrap(ribbon(vane, 0.0021, 0.0022, z0=0.0063, taper=0.36)))
    for i in range(FEATHERS):
        x = 0.05 + 0.048 * i
        geos.append(lathe([(0, 0), (0.016, 0), (0.016, 0.004), (0.011, 0.007), (0, 0.007)],
                          seg=24, slot='gold').xform(M((x, -0.021, -0.12 * x * x + 0.001), (-90, 0, 0))))
    # coverts: two rows of short feathers hanging from the arm, fixed to it
    for row, (n, base, span, Lmin, Lmax, zoff) in enumerate([(7, 0.04, 0.5, 0.17, 0.33, -0.012), (6, 0.08, 0.42, 0.1, 0.18, 0.004)]):
        for k in range(n):
            t = k / (n - 1)
            L = Lmin + (Lmax - Lmin) * t
            x = base + span * t
            ang = -100 + 40 * t
            for g in feather(L, 0.075 if row == 0 else 0.06, curl=0.08, slot='gold' if (k + row) % 2 else 'pale',
                             barbs=row == 0, fine=fine, tier='covert'):
                depth = zoff - 0.003 * k
                if fine:
                    # Bury the quill under the beam, including the full height
                    # of the spine. The front row must not pierce the scales.
                    depth = -0.12 * x * x + 0.007 * math.sin(x * 4.9) + (-0.013 if row == 0 else -0.003)
                geos.append(g.xform(M((x, -0.02 - row * 0.012, depth), (0, 0, ang - 90))))
    return geos
