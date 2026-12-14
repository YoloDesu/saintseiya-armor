"""Geometry kit for sculpting cloth pieces in code.

Everything here works in "three.js space": metres, +y up, +z front, character's left on +x.
Conversion to Blender's Z-up happens only when objects are created (blend.py).

The main idea is *sheet space*: a plate is drawn as a 2D outline (x, y) with a thickness z,
then wrapped onto a curved surface S(x, y) by p = S(x, y) + N(x, y) * z. Reliefs (raised
ornament lines, borders) are built in the same sheet space so they follow the plate.
"""
import math
import os

import numpy as np
from mathutils import geometry, kdtree, Vector

# Global tessellation: sheet-space steps are multiplied by DETAIL (lower = denser). The tops of
# plates, where the engraving lives, get the full density; the hidden insides stay coarse.
DETAIL = float(os.environ.get('ARMOR_DETAIL', '0.5'))

# ---------------------------------------------------------------- 2D curves


def dense(n, lo=8):
    """A sample count tuned for the full model (DETAIL 0.5), thinned for coarser builds such as
    the lite model. It is exactly n at DETAIL 0.5 and below."""
    return max(lo, int(round(n * min(1.0, 0.5 / DETAIL))))


def coarse(step):
    """A spacing tuned for the full model, widened for coarser builds (unchanged at 0.5)."""
    return step * max(1.0, DETAIL / 0.5)


def _cr(p0, p1, p2, p3, t):
    t2 = t * t
    t3 = t2 * t
    return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)


def spline(ctrl, closed=True, samples=10):
    """Catmull-Rom through control points. A point written (x, y, 1) is a sharp corner."""
    pts = [np.array(c[:2], dtype=float) for c in ctrl]
    sharp = [len(c) > 2 and bool(c[2]) for c in ctrl]
    n = len(pts)
    out = []
    segs = range(n) if closed else range(n - 1)
    for i in segs:
        p1 = pts[i]
        p2 = pts[(i + 1) % n]
        if closed:
            p0 = pts[(i - 1) % n]
            p3 = pts[(i + 2) % n]
        else:
            p0 = pts[i - 1] if i > 0 else 2 * p1 - p2
            p3 = pts[i + 2] if i + 2 < n else 2 * p2 - p1
        if sharp[i]:
            p0 = 2 * p1 - p2
        if sharp[(i + 1) % n]:
            p3 = 2 * p2 - p1
        for k in range(samples):
            out.append(_cr(p0, p1, p2, p3, k / samples))
    if not closed:
        out.append(pts[-1])
    return np.array(out)


def resample(poly, step, closed=True):
    """Uniform arc-length resampling of a polyline."""
    P = np.asarray(poly, dtype=float)
    if closed:
        P = np.vstack([P, P[:1]])
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    L = np.concatenate([[0], np.cumsum(seg)])
    total = L[-1]
    n = max(3 if closed else 2, int(round(total / step)))
    s = np.linspace(0, total, n, endpoint=not closed)
    x = np.interp(s, L, P[:, 0])
    y = np.interp(s, L, P[:, 1])
    return np.stack([x, y], axis=1)


def adaptive(poly, step, closed=True, turn_deg=8.0):
    """Resampling for outlines and raised lines: full density (DETAIL 0.5) where the line turns,
    the build's DETAIL spacing where it runs straight. A point is kept once the line has turned by
    turn_deg or travelled the coarse step since the last one. In the full model it is plain
    uniform resampling; in the lite one, scrolls keep their curls (they came out as dodecagons)
    while long straight rims stay cheap."""
    fine = resample(poly, step * min(DETAIL, 0.5), closed)
    far = step * DETAIL
    if DETAIL <= 0.5 or len(fine) < 4:
        return fine
    d = np.diff(np.vstack([fine, fine[:1]]) if closed else fine, axis=0)
    heading = np.arctan2(d[:, 1], d[:, 0])
    length = np.linalg.norm(d, axis=1)
    limit = math.radians(turn_deg)
    keep = [0]
    run, turn = 0.0, 0.0
    for i in range(1, len(fine)):
        run += length[i - 1]
        turn += abs((heading[i - 1] - heading[i - 2] + math.pi) % (2 * math.pi) - math.pi) if i >= 2 else 0.0
        if run >= far * 0.999 or turn >= limit:
            keep.append(i)
            run, turn = 0.0, 0.0
    if not closed and keep[-1] != len(fine) - 1:
        keep.append(len(fine) - 1)
    return fine[keep]


def area(loop):
    x, y = loop[:, 0], loop[:, 1]
    return 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)


def orient(loop, ccw=True):
    return loop if (area(loop) > 0) == ccw else loop[::-1].copy()


def normals_in(loop):
    """Unit normals pointing to the material side (left of travel) and miter factors."""
    d_next = np.roll(loop, -1, axis=0) - loop
    d_prev = loop - np.roll(loop, 1, axis=0)
    def unit(v):
        return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-12)
    n1 = unit(np.stack([-d_prev[:, 1], d_prev[:, 0]], axis=1))
    n2 = unit(np.stack([-d_next[:, 1], d_next[:, 0]], axis=1))
    n = unit(n1 + n2)
    miter = 1.0 / np.maximum(0.45, np.sum(n * n1, axis=1))
    return n, miter


def offset(loop, d):
    """Insets a loop by d towards its material side (CCW outer loops shrink, CW holes grow)."""
    n, m = normals_in(loop)
    return loop + n * (d * m)[:, None]


def inside(points, loop):
    """Vectorised even-odd point-in-polygon (chunked to bound memory on dense grids)."""
    points = np.asarray(points, float)
    out = np.zeros(len(points), bool)
    x1, y1 = loop[:, 0][None, :], loop[:, 1][None, :]
    x2, y2 = np.roll(loop[:, 0], -1)[None, :], np.roll(loop[:, 1], -1)[None, :]
    dy = np.where(y2 - y1 == 0, 1e-12, y2 - y1)
    step = max(1, 4_000_000 // max(1, len(loop)))
    for i in range(0, len(points), step):
        x, y = points[i:i + step, 0][:, None], points[i:i + step, 1][:, None]
        cond = (y1 > y) != (y2 > y)
        xi = x1 + (y - y1) * (x2 - x1) / dy
        out[i:i + step] = np.sum(cond & (x < xi), axis=1) % 2 == 1
    return out


def min_dist(points, loop_pts):
    """Distance from each point to the nearest of loop_pts (KD-tree)."""
    points = np.asarray(points, float)
    if not len(points):
        return np.zeros(0)
    tree = kdtree.KDTree(len(loop_pts))
    for i, (x, y) in enumerate(np.asarray(loop_pts, float)[:, :2]):
        tree.insert((x, y, 0.0), i)
    tree.balance()
    return np.array([tree.find((x, y, 0.0))[2] for x, y in points[:, :2]])


# ---------------------------------------------------------------- geometry container


class Geo:
    """Vertices (n,3) and polygon index tuples, tagged with a material slot.
    fslot optionally overrides the slot per face (e.g. the inner face of a shell)."""

    def __init__(self, V, F, slot='gold', fslot=None):
        self.V = np.asarray(V, dtype=float).reshape(-1, 3)
        self.F = [tuple(int(i) for i in f) for f in F]
        self.slot = slot
        self.fslot = list(fslot) if fslot is not None else None

    def copy(self):
        return Geo(self.V.copy(), list(self.F), self.slot, self.fslot)

    def face_slots(self):
        return self.fslot if self.fslot is not None else [self.slot] * len(self.F)

    def xform(self, M):
        V = np.hstack([self.V, np.ones((len(self.V), 1))]) @ np.asarray(M).T
        self.V = V[:, :3]
        if np.linalg.det(np.asarray(M)[:3, :3]) < 0:
            self.F = [tuple(reversed(f)) for f in self.F]
        return self

    def mirror_x(self):
        return self.xform(np.diag([-1.0, 1, 1, 1]))


def merge(geos, slot=None):
    V, F, off = [], [], 0
    slot = slot or (geos[0].slot if geos else 'gold')
    mixed = any(g.fslot is not None or g.slot != slot for g in geos)
    FS = []
    for g in geos:
        V.append(g.V)
        F.extend(tuple(i + off for i in f) for f in g.F)
        if mixed:
            FS.extend(g.face_slots())
        off += len(g.V)
    return Geo(np.vstack(V) if V else np.zeros((0, 3)), F, slot, FS if mixed else None)


def M(t=(0, 0, 0), r=(0, 0, 0), s=1.0, order='XYZ'):
    """4x4 transform: scale, then Euler rotation (degrees, three.js XYZ order), then translation."""
    rx, ry, rz = (math.radians(a) for a in r)
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    R = Rx @ Ry @ Rz if order == 'XYZ' else Rz @ Ry @ Rx
    S = np.diag(s if isinstance(s, (tuple, list)) else (s, s, s))
    out = np.eye(4)
    out[:3, :3] = R @ S
    out[:3, 3] = t
    return out


def basis(origin, x, y_hint):
    """Transform whose local x / y axes point along the given world directions."""
    X = np.asarray(x, float)
    X = X / np.linalg.norm(X)
    Y = np.asarray(y_hint, float)
    Y = Y - X * np.dot(Y, X)
    Y = Y / np.linalg.norm(Y)
    Z = np.cross(X, Y)
    out = np.eye(4)
    out[:3, 0], out[:3, 1], out[:3, 2], out[:3, 3] = X, Y, Z, origin
    return out


# ---------------------------------------------------------------- sheet space


class Surface:
    """Wraps sheet coordinates onto a surface. fn(x, y) -> (n,3) for numpy arrays x, y.
    Sheet x must run to the right and y upward as seen from outside, so the normal points out."""

    def __init__(self, fn, h=1e-4):
        self.fn = fn
        self.h = h

    def map(self, V):
        x, y, z = V[:, 0], V[:, 1], V[:, 2]
        P = self.fn(x, y)
        h = self.h
        Sx = (self.fn(x + h, y) - self.fn(x - h, y)) / (2 * h)
        Sy = (self.fn(x, y + h) - self.fn(x, y - h)) / (2 * h)
        N = np.cross(Sx, Sy)
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
        return P + N * z[:, None]

    def frame(self, x, y, z=0.0):
        """4x4 transform at a sheet point: x/y follow the surface tangents, +z is the normal."""
        X, Y = np.array([x], float), np.array([y], float)
        h = self.h
        P = self.fn(X, Y)[0]
        Sx = (self.fn(X + h, Y) - self.fn(X - h, Y))[0]
        Sy = (self.fn(X, Y + h) - self.fn(X, Y - h))[0]
        N = np.cross(Sx, Sy)
        N /= max(np.linalg.norm(N), 1e-12)
        T = Sx / max(np.linalg.norm(Sx), 1e-12)
        B = np.cross(N, T)
        out = np.eye(4)
        out[:3, 0], out[:3, 1], out[:3, 2], out[:3, 3] = T, B, N, P + N * z
        return out

    def wrap(self, geo):
        g = geo.copy()
        g.V = self.map(g.V)
        return g


FLAT = Surface(lambda x, y: np.stack([x, y, np.zeros_like(x)], axis=1))


def _hex(lo, hi, g):
    ys = np.arange(lo[1] + g * 0.5, hi[1], g * 0.866)
    pts = []
    for r, yy in enumerate(ys):
        xs = np.arange(lo[0] + (g * 0.5 if r % 2 else 0), hi[0], g)
        pts.append(np.stack([xs, np.full(len(xs), yy)], axis=1))
    return np.vstack(pts) if pts else np.zeros((0, 2))


def _cap(bnd, loops, pts, clearance):
    """Constrained Delaunay of a cap: boundary loops plus interior points. Returns the CDT
    vertices, counter-clockwise triangles inside the material, and each vertex's boundary index
    (or -1 for interior points)."""
    if len(pts):
        keep = inside(pts, loops[0])
        for h in loops[1:]:
            keep &= ~inside(pts, h)
        pts = pts[keep]
    if len(pts):
        pts = pts[min_dist(pts, bnd) > clearance]
    coords = [Vector((p[0], p[1])) for p in bnd] + [Vector((p[0], p[1])) for p in pts]
    edges, off = [], 0
    for L in loops:
        n = len(L)
        edges.extend((off + i, off + (i + 1) % n) for i in range(n))
        off += n
    oc, _, of, orig = geometry.delaunay_2d_cdt(coords, edges, [], 0, 1e-7, True)[:4]
    xy = np.array([(c[0], c[1]) for c in oc])
    tris = np.array([f for f in of if len(f) == 3], np.int64).reshape(-1, 3)
    cen = xy[tris].mean(axis=1)
    ok = inside(cen, loops[0])
    for h in loops[1:]:
        ok &= ~inside(cen, h)
    tris = tris[ok]
    a, b, c = xy[tris[:, 0]], xy[tris[:, 1]], xy[tris[:, 2]]
    ccw = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]) > 0
    tris[~ccw] = tris[~ccw][:, [0, 2, 1]]
    nb = len(bnd)
    index = np.array([(o[0] if len(o) and o[0] < nb else -1) for o in orig], np.int64)
    return xy, tris, index


def _local_width(loop, n):
    """Distance from each vertex along its inward normal to the far side of the outline."""
    A = loop
    E = np.roll(loop, -1, axis=0) - loop
    count = len(loop)
    width = np.full(count, np.inf)
    idx = np.arange(count)
    for start in range(0, count, 256):
        i = idx[start:start + 256]
        P, d = loop[i][:, None, :], n[i][:, None, :]
        w = A[None, :, :] - P
        denom = d[..., 0] * E[None, :, 1] - d[..., 1] * E[None, :, 0]
        safe = np.where(np.abs(denom) < 1e-14, np.nan, denom)
        s_ = (w[..., 0] * E[None, :, 1] - w[..., 1] * E[None, :, 0]) / safe
        u_ = (w[..., 0] * d[..., 1] - w[..., 1] * d[..., 0]) / safe
        near = (idx[None, :] == i[:, None]) | (idx[None, :] == (i[:, None] - 1) % count)
        hit = (s_ > 1e-9) & (u_ >= 0) & (u_ <= 1) & ~near
        width[i] = np.where(hit, s_, np.inf).min(axis=1)
    return width


def _safe_inset(loop, n, m, b):
    """Per-vertex scale of the bevel inset. Where a tip is narrower than the bevel, the two
    sides of the inset loop cross the bisector and the ring folds over itself: the cap and the
    bevel quads there come out inside out (dark specks at star points and crest tips). Keep
    every vertex within 45% of the plate's local width along its normal, then halve the inset
    wherever a segment of the fully inset loop still runs against the outline (the tip vertex)."""
    k = np.minimum(1.0, 0.45 * _local_width(loop, n) / np.maximum(b * m, 1e-12))
    seg = np.roll(loop, -1, axis=0) - loop
    # taper the bevel into a clamped corner over a couple of bevel widths: an abrupt change of
    # inset between neighbours twists the flat rows next to the caps
    reach = int(np.ceil(2 * b / max(float(np.linalg.norm(seg, axis=1).mean()), 1e-9)))
    if (k < 1).any() and reach > 0:
        k = np.min([np.roll(k, r) for r in range(-reach, reach + 1)], axis=0)
        for _ in range(reach):
            k = 0.5 * k + 0.25 * (np.roll(k, 1) + np.roll(k, -1))
    for _ in range(16):
        q = loop + n * (b * m * k)[:, None]
        back = np.einsum('ij,ij->i', np.roll(q, -1, axis=0) - q, seg) <= 0
        if not back.any():
            break
        bad = back | np.roll(back, 1)
        k[bad] *= 0.5
    return k


def slab(outline, holes=(), t=0.005, bevel=0.0016, step=0.005, prof=4, slot='gold', grid=None, guides=None, inner=None):
    """A plate in sheet space: outline (and holes) extruded to thickness t with rounded edges.
    Bottom face at z=0, top at z=t. inner: slot for the bottom face (the inside of a shell).
    The top cap is meshed at DETAIL density (plus `guides` along engravings); the bottom cap,
    which is never engraved, stays coarse."""
    outer = orient(adaptive(outline, step), True)
    hs = [orient(adaptive(h, step), False) for h in holes]
    step = step * DETAIL
    b = min(bevel, t * 0.5)
    loops = [outer] + hs

    prof_pts = []
    for k in range(prof + 1):
        phi = (math.pi / 2) * k / prof
        prof_pts.append((b - b * math.sin(phi), (t - b) + b * math.cos(phi)))
    for k in range(prof + 1):
        phi = math.pi / 2 + (math.pi / 2) * k / prof
        p = (b - b * math.sin(phi), b + b * math.cos(phi))
        if abs(p[1] - prof_pts[-1][1]) > 1e-9 or abs(p[0] - prof_pts[-1][0]) > 1e-9:
            prof_pts.append(p)
    P = len(prof_pts)

    V, F, FS = [], [], []
    rings = []  # per loop: index grid [P][n]
    inset_loops = []
    for loop in loops:
        n_, _ = normals_in(loop)
        # true miter (normals_in caps it at 2.2x, which left corners sharper than ~125 degrees
        # under-inset and folded the bevel there); _safe_inset then keeps narrow tips from folding
        d_prev = loop - np.roll(loop, 1, axis=0)
        n_prev = np.stack([-d_prev[:, 1], d_prev[:, 0]], axis=1)
        n_prev /= np.maximum(np.linalg.norm(n_prev, axis=1, keepdims=True), 1e-12)
        m_ = 1.0 / np.maximum(0.12, np.sum(n_ * n_prev, axis=1))
        m_ = m_ * _safe_inset(loop, n_, m_, b)
        base = len(V)
        for (ins, z) in prof_pts:
            q = loop + n_ * (ins * m_)[:, None]
            V.extend([(a, c, z) for a, c in q])
        n = len(loop)
        idx = [[base + k * n + i for i in range(n)] for k in range(P)]
        rings.append(idx)
        inset_loops.append(loop + n_ * (b * m_)[:, None])
        for k in range(P - 1):
            low = inner and (prof_pts[k][1] + prof_pts[k + 1][1]) / 2 < t * 0.25
            for i in range(n):
                j = (i + 1) % n
                F.append((idx[k][i], idx[k + 1][i], idx[k + 1][j], idx[k][j]))
                FS.append(inner if low else slot)

    bnd = np.vstack(inset_loops)
    lo, hi = bnd.min(axis=0), bnd.max(axis=0)
    g = grid * DETAIL if grid else step * 1.15
    top_pts = _hex(lo, hi, g)
    if guides is not None and len(guides):
        # Only the guide rows, which run parallel to each engraving, may define its walls:
        # stray grid points beside a groove would saw its edges into zigzags.
        top_pts = top_pts[min_dist(top_pts, guides) > g * 0.7]
        top_pts = np.vstack([top_pts, guides])
    clearance = g * 0.55 if guides is None else min(g * 0.55, 0.0012)
    bnd_top = np.array([i for r in rings for i in r[0]])
    bnd_bot = np.array([i for r in rings for i in r[P - 1]])
    g_bot = max(g * 3.0, 0.004)
    caps = ((t, top_pts, clearance, bnd_top, False, slot),
            (0.0, _hex(lo, hi, g_bot), g_bot * 0.55, bnd_bot, True, inner or slot))
    for z, pts, clear, ring, flip, face_slot in caps:
        xy, tris, index = _cap(bnd, inset_loops, pts, clear)
        vid = np.where(index >= 0, ring[np.maximum(index, 0)], -1)
        fresh = np.flatnonzero(vid < 0)
        vid[fresh] = len(V) + np.arange(len(fresh))
        V.extend((x, y, z) for x, y in xy[fresh])
        tris = vid[tris]
        if flip:
            tris = tris[:, ::-1]
        F.extend(map(tuple, tris.tolist()))
        FS.extend([face_slot] * len(tris))
    return Geo(V, F, slot, FS if inner else None)


def ribbon(path, width=0.003, height=0.002, z0=0.0, step=0.004, closed=False, taper=0.25, seg=6, slot='trim'):
    """Raised rounded line in sheet space (ornament, border). path: (n,2). Sits on z0."""
    P = adaptive(path, step, closed)
    n = len(P)
    T = np.roll(P, -1, axis=0) - np.roll(P, 1, axis=0)
    if not closed:
        T[0] = P[1] - P[0]
        T[-1] = P[-1] - P[-2]
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    Nn = np.stack([-T[:, 1], T[:, 0]], axis=1)
    s = np.linspace(0, 1, n)
    if closed or taper <= 0:
        k = np.ones(n)
    else:
        k = np.minimum(1, np.minimum(s, 1 - s) / taper)
        k = np.sin(k * math.pi / 2) ** 0.7
        k[0] = k[-1] = 0.0
    # cross-section: dome over [-w, w] then flat bottom (closed loop)
    sec = [(math.cos(math.pi * j / seg), math.sin(math.pi * j / seg)) for j in range(seg + 1)]
    sec += [(-0.55, -0.35), (0.55, -0.35)]
    m = len(sec)
    V = []
    for i in range(n):
        for (cx, cz) in sec:
            w = width * k[i]
            V.append((P[i, 0] + Nn[i, 0] * cx * w, P[i, 1] + Nn[i, 1] * cx * w, z0 + cz * height * k[i]))
    F = []
    rows = n if closed else n - 1
    for i in range(rows):
        i2 = (i + 1) % n
        for j in range(m):
            j2 = (j + 1) % m
            F.append((i * m + j, i2 * m + j, i2 * m + j2, i * m + j2))
    if not closed:
        F.append(tuple(range(m - 1, -1, -1)))
        F.append(tuple((n - 1) * m + j for j in range(m)))
    return Geo(V, F, slot)


def spiral(cx, cy, r0, r1, turns, start=0.0, sign=1, n=80):
    """Archimedean spiral points (sheet space) from radius r0 to r1."""
    a = np.linspace(0, turns * 2 * math.pi, n)
    r = np.linspace(r0, r1, n)
    return np.stack([cx + r * np.cos(start + sign * a), cy + r * np.sin(start + sign * a)], axis=1)


# ---------------------------------------------------------------- 3D primitives


def lathe(profile, seg=32, a0=0.0, a1=2 * math.pi, closed_profile=False, slot='gold', rz=1.0):
    """Revolves [(r, y), ...] around +y. Points with r == 0 collapse into poles."""
    full = abs(a1 - a0 - 2 * math.pi) < 1e-9
    seg = max(seg, int(round(seg * 0.75 / DETAIL)))
    cols = seg if full else seg + 1
    V, F, index = [], [], []
    for (r, y) in profile:
        if r <= 1e-9:
            index.append([len(V)] * cols)
            V.append((0.0, y, 0.0))
            continue
        row = []
        for j in range(cols):
            a = a0 + (a1 - a0) * j / seg
            row.append(len(V))
            V.append((r * math.sin(a), y, r * rz * math.cos(a)))
        index.append(row)
    rows = len(profile) if closed_profile else len(profile) - 1
    for i in range(rows):
        i2 = (i + 1) % len(profile)
        for j in range(cols if full else cols - 1):
            j2 = (j + 1) % cols
            q = [index[i][j], index[i][j2], index[i2][j2], index[i2][j]]
            q = [v for k, v in enumerate(q) if v not in q[:k]]
            if len(q) >= 3:
                F.append(tuple(q))
    return Geo(V, F, slot)


def _frames(P, up=(0, 1, 0)):
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    u = np.array(up, float)
    if abs(np.dot(u, T[0])) > 0.95:
        u = np.array([1.0, 0, 0]) if abs(T[0][0]) < 0.9 else np.array([0, 0, 1.0])
    N = [np.cross(np.cross(T[0], u), T[0])]
    N[0] /= np.linalg.norm(N[0])
    for i in range(1, len(P)):
        v = N[-1] - T[i] * np.dot(N[-1], T[i])
        N.append(v / max(np.linalg.norm(v), 1e-12))
    N = np.array(N)
    B = np.cross(T, N)
    return T, N, B


def tube(path, radius, sides=12, step=None, caps=True, ellip=(1.0, 1.0), up=(0, 1, 0), slot='gold'):
    """Swept circle/ellipse along a 3D path; radius may be a number or per-point list."""
    P = np.asarray(path, float)
    sides = max(sides, int(round(sides * 0.75 / DETAIL)))
    if step:
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        n = max(2, int(L[-1] / step) + 1)
        s = np.linspace(0, L[-1], n)
        R = np.interp(s, L, np.asarray(radius, float)) if np.ndim(radius) else np.full(n, radius)
        P = np.stack([np.interp(s, L, P[:, k]) for k in range(3)], axis=1)
    else:
        R = np.asarray(radius, float) if np.ndim(radius) else np.full(len(P), radius)
    T, N, B = _frames(P, up)
    V, F = [], []
    n = len(P)
    for i in range(n):
        for j in range(sides):
            a = 2 * math.pi * j / sides
            V.append(P[i] + R[i] * (math.cos(a) * ellip[0] * N[i] + math.sin(a) * ellip[1] * B[i]))
    for i in range(n - 1):
        for j in range(sides):
            j2 = (j + 1) % sides
            F.append((i * sides + j, i * sides + j2, (i + 1) * sides + j2, (i + 1) * sides + j))
    if caps:
        c0 = len(V)
        V.append(P[0])
        c1 = len(V)
        V.append(P[-1])
        for j in range(sides):
            j2 = (j + 1) % sides
            F.append((c0, j2, j))
            F.append((c1, (n - 1) * sides + j, (n - 1) * sides + j2))
    return Geo(V, F, slot)


def ellipsoid(c=(0, 0, 0), r=(1, 1, 1), seg=24, rings=14, slot='gold', top_only=False):
    seg = max(seg, int(round(seg * 0.75 / DETAIL)))
    rings = max(rings, int(round(rings * 0.75 / DETAIL)) // 2 * 2)
    V, F = [], []
    rmax = rings // 2 if top_only else rings
    for i in range(rmax + 1):
        th = math.pi * i / rings
        for j in range(seg):
            ph = 2 * math.pi * j / seg
            V.append((c[0] + r[0] * math.sin(th) * math.sin(ph), c[1] + r[1] * math.cos(th), c[2] + r[2] * math.sin(th) * math.cos(ph)))
    for i in range(rmax):
        for j in range(seg):
            j2 = (j + 1) % seg
            F.append((i * seg + j, (i + 1) * seg + j, (i + 1) * seg + j2, i * seg + j2))
    if top_only:
        F.append(tuple(rmax * seg + j for j in range(seg)))
    return Geo(V, F, slot)


# ---------------------------------------------------------------- details


def aim_matrix(a, b, front=(0, 0, 1)):
    """Origin at a, local -y running toward b, local +z as close as possible to `front`."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    Y = a - b
    Y /= np.linalg.norm(Y)
    Z = np.asarray(front, float) - Y * np.dot(front, Y)
    Z /= np.linalg.norm(Z)
    X = np.cross(Y, Z)
    out = np.eye(4)
    out[:3, 0], out[:3, 1], out[:3, 2], out[:3, 3] = X, Y, Z, a
    return out


def stud_geo(r=0.0042, h=0.0032, seg=8, slot='pale'):
    """Small dome along +z (a rivet)."""
    prof = [(0.0, 0.0), (r, 0.0), (r * 0.96, h * 0.38), (r * 0.66, h * 0.82), (0.0, h)]
    return lathe(prof, seg=seg, slot=slot).xform(M(r=(90, 0, 0)))


def studs(surf, path, every=0.03, z=0.0, r=0.0042, h=0.0032, slot='pale', closed=True, skip_ends=0):
    """Rivets along a sheet-space path, standing on the surface normal."""
    pts = resample(np.asarray(path), every, closed)
    if skip_ends:
        pts = pts[skip_ends:-skip_ends]
    base = stud_geo(r, h, slot=slot)
    return merge([base.copy().xform(surf.frame(px, py, z)) for px, py in pts], slot) if len(pts) else Geo([], [], slot)


def gem_geo(r=0.012, h=0.009, seg=8, slot='gem', bezel='trim'):
    """Faceted cabochon along +z, sitting in a gold bezel."""
    stone = lathe([(0.0, -0.001), (r * 0.9, 0.0), (r, h * 0.28), (r * 0.66, h * 0.82), (0.0, h)], seg=seg, slot=slot)
    ring = lathe([(r * 1.02, -0.001), (r * 1.3, 0.0), (r * 1.34, h * 0.32), (r * 1.12, h * 0.42), (r * 1.0, h * 0.2)], seg=max(16, seg * 3), closed_profile=True, slot=bezel)
    return [stone.xform(M(r=(90, 0, 0))), ring.xform(M(r=(90, 0, 0)))]


def gem_on(surf, x, y, z, r=0.012, h=0.009, seg=8, rot=0.0):
    F = surf.frame(x, y, z) @ M(r=(0, 0, rot))
    return [g.xform(F) for g in gem_geo(r, h, seg)]


def stroke(path, width, cap=True, n=48):
    """Outline polygon of a thick 2D stroke along a path; width may be a number or a per-point list."""
    P = resample(np.asarray(path, float), max(0.002, _length(path) / n), False)
    W = np.interp(np.linspace(0, 1, len(P)), np.linspace(0, 1, len(np.atleast_1d(width))), np.atleast_1d(width)) if np.ndim(width) else np.full(len(P), width)
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    Nn = np.stack([-T[:, 1], T[:, 0]], axis=1)
    left = P + Nn * (W / 2)[:, None]
    right = P - Nn * (W / 2)[:, None]
    pts = [left]
    if cap:
        a0 = math.atan2(Nn[-1, 1], Nn[-1, 0])
        pts.append(np.array([P[-1] + (W[-1] / 2) * np.array([math.cos(a0 - math.pi * k / 8), math.sin(a0 - math.pi * k / 8)]) for k in range(1, 8)]))
    pts.append(right[::-1])
    if cap:
        a1 = math.atan2(-Nn[0, 1], -Nn[0, 0])
        pts.append(np.array([P[0] + (W[0] / 2) * np.array([math.cos(a1 - math.pi * k / 8), math.sin(a1 - math.pi * k / 8)]) for k in range(1, 8)]))
    return np.vstack(pts)


def _length(path):
    P = np.asarray(path, float)
    return float(np.sum(np.linalg.norm(np.diff(P, axis=0), axis=1)))


def ellipse(cx, cy, rx, ry, n=48, rot=0.0):
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    c, s = math.cos(rot), math.sin(rot)
    x, y = rx * np.cos(a), ry * np.sin(a)
    return np.stack([cx + x * c - y * s, cy + x * s + y * c], axis=1)


def star(cx, cy, r_out, r_in, points=8, rot=0.0):
    out = []
    for k in range(points * 2):
        r = r_out if k % 2 == 0 else r_in
        a = rot + math.pi * k / points + math.pi / 2
        out.append((cx + r * math.cos(a), cy + r * math.sin(a), 1))
    return out
