"""Ombreira (the wide upturned pauldron) and Asa (wing: root, arm with two rows of coverts,
articulated secondaries and long flame-shaped primaries with barbs)."""
import math

import numpy as np

from armorkit import kit
from armorkit.kit import FLAT, M, Geo, Surface, dense, gem_on, lathe, ribbon, slab, spiral, spline, studs
from .common import chased_plate, outline, plate_rim, plate_rivets
from . import variant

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


def _crescent_surface(lift=0.0):
    """Sheet (u, v) = the pauldron as seen from the front: u outward, v up. The face leans back
    about 40 degrees, so it looks forward and up at the viewer (laid flat, it showed only its
    edge from the front), and both ends sweep slightly back around the shoulder."""
    def fn(u, v):
        z = 0.045 - 0.84 * v - 1.1 * (u - 0.07) ** 2 + 0.012 * np.exp(-((v - 0.06 - 0.4 * np.maximum(0, u - 0.08)) / 0.05) ** 2)
        P = np.stack([u, v, z], axis=1)
        # push along the face normal (0, sin 40, cos 40) for the layers above the base plate
        P[:, 1] += lift * 0.643
        P[:, 2] += lift * 0.766
        return P
    return Surface(fn)


# The figure's pauldron: a thick crescent rising from the collar, dipping over the shoulder and
# sweeping up to a horn tip at eye level, framed by a raised rim, with a spiral scroll whose tail
# runs back along the crescent toward the neck. Front projection, left side, origin at the joint.
CRESCENT = [(-0.088, 0.088, 1), (-0.045, 0.070), (0.020, 0.062), (0.085, 0.074), (0.140, 0.105),
            (0.180, 0.150), (0.205, 0.215, 1), (0.222, 0.150), (0.214, 0.090), (0.180, 0.035),
            (0.115, -0.006), (0.035, -0.024), (-0.040, -0.010), (-0.090, 0.022, 1), (-0.100, 0.056)]


CRESCENT_SCALE = 1.2


def shoulder():
    surf = _crescent_surface()
    T = 0.013
    loop = outline([(x * CRESCENT_SCALE, (y + 0.02) * CRESCENT_SCALE - 0.02, *c) for x, y, *c in CRESCENT])
    geos = [chased_plate(surf, loop, T, [], bevel=0.0042, step=0.0026, inner='inner', panel=0.017),
            plate_rim(surf, loop, 0.0075, 0.0034, 0.0034, T - 0.0006, 'trim')]
    # the scroll: an eye in the outer half of the crescent, its tail sweeping back to the neck and
    # ending in a small hook, and a short comma curl tucked under the eye
    eye = spiral(0.138, 0.062, 0.0045, 0.027, 1.2, start=math.pi * 0.35, sign=-1, n=90)
    tail = spline([tuple(eye[-1]), (0.098, 0.040), (0.050, 0.026), (0.000, 0.024), (-0.042, 0.034),
                   (-0.058, 0.050)], False, 24)
    hook = spiral(-0.050, 0.052, 0.009, 0.0025, 0.9, start=math.pi, sign=-1, n=36)
    k = CRESCENT_SCALE
    path = np.vstack([eye, tail[1:], hook[1:]]) * k + np.array([0, 0.02 * k - 0.02])
    geos.append(surf.wrap(ribbon(path, 0.0058, 0.0060, z0=T - 0.0006, taper=0.08, slot='gold')))
    comma = spiral(0.178, 0.112, 0.012, 0.003, 0.85, start=-math.pi / 2, sign=1, n=40) * k + np.array([0, 0.02 * k - 0.02])
    geos.append(surf.wrap(ribbon(comma, 0.0042, 0.0044, z0=T - 0.0006, taper=0.2, slot='gold')))
    return geos


def shoulder_lames():
    """The round cap over the deltoid, under the crescent (the node keeps its old name: the viewer
    turns it with the arm in the object form, and its axis lies along that turn)."""
    # a deep cap (past its equator), so it reads as the figure's ball over the shoulder from the front
    R, t = 0.070, 0.005
    angles = np.radians(np.linspace(0, 118, 15))
    outer = [(R * math.sin(a), R * math.cos(a)) for a in angles]
    inner = [((R - t) * math.sin(a), (R - t) * math.cos(a)) for a in angles[::-1]]
    place = M((-0.004, -0.032, 0.0), (0, 0, -90))
    geos = [lathe(outer + inner, seg=72, closed_profile=True, slot='gold').xform(place)]
    edge = math.radians(118)
    ry, rr = R * math.cos(edge), R * math.sin(edge)
    rim = [(rr - 0.004, ry - 0.001), (rr + 0.003, ry - 0.004), (rr + 0.006, ry + 0.003), (rr + 0.002, ry + 0.008), (rr - 0.004, ry + 0.005)]
    geos.append(lathe(rim, seg=72, closed_profile=True, slot='trim').xform(place))
    a1 = math.radians(52)
    band = [(R * math.sin(a1) - 0.001, R * math.cos(a1) + 0.003), (R * math.sin(a1) + 0.0035, R * math.cos(a1) + 0.0045),
            (R * math.sin(a1) + 0.004, R * math.cos(a1) - 0.002), (R * math.sin(a1) - 0.001, R * math.cos(a1) - 0.003)]
    geos.append(lathe(band, seg=72, closed_profile=True, slot='trim').xform(place))
    return geos


# ---------------------------------------------------------------- wing

FEATHERS = 10
SECONDARIES = 7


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


def _statue_feather(L, w, curl=0.14, cup=0.026, slot='gold', barbs=True, tip_power=0.46,
                    root_tuck=0.0, tier='primary'):
    """Sculpted classic angel-wing feather (asas_costas_3d.png & geral_costas_modelo3d.png):
    full, ribbon-like sculpted angel plume with a smoothly tapered quill root (tucking cleanly
    inside the shoulder arch when root_tuck != 0 so zero blunt quill butts ever show), lush
    shingled upper blade, and a sweeping concave lower half ending in a broad beveled point.
    Preserves _vane_section and the 1.004 L tip pole for 0 Draco degenerate triangles."""
    if tier == 'covert':
        stations = dense(max(32, int(L / 0.0125)), 20)
    elif tier == 'secondary':
        stations = dense(max(40, int(L / 0.0110)), 22)
    else:
        stations = dense(max(48, int(L / 0.0105)), 24)
    section_u, top = _vane_section(barbs, tier=tier)
    section = section_u.size
    s = np.linspace(0, 1, stations)[:, None]
    s = s - 0.72 * np.sin(math.tau * s) / math.tau
    u = np.broadcast_to(section_u, (stations, section))
    au = np.abs(u)
    # Smoothly tapered rounded quill root (s < 0.12) expanding into a lush ribbon blade and
    # tapering gracefully into a sculpted crisp angel feather point.
    body = np.sin(np.minimum(s / 0.12, 1.0) * (math.pi * 0.5)) ** 0.75
    falloff = 1 - s / 1.004
    hw = w * 0.56 * (0.14 + 0.86 * body) * falloff ** tip_power * (1 + 0.42 * s * (1 - s))
    hw = np.maximum(hw, 0.0007)
    # Concave hourglass angel-wing sweep: stays steep & compact through the upper shoulder/arm
    # mantle (s < 0.42: s^2.65 < 0.10!) and sweeps dramatically outward across the lower half
    # down to the calf (asas_costas_3d.png & geral_costas_modelo3d.png), while curving gracefully
    # upward when spread wide in Centaur Object form!
    camber = 0.010 * L * np.sin(math.pi * s) * (1 - 0.82 * s) - curl * L * (s ** 2.65)
    x = camber + hw * u * np.where(u < 0, 0.88, 1.04)
    y = L * s + 0.004 * L * au ** 2 * (1 - s)
    root_t = 0.35 + 0.65 * body
    T = min(0.0102, w * 0.100) * root_t * (1 - 0.58 * s ** 1.55)
    ring = np.sqrt(np.maximum(1 - u * u, 0))
    lens = 0.34 + 0.66 * (1 - au) ** 1.10
    spine = 0.98 * np.exp(-(u / 0.074) ** 2)
    facet = 0.20 * np.clip((au - 0.75) / 0.25, 0, 1)
    h_top = T * (lens + spine - facet)
    if barbs:
        for at, start, stop, depth in ((0.34, 0.08, 0.84, 0.26), (0.52, 0.05, 0.91, 0.34), (0.70, 0.12, 0.76, 0.22)):
            fade = np.clip((s - start) / 0.05, 0, 1) * np.clip((stop - s) / 0.12, 0, 1)
            wall = np.clip((np.abs(au - at) / 0.032 - 0.45) / 0.55, 0, 1)
            h_top = h_top - T * depth * fade * (1 - wall * wall * (3 - 2 * wall))
    h_bot = T * (0.38 * lens + 0.50 * spine)
    if barbs:
        for at, start, stop in ((0.40, 0.10, 0.80), (0.62, 0.16, 0.70)):
            fade = np.clip((s - start) / 0.05, 0, 1) * np.clip((stop - s) / 0.12, 0, 1)
            wall = np.clip((np.abs(au - at) / 0.030 - 0.45) / 0.55, 0, 1)
            h_bot = h_bot - T * 0.14 * fade * (1 - wall * wall * (3 - 2 * wall))
    # Gentle concave cup embracing the back + smooth quill tuck into the shoulder arch at s -> 0.
    z_tuck = root_tuck * np.exp(-((s / 0.18) ** 2))
    z0 = 0.002 + z_tuck - cup * y * y - 0.35 * x * x
    z = z0 + np.where(top, h_top, -h_bot) * ring
    vertices = np.stack([x, y, z], axis=-1).reshape(-1, 3).tolist()
    tip = len(vertices)
    vertices.append((camber[-1, 0], L * 1.004, 0.002 - cup * L ** 2 - 0.35 * camber[-1, 0] ** 2))
    centre = len(vertices)
    vertices.append((0, 0, 0.002 + root_tuck))
    faces = [(centre, (j + 1) % section, j) for j in range(section)]
    for i in range(stations - 1):
        for j in range(section):
            k = (j + 1) % section
            faces.append((i * section + j, i * section + k, (i + 1) * section + k, (i + 1) * section + j))
    last = (stations - 1) * section
    for j in range(section):
        faces.append((last + j, last + (j + 1) % section, tip))
    return [Geo(vertices, faces, slot)]


def classic_arch(u):
    """Shared compact rounded angel-wing shoulder spine (matches detailed.ts wingPose):
    rises steeply behind the shoulder blade to a broad rounded angel arch just above the
    pauldrons and curves smoothly down the outer shoulder bend."""
    px = 0.055 + 0.235 * u
    py = 0.020 + 0.245 * (math.sin(math.pi * (u ** 0.84)) ** 0.80) - 0.025 * u
    pz = -0.12 * px * px - 0.025 * max(0.0, py) ** 2
    return px, py, pz


def primary(i):
    t = i / (FEATHERS - 1)
    if kit.PREMIUM and variant.classic():
        # Ten sculpted sweeping angel-wing primaries (asas_costas_3d.png & geral_costas_modelo3d.png):
        # steep compact upper shafts behind the arms sweeping dramatically outward along the lower
        # half (s^2.65) into broad, clearly separated curved blades reaching mid/lower calf
        # (y ~ 0.20..0.34 m, x ~ +-0.86 m) while leaving the center back wide open.
        L = (1.10, 1.22, 1.33, 1.42, 1.49, 1.53, 1.32, 1.12, 0.90, 0.70)[i]
        w = (0.088, 0.092, 0.096, 0.098, 0.100, 0.100, 0.092, 0.086, 0.082, 0.076)[i]
        curl = (0.055, 0.085, 0.120, 0.155, 0.195, 0.230, 0.195, 0.155, 0.115, 0.085)[i]
        return _statue_feather(L, w, curl=curl, cup=0.018, slot='trim' if i in (3, 6, 9) else 'gold')
    L = 0.50 + 0.63 * t ** 0.79
    # slim blades on the EX (broad ones read as a fan of paddles); the classic keeps broad feathers
    w = 0.112 + 0.050 * t if variant.classic() else 0.074 + 0.030 * t
    return feather(L, w, curl=0.076 + 0.098 * t, slot='trim' if i in (3, 6, 9) else 'gold', fine=kit.PREMIUM)


def secondary(i):
    t = i / (SECONDARIES - 1)
    if kit.PREMIUM and variant.classic():
        # Full layered mid-wing angel mantle (i=0..4) draping compactly over the upper primaries,
        # plus the two crisp outward-flaring outer elbow/waist covert tips (i=5..6) breaking the
        # outer silhouette right at elbow/waist height (asas_costas_3d.png & geral_costas_modelo3d.png!).
        L = (0.56, 0.64, 0.70, 0.72, 0.66, 0.58, 0.48)[i]
        w = (0.084, 0.088, 0.090, 0.092, 0.088, 0.084, 0.078)[i]
        curl = (0.030, 0.042, 0.056, 0.075, 0.100, 0.165, 0.210)[i]
        slot = 'gold' if i % 2 else 'trim'
        return _statue_feather(L, w, curl=curl, cup=0.020, slot=slot, tier='secondary')
    L = 0.3 + 0.28 * t
    return feather(L, 0.10, curl=0.095, slot='gold' if i % 2 else 'trim', fine=kit.PREMIUM)


def wing_root():
    # domed on both faces, so the socket reads as a cast hinge from behind as well
    prof = [(0.0, -0.046), (0.016, -0.044), (0.030, -0.038), (0.041, -0.028), (0.046, -0.016),
            (0.046, 0.016), (0.041, 0.028), (0.030, 0.036), (0.0, 0.039)]
    g = lathe(prof, seg=40, slot='trim').xform(M(r=(90, 0, 0)))
    ring = lathe([(0.05, -0.006), (0.058, 0.0), (0.05, 0.006), (0.046, 0.0)], seg=32, closed_profile=True, slot='pale').xform(M(r=(90, 0, 0)))
    return [g, ring] + gem_on(FLAT, 0.0, 0.0, 0.03, r=0.016, h=0.01)


def _statue_wing_arm():
    """Compact high-arched feathered classic angel-wing shoulder (asas_costas_3d.png,
    geral_costas_modelo3d.png & geral_frente_estatua.png): full rounded angel-wing shoulder
    arch (`∩`) rising close behind the shoulder blade slightly above the pauldrons, with its
    structural arch-bone tucked cleanly beneath lush overlapping cast shoulder plumage —
    softly rounded scalloped shoulder-crown plumes and shingle-tilted rear/front upper covert
    mantles draping down to elbow/waist height with crisp outer flare tips."""
    # Sculpted rounded golden angel-wing shoulder arch (`∩`) rising smoothly behind the
    # shoulder slightly above the pauldrons and completely encasing every feather root with
    # beveled front & rear plates and a raised sculpted crown ridge (zero exposed quill butts!).
    z_curve = lambda x, y: -0.12 * x * x - 0.025 * np.maximum(0.0, y) ** 2
    front_surf = Surface(lambda x, y: np.stack([x, y, z_curve(x, y) + 0.008], axis=1))
    core_surf = Surface(lambda x, y: np.stack([x, y, z_curve(x, y) - 0.020], axis=1))
    back_surf = Surface(lambda x, y: np.stack([x, -y, z_curve(x, -y) - 0.024], axis=1))
    T = 0.010

    arch_ctrl = [
        (0.004, -0.028, 1), (0.042, 0.074), (0.082, 0.190), (0.126, 0.272),
        (0.180, 0.296), (0.238, 0.264), (0.280, 0.172), (0.310, 0.042),
        (0.312, -0.022, 1), (0.266, -0.026), (0.232, 0.084), (0.200, 0.178),
        (0.172, 0.202), (0.132, 0.174), (0.088, 0.078), (0.048, -0.024, 1),
    ]
    arch_loop = outline(arch_ctrl)
    # Raised inner shoulder crest band along the upper arch spine (front & rear)
    crest_ctrl = [
        (0.056, 0.078, 1), (0.094, 0.186), (0.134, 0.256), (0.180, 0.276),
        (0.228, 0.248), (0.266, 0.164), (0.292, 0.044, 1), (0.276, 0.038),
        (0.246, 0.148), (0.212, 0.222), (0.178, 0.242), (0.140, 0.224),
        (0.104, 0.156), (0.070, 0.068, 1),
    ]
    crest_loop = outline(crest_ctrl)
    back_arch_loop = outline([(cx, -cy, *c) for cx, cy, *c in reversed(arch_ctrl)])
    back_crest_loop = outline([(cx, -cy, *c) for cx, cy, *c in reversed(crest_ctrl)])
    geos = [
        chased_plate(front_surf, arch_loop, T, [], bevel=0.0036, step=0.0030, slot='gold'),
        plate_rim(front_surf, arch_loop, 0.0046, 0.0018, 0.0018, T - 0.0005, 'trim'),
        chased_plate(front_surf, crest_loop, 0.0065, [], bevel=0.0024, step=0.0028,
                     lift=T - 0.0018, slot='trim'),
        chased_plate(core_surf, outline([
            (0.014, -0.012, 1), (0.048, 0.076), (0.086, 0.190), (0.128, 0.270),
            (0.180, 0.292), (0.234, 0.262), (0.276, 0.170), (0.304, 0.044),
            (0.304, -0.010, 1), (0.270, -0.012), (0.236, 0.086), (0.202, 0.180),
            (0.172, 0.206), (0.130, 0.176), (0.086, 0.078), (0.046, -0.012, 1),
        ]), 0.025, [], bevel=0.0028, step=0.0040, slot='gold'),
        chased_plate(back_surf, back_arch_loop, 0.010, [], bevel=0.0036, step=0.0030, slot='gold'),
        plate_rim(back_surf, back_arch_loop, 0.0046, 0.0018, 0.0018, 0.0094, 'trim'),
        chased_plate(back_surf, back_crest_loop, 0.0065, [], bevel=0.0024, step=0.0028,
                     lift=0.0082, slot='trim'),
    ]

    # Full, lush rear upper-shoulder covert mantle (8 shingle-tilted sculpted angel plumes):
    # every feather's tapered quill root tucks smoothly INSIDE the golden arch housing via
    # `root_tuck` so the blades glide organically OUT from underneath the sculpted shoulder cap
    # with ZERO exposed flat quill butts! Outermost 2 flare crisply out at elbow/waist height.
    rear_cov = [
        # (u, L, w, ang_deg, curl, z_step, root_tuck, pitch_x, yaw_deg, slot)
        (0.08, 0.44, 0.074, -89.0, 0.015, -0.026, +0.020, -1.5, -5.5, 'gold'),
        (0.21, 0.50, 0.078, -88.0, 0.024, -0.030, +0.024, -1.0, -4.0, 'trim'),
        (0.34, 0.54, 0.082, -87.0, 0.034, -0.034, +0.028, -0.5, -2.5, 'gold'),
        (0.47, 0.56, 0.082, -85.5, 0.048, -0.038, +0.032,  0.0, -1.0, 'pale'),
        (0.60, 0.54, 0.082, -83.5, 0.068, -0.042, +0.036,  0.5,  0.5, 'gold'),
        (0.73, 0.50, 0.078, -80.0, 0.098, -0.046, +0.040,  1.0,  2.5, 'trim'),
        (0.83, 0.46, 0.074, -73.0, 0.145, -0.050, +0.044,  1.5,  4.5, 'gold'),
        (0.91, 0.40, 0.068, -64.0, 0.195, -0.054, +0.048,  2.0,  6.5, 'pale'),
    ]
    for u, Lc, wc, ang_c, curl_c, dz, rtuck, px_c, yaw, sl in rear_cov:
        px, py, pz = classic_arch(u)
        for g in _statue_feather(Lc, wc, curl=curl_c, cup=0.018, slot=sl, barbs=True,
                                 tip_power=0.44, root_tuck=rtuck, tier='covert'):
            geos.append(g.xform(M((px, py - 0.012, pz + dz), (px_c, yaw, ang_c - 90))))

    # Front upper covert mantle (6 shingle-tilted sculpted feathers tucking smoothly INSIDE
    # the front arch housing via negative `root_tuck`, gliding cleanly out below the rim).
    front_cov = [
        (0.12, 0.34, 0.072, -87.0, 0.020, 0.018, -0.024, -4.0, 'gold'),
        (0.28, 0.40, 0.076, -86.0, 0.030, 0.021, -0.027, -2.5, 'pale'),
        (0.45, 0.43, 0.078, -83.0, 0.044, 0.024, -0.030, -1.0, 'gold'),
        (0.62, 0.41, 0.076, -79.0, 0.060, 0.027, -0.033,  0.5, 'trim'),
        (0.77, 0.37, 0.072, -72.0, 0.085, 0.030, -0.036,  2.5, 'gold'),
        (0.89, 0.31, 0.066, -64.0, 0.115, 0.033, -0.039,  4.5, 'pale'),
    ]
    for u, Lc, wc, ang_c, curl_c, dz, rtuck, yaw, sl in front_cov:
        px, py, pz = classic_arch(u)
        for g in _statue_feather(Lc, wc, curl=curl_c, cup=0.018, slot=sl, barbs=True,
                                 tip_power=0.44, root_tuck=rtuck, tier='covert'):
            geos.append(g.xform(M((px, py - 0.012, pz + dz), (2.2, yaw, ang_c - 90))))
    return geos


def wing_arm():
    """Upper frame of the wing (along +x from the root) with two rows of coverts underneath."""
    if kit.PREMIUM and variant.classic():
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
