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
from mathutils.bvhtree import BVHTree

# Global tessellation: sheet-space steps are multiplied by DETAIL (lower = denser). The tops of
# plates, where the engraving lives, get the full density; the hidden insides stay coarse.
DETAIL = float(os.environ.get('ARMOR_DETAIL', '0.5'))

# Close-up finish, switched on per piece with `with premium():` while it is built (the classic
# peitoral is the proof of concept, see docs/pipeline-das-armaduras.md, 4.9). It changes the
# tessellation only, never the design: caps drop the slivers that closed reflex and collinear
# outline vertices and bevel insets stop crossing themselves at acute corners (holes and
# non-manifold edges), bevels get six steps per quarter instead of four, and raised lines are
# re-interpolated smoothly and sampled by curvature, with a 14-segment dome, a width kept inside
# the curve's radius and their taper closed by a pole instead of a collapsed section (_ribbon_fine).
# Off by default, so every other piece builds byte for byte as before.
PREMIUM = False


class premium:
    """Context manager: builds the geometry inside it with the close-up finish."""

    def __init__(self, on=True):
        self.on = on

    def __enter__(self):
        global PREMIUM
        self.saved, PREMIUM = PREMIUM, bool(self.on) or PREMIUM
        return self

    def __exit__(self, *exc):
        global PREMIUM
        PREMIUM = self.saved
        return False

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


def adaptive(poly, step, closed=True, turn_deg=8.0, uniform_fine=False):
    """Curvature-adaptive resampling for outlines and raised lines.

    Keeps full `step * min(DETAIL, 0.5)` resolution around curves and sharp corners
    (protecting sharp corner flanks so bevel miters never fold or go non-manifold), while
    widening straight or gently curving runs proportionally so flat borders do not waste
    sub-millimetre vertices.

    uniform_fine: in the full model (DETAIL <= 0.5) keep the uniform `step * 0.5` resampling
    instead of widening the straight runs. For a raised band whose polished bevel runs along a
    gentle curve: smooth shading kinks at every outline vertex and the reflection shows the kinks
    as steps, so widely spaced vertices read as teeth (the wing arch crest, review of 727cf71)."""
    fine = resample(poly, step * min(DETAIL, 0.5), closed)
    n = len(fine)
    if n < 4 or (uniform_fine and DETAIL <= 0.5):
        return fine
    d = np.diff(np.vstack([fine, fine[:1]]) if closed else fine, axis=0)
    heading = np.arctan2(d[:, 1], d[:, 0])
    length = np.linalg.norm(d, axis=1)
    # Local turning angle at each vertex i (between incoming edge i-1 and outgoing edge i)
    if closed:
        prev_h = np.roll(heading, 1)
        local_turn = np.abs((heading - prev_h + math.pi) % math.tau - math.pi)
    else:
        local_turn = np.zeros(n)
        local_turn[1:-1] = np.abs((heading[1:] - heading[:-1] + math.pi) % math.tau - math.pi)
    # Protect sharp corners (and their immediate fine flanks at full DETAIL) so bevel miters stay exact
    corner_rad = math.radians(10.0 if DETAIL <= 0.5 else 14.0)
    must_keep = local_turn >= corner_rad
    if DETAIL <= 0.5 and must_keep.any():
        if closed:
            must_keep = must_keep | np.roll(must_keep, 1) | np.roll(must_keep, -1)
        else:
            mk = must_keep.copy()
            mk[1:] |= must_keep[:-1]
            mk[:-1] |= must_keep[1:]
            must_keep = mk
    base_far = min(max(step * 1.5, 0.0045), 0.011)
    if DETAIL <= 0.5:
        far = base_far
        limit = math.radians(min(turn_deg, 4.0))
    else:
        far = max(step * DETAIL, base_far)
        limit = math.radians(turn_deg)
    keep = [0]
    run, turn = 0.0, 0.0
    for i in range(1, n):
        run += length[i - 1]
        turn += float(local_turn[i])
        if must_keep[i] or run >= far * 0.999 or turn >= limit:
            keep.append(i)
            run, turn = 0.0, 0.0
    if not closed and keep[-1] != n - 1:
        keep.append(n - 1)
    if closed and len(keep) < 4:
        return fine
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


def line_dist(points, loops):
    """Distance from each point to the nearest side of the closed `loops`, not only to a vertex."""
    points = np.asarray(points, float)
    best = np.full(len(points), np.inf)
    for q in loops:
        d = np.roll(q, -1, axis=0) - q
        l2 = np.maximum((d ** 2).sum(axis=1), 1e-18)
        for i in range(0, len(points), 4096):
            r = points[i:i + 4096, None] - q[None]
            t = np.clip((r * d).sum(axis=2) / l2, 0, 1)
            gap = np.hypot(*np.moveaxis(r - t[..., None] * d, 2, 0)).min(axis=1)
            best[i:i + 4096] = np.minimum(best[i:i + 4096], gap)
    return best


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


def contact_rows(castings, top, lo, hi, fine=0.0032, reach=0.009):
    """`guides` for a flat plate whose face lies at z = `top`: a row of points parallel to the foot
    of every casting that stands on it, and a fine grid from there out to `reach`.

    The occlusion is baked per vertex. On the plate's own grid (7 mm and up) one vertex that
    happens to lie at the foot of a rivet bakes almost black and the next one light: a dark hexagon
    round the rivet, a row of teeth along a frame. A fine grid alone leaves dots, since its points
    still fall at any distance from the foot. `lo` and `hi` bound the plate; `fine` is the spacing
    in the full model."""
    fine *= math.sqrt(max(1.0, DETAIL / 0.5))
    V, T, n = [], [], 0
    for g in castings:
        v = np.asarray(g.V, float)
        t = np.array([(f[0], f[k], f[k + 1]) for f in g.F for k in range(1, len(f) - 1)])
        a, b, c = np.moveaxis((v - v.mean(axis=0))[t], 1, 0)
        if np.einsum('ij,ij->', a, np.cross(b, c)) < 0:  # inside out until blend.py turns it (ribbons)
            t = t[:, ::-1]
        V.append(v)
        T.append(t + n)
        n += len(v)
    V, T = np.vstack(V), np.vstack(T)
    # the foot: where the castings cross a plane just above the face (some studs rise 0.9 mm)
    h = V[:, 2] - (top + 0.0004)
    cut = T[(h[T].min(axis=1) < 0) & (h[T].max(axis=1) > 0)]
    foot, out = [], []
    for tri in cut:
        ends = [V[a] + (V[b] - V[a]) * (h[a] / (h[a] - h[b])) for a, b in zip(tri, np.roll(tri, -1)) if (h[a] < 0) != (h[b] < 0)]
        face = np.cross(V[tri[1]] - V[tri[0]], V[tri[2]] - V[tri[0]])[:2]
        size = np.hypot(*face)
        if len(ends) == 2 and size > 1e-14:
            for t in np.linspace(0, 1, max(2, int(np.hypot(*(ends[1] - ends[0])[:2]) / 0.001) + 1)):
                foot.append((ends[0] + (ends[1] - ends[0]) * t)[:2])
                out.append(face / size)
    if not foot:
        return None
    foot, out = np.array(foot), np.array(out)
    tree = BVHTree.FromPolygons(V.tolist(), T.tolist())

    def seen(P):
        """Points of the face that no casting covers."""
        hit = [tree.ray_cast((x, y, top + 0.0003), (0, 0, 1), 0.05) for x, y in P]
        return np.array([q[0] is None or (q[1].z <= 0 and q[3] > 0.002) for q in hit], bool)

    first = 0.55 * fine
    row, cells = [], {}
    for p in foot + out * first:  # thinned along the row, the first come first
        cell = (int(p[0] // fine), int(p[1] // fine))
        near = [q for i in (-1, 0, 1) for j in (-1, 0, 1) for q in cells.get((cell[0] + i, cell[1] + j), ())]
        if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > (0.7 * fine) ** 2 for q in near):
            cells.setdefault(cell, []).append(p)
            row.append(p)
    row = np.array(row)
    row = row[min_dist(row, foot) > 0.9 * first]
    grid = _hex(np.asarray(lo, float), np.asarray(hi, float), fine)
    d = min_dist(grid, foot)
    P = np.vstack([row, grid[(d > first + 0.75 * fine) & (d < reach)]])
    return P[seen(P)]


def _cap(bnd, loops, pts, clearance, fixed=()):
    """Constrained Delaunay of a cap: boundary loops plus interior points. Returns the CDT
    vertices, counter-clockwise triangles inside the material, and each vertex's boundary index
    (or -1 for interior points). `fixed` points (support loops) skip the clearance filter."""
    if len(pts):
        keep = inside(pts, loops[0])
        for h in loops[1:]:
            keep &= ~inside(pts, h)
        pts = pts[keep]
    if len(pts):
        pts = pts[min_dist(pts, bnd) > clearance]
    if len(fixed):
        pts = np.vstack([pts.reshape(-1, 2), np.asarray(fixed, float)])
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
    if PREMIUM:
        tris = tris[~_outside_slivers(tris, index, loops)]
    return xy, tris, index


def _outside_slivers(tris, index, loops):
    """Hull triangles left outside the plate along its own outline. The convex-hull
    triangulation fills every dent of the outline (three consecutive vertices around a reflex
    one) and every run of collinear outline vertices (a zero-area triangle) with a sliver whose
    centroid lies on the outline itself, so the point-in-polygon test above keeps it about half
    the time. Kept, it leaves one edge with three faces and one with a single face (a hole)
    where the cap meets the bevel. Loops are oriented with the material on their left (outer
    CCW, holes CW), so a triangle prev-cur-next is inside the material only where the outline
    turns left at cur."""
    if not len(tris):
        return np.zeros(0, bool)
    sizes = np.array([len(L) for L in loops])
    starts = np.concatenate([[0], np.cumsum(sizes)[:-1]])
    pts = np.vstack(loops)
    b = index[tris]
    drop = np.zeros(len(tris), bool)
    on = (b >= 0).all(axis=1)
    for r in np.flatnonzero(on):
        ids = b[r]
        loop = np.searchsorted(starts, ids, side='right') - 1
        if loop[0] != loop[1] or loop[0] != loop[2]:
            continue
        p, q, t = pts[ids[0]], pts[ids[1]], pts[ids[2]]
        twice_area = abs((q[0] - p[0]) * (t[1] - p[1]) - (q[1] - p[1]) * (t[0] - p[0]))
        longest = max(np.sum((q - p) ** 2), np.sum((t - q) ** 2), np.sum((p - t) ** 2))
        if twice_area <= 1e-4 * longest:  # collinear outline vertices: no interior to cover
            drop[r] = True
            continue
        n, s = sizes[loop[0]], starts[loop[0]]
        local = sorted(int(i - s) for i in ids)
        # the three positions must be consecutive on the loop (allowing for the wrap)
        for k in range(3):
            prev, cur, nxt = local[k], local[(k + 1) % 3], local[(k + 2) % 3]
            if (cur - prev) % n == 1 and (nxt - cur) % n == 1:
                p, q, t = pts[s + prev], pts[s + cur], pts[s + nxt]
                turn = (q[0] - p[0]) * (t[1] - q[1]) - (q[1] - p[1]) * (t[0] - q[0])
                drop[r] = turn <= 0
                break
    return drop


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


def _local_crossings(q, window=16):
    """Segments of a closed loop that properly cross another segment at most `window` places
    further along (the bow-tie an inset loop makes at an acute corner)."""
    n = len(q)
    A, B = q, np.roll(q, -1, axis=0)
    bad = np.zeros(n, bool)

    def side(p, a, b):
        return (b[:, 0] - a[:, 0]) * (p[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (p[:, 0] - a[:, 0])
    for d in range(2, min(window, n - 2) + 1):
        C, D = np.roll(A, -d, axis=0), np.roll(B, -d, axis=0)
        hit = (side(C, A, B) * side(D, A, B) < 0) & (side(A, C, D) * side(B, C, D) < 0)
        bad |= hit
        bad |= np.roll(hit, d)
    return bad


def _uncross(loop, n, m, b):
    """Shrinks the bevel inset around acute corners until the inset loop no longer crosses
    itself. A crossing makes the cap triangulation insert a vertex the bevel ring does not have,
    which leaves a hole at each sharp corner of the plate (both caps)."""
    k = np.ones(len(loop))
    for _ in range(24):
        bad = _local_crossings(loop + n * (b * m * k)[:, None])
        if not bad.any():
            break
        k[bad | np.roll(bad, 1) | np.roll(bad, -1)] *= 0.6
    return m * k


def slab(outline, holes=(), t=0.005, bevel=0.0016, step=0.005, prof=None, slot='gold', grid=None, guides=None, inner=None,
         fine_edge=False, edge_gap=0.0):
    """A plate in sheet space: outline (and holes) extruded to thickness t with rounded edges.
    Bottom face at z=0, top at z=t. inner: slot for the bottom face (the inside of a shell).
    The top cap is meshed at DETAIL density (plus `guides` along engravings); the bottom cap,
    which is never engraved, stays coarse. prof: steps per quarter of the rounded edge (4, or 6
    with the close-up finish).

    fine_edge (full model only, DETAIL <= 0.5): for raised bands whose polished edge reflects
    along a gentle curve. The outline keeps its uniform fine sampling (adaptive(uniform_fine))
    and the top cap gets a support loop parallel to the edge, a third of the bevel radius in.
    Without it the cap triangles that touch the bevel reach in to the nearest grid point, the
    smooth normal of the bevel's first ring tints them, and the inner limit of the tint follows
    the hex grid: a toothed line along the edge (the wing arch crest, review of 727cf71).

    edge_gap: drops the cap points this close to a side of the outline. `guides` lower the clearance
    to 1.2 mm, measured to the outline's vertices: on a straight side with 14 mm between them, a grid
    point can fall on the line itself, split it and leave a crack against the bevel."""
    if prof is None:
        if PREMIUM:
            prof = max(3, dense(5 if bevel >= 0.003 else 4, 3))
        else:
            prof = max(3, dense(4, 3))
    outer = orient(adaptive(outline, step, uniform_fine=fine_edge), True)
    hs = [orient(adaptive(h, step, uniform_fine=fine_edge), False) for h in holes]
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
    support = []  # fine_edge: one loop parallel to each edge on the top cap
    support_on = fine_edge and DETAIL <= 0.5
    for loop in loops:
        n_, _ = normals_in(loop)
        # true miter (normals_in caps it at 2.2x, which left corners sharper than ~125 degrees
        # under-inset and folded the bevel there); _safe_inset then keeps narrow tips from folding
        d_prev = loop - np.roll(loop, 1, axis=0)
        n_prev = np.stack([-d_prev[:, 1], d_prev[:, 0]], axis=1)
        n_prev /= np.maximum(np.linalg.norm(n_prev, axis=1, keepdims=True), 1e-12)
        m_ = 1.0 / np.maximum(0.12, np.sum(n_ * n_prev, axis=1))
        m_ = m_ * _safe_inset(loop, n_, m_, b)
        if PREMIUM:
            m_ = _uncross(loop, n_, m_, b)
        base = len(V)
        for (ins, z) in prof_pts:
            q = loop + n_ * (ins * m_)[:, None]
            V.extend([(a, c, z) for a, c in q])
        n = len(loop)
        idx = [[base + k * n + i for i in range(n)] for k in range(P)]
        rings.append(idx)
        inset_loops.append(loop + n_ * (b * m_)[:, None])
        if support_on:
            support.append(loop + n_ * ((b + b / 3.0) * m_)[:, None])
        for k in range(P - 1):
            low = inner and (prof_pts[k][1] + prof_pts[k + 1][1]) / 2 < t * 0.25
            for i in range(n):
                j = (i + 1) % n
                F.append((idx[k][i], idx[k + 1][i], idx[k + 1][j], idx[k][j]))
                FS.append(inner if low else slot)

    bnd = np.vstack(inset_loops)
    lo, hi = bnd.min(axis=0), bnd.max(axis=0)
    scale = max(1.0, DETAIL / 0.5)
    if grid is not None:
        g = grid * DETAIL
    else:
        g_raw = step * 1.15
        if guides is not None and len(guides):
            # Groove walls are already resolved by dense `guides` rows; keep background hex smooth
            # while maintaining <= 3.8 mm vertex spacing for clean per-vertex Cycles AO wash.
            g = min(max(g_raw * 1.9, 0.0036 * scale), g_raw * 2.8)
        else:
            # Smooth un-engraved cap: tracks macro curvature cleanly (< 0.02 mm chord error) and
            # preserves silky per-vertex contact AO around mounted reliefs (scales smoothly down on
            # fine hero pieces like elmo/medallion with small `step`).
            g = min(max(g_raw * 2.0, 0.0032 * scale), g_raw * 2.4)
    top_pts = _hex(lo, hi, g)
    if guides is not None and len(guides):
        # Only the guide rows, which run parallel to each engraving, may define its walls:
        # stray grid points beside a groove would saw its edges into zigzags.
        top_pts = top_pts[min_dist(top_pts, guides) > g * 0.62]
        top_pts = np.vstack([top_pts, guides])
    if edge_gap:
        top_pts = top_pts[line_dist(top_pts, inset_loops) > edge_gap]
    clearance = g * 0.55 if guides is None else min(g * 0.55, 0.0012)
    fixed = np.zeros((0, 2))
    if support:
        fixed = np.vstack(support)
        top_pts = top_pts[min_dist(top_pts, fixed) > g * 0.55]
    bnd_top = np.array([i for r in rings for i in r[0]])
    bnd_bot = np.array([i for r in rings for i in r[P - 1]])
    g_bot = max(g * 2.2, 0.0085 * scale)
    caps = ((t, top_pts, clearance, bnd_top, False, slot, fixed),
            (0.0, _hex(lo, hi, g_bot), g_bot * 0.55, bnd_bot, True, inner or slot, np.zeros((0, 2))))
    for z, pts, clear, ring, flip, face_slot, fix in caps:
        xy, tris, index = _cap(bnd, inset_loops, pts, clear, fixed=fix)
        vid = np.where(index >= 0, ring[np.maximum(index, 0)], -1)
        # in a needle tip the support loop can leave a point that no triangle uses: a loose vertex
        used = np.zeros(len(xy), bool)
        used[tris] = True
        fresh = np.flatnonzero((vid < 0) & used)
        vid[fresh] = len(V) + np.arange(len(fresh))
        V.extend((x, y, z) for x, y in xy[fresh])
        tris = vid[tris]
        if flip:
            tris = tris[:, ::-1]
        F.extend(map(tuple, tris.tolist()))
        FS.extend([face_slot] * len(tris))
    return Geo(V, F, slot, FS if inner else None)


def _smooth_line(path, closed, fine):
    """The line re-interpolated as a Catmull-Rom curve through its points and resampled every
    `fine` metres. Volutes arrive as polylines (90 points over 1.2 turns: a 4.8-degree kink at
    every point); resampled as they are, the kinks stay in the ribbon and the curvature measured
    on them swings between the vertices and the straight chords."""
    P = np.asarray(path, float)
    if len(P) > 1:
        P = P[np.concatenate([[True], np.linalg.norm(np.diff(P, axis=0), axis=1) > 1e-9])]
    if closed and len(P) > 3 and np.linalg.norm(P[0] - P[-1]) < 1e-9:
        P = P[:-1]
    if len(P) >= 3:
        seg = np.linalg.norm(np.diff(np.vstack([P, P[:1]]) if closed else P, axis=0), axis=1)
        P = spline([tuple(p) for p in P], closed, max(1, int(np.ceil(seg.max() / fine))))
    return resample(P, fine, closed)


def _keep_samples(P, k, closed, turn_deg=4.2, far=0.0050, dk=0.045):
    """Indices of the fine samples a raised line keeps for the close-up finish: one every
    `turn_deg` of turning (a 6 mm volute eye gets about 120 per turn instead of 19), every `far`
    metres on straight runs, and wherever its section has changed by `dk` (the tapered tips).
    The spacings widen with coarser builds, so the lite model stays light."""
    n = len(P)
    if n < 4:
        return np.arange(n)
    d = np.diff(np.vstack([P, P[:1]]) if closed else P, axis=0)
    heading = np.arctan2(d[:, 1], d[:, 0])
    length = np.linalg.norm(d, axis=1)
    scale = max(1.0, DETAIL / 0.5)
    limit, reach, change = math.radians(turn_deg) * scale, coarse(far), dk * scale
    keep, run, turn, last = [0], 0.0, 0.0, k[0]
    for i in range(1, n):
        run += length[i - 1]
        if i >= 2:
            turn += abs((heading[i - 1] - heading[i - 2] + math.pi) % (2 * math.pi) - math.pi)
        if run >= reach * 0.999 or turn >= limit or abs(k[i] - last) >= change:
            keep.append(i)
            run, turn, last = 0.0, 0.0, k[i]
    if not closed and keep[-1] != n - 1:
        keep.append(n - 1)
    return np.array(keep)


def _room(P, closed, width, stencil=0.0012, window=0.002, slope=60.0):
    """Fraction of the half-width the line's curvature allows at each fine sample: 82% of the
    radius of the circle through the points `stencil` metres before and after, then the
    tightest value within `window` metres, changing by at most `slope` per metre (6% of the
    section per millimetre: a faster narrowing tilts the dome's flanks past the 38-degree
    sharp-edge angle and shows as a crease across the volute), eased."""
    n = len(P)
    if n < 3:
        return np.ones(n)
    step = max(float(np.linalg.norm(P[1] - P[0])), 1e-9)
    m = max(1, int(round(stencil / step)))
    idx = np.arange(n)
    if closed:
        a, c = P[(idx - m) % n], P[(idx + m) % n]
    else:
        a, c = P[np.clip(idx - m, 0, n - 1)], P[np.clip(idx + m, 0, n - 1)]
    ab, bc, ca = (np.linalg.norm(u, axis=1) for u in (P - a, c - P, c - a))
    twice = np.abs((P - a)[:, 0] * (c - P)[:, 1] - (P - a)[:, 1] * (c - P)[:, 0])
    radius = np.where(twice > 1e-15, ab * bc * ca / np.maximum(2 * twice, 1e-18), np.inf)
    room = np.minimum(1.0, 0.82 * radius / max(width, 1e-9))
    w = max(1, int(round(window / step)))
    pad = (lambda r: np.concatenate([r[-w:], r, r[:w]])) if closed else (lambda r: np.pad(r, w, mode='edge'))
    r = pad(room)
    room = np.min([r[k:k + n] for k in range(2 * w + 1)], axis=0)
    rise = slope * step
    for _ in range(2 if closed else 1):
        for i in range(1, n):
            room[i] = min(room[i], room[i - 1] + rise)
        for i in range(n - 2, -1, -1):
            room[i] = min(room[i], room[i + 1] + rise)
        if closed:
            room[0] = min(room[0], room[-1] + rise)
    r = pad(room)
    return np.mean([r[k:k + n] for k in range(2 * w + 1)], axis=0)


# Points of a casting nearer than this are made one. The exported file rounds positions to a grid of up
# to 0.02 mm: nearer points may land on each other there, and two edges that do break the surface.
CROWD = 0.00005


def _uncrowd(V, ring, closed):
    """On the inside of a tight corner the sections of a raised line crowd to a hundredth of a
    millimetre. Merges those points down each column of `ring` (lists of indices into V) and returns
    the points still in use; the ends that are a single point stay as they are."""
    V, point = np.asarray(V, float), lambda r: r[0] == r[1]
    for j in range(len(ring[0])):
        last = None
        for r in ring:
            if point(r):
                last = None
            elif last is not None and np.linalg.norm(V[r[j]] - V[last]) < CROWD:
                r[j] = last
            else:
                last = r[j]
        first = ring[0][j]
        if closed and last != first and np.linalg.norm(V[last] - V[first]) < CROWD:
            for r in reversed(ring):
                if r[j] != last:
                    break
                r[j] = first
    used, flat = np.unique(np.array(ring), return_inverse=True)
    for r, row in zip(ring, flat.reshape(len(ring), -1).tolist()):
        r[:] = row
    return [tuple(p) for p in V[used].tolist()]


def _ribbon_fine(path, width, height, z0, closed, taper, slot):
    """ribbon() with the close-up finish. Same design (section, taper profile and length), built
    for close-ups:
    - the line is re-interpolated as a smooth curve and sampled by curvature instead of every
      2 mm (the volute eyes came out as 19-sided polygons);
    - a 14-segment dome (12.9 degrees a step instead of 30, which read as flutes);
    - where the line curls tighter than the ribbon is wide (the inner end of every volute: a
      6 mm radius under an 8.5 mm half-width) the section folded over itself and showed as torn
      metal at the eye; its width is kept within 82% of the local radius of curvature (_room),
      blended in by product so the narrowing has no kink;
    - the taper keeps its sin^0.7 profile but is sampled densely where the section changes and
      ends in a single pole vertex; the old last section collapsed onto itself and left a
      pinched, notched tip."""
    fine = _smooth_line(np.asarray(path, float), closed, coarse(0.0004))
    room = _room(fine, closed, width)
    if closed or taper <= 0 or len(fine) < 3:
        k_fine = room.copy()
    else:
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))])
        reach = max(taper * s[-1], 1e-9)
        ease = np.clip(np.minimum(s, s[-1] - s) / reach, 0, 1)
        k_fine = np.sin(ease * math.pi / 2) ** 0.7 * room
        k_fine[0] = k_fine[-1] = 0.0
    seg = dense(10 if width <= 0.0036 else 12, 6)
    keep = _keep_samples(fine, k_fine, closed)
    if k_fine[keep[0]] == 0:  # a tapered tip runs from its pole to the first section CROWD lets stand
        sound = np.flatnonzero(k_fine[keep] * min(width, height) * math.sin(math.pi / seg) >= CROWD)
        if len(sound):
            keep = np.concatenate([keep[:1], keep[sound[0]:sound[-1] + 1], keep[-1:]])
    P, k = fine[keep], k_fine[keep]
    T = np.roll(fine, -1, axis=0) - np.roll(fine, 1, axis=0)
    if not closed and len(fine) > 1:
        T[0] = fine[1] - fine[0]
        T[-1] = fine[-1] - fine[-2]
    T = T[keep]
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    sec = [(math.cos(math.pi * j / seg), math.sin(math.pi * j / seg)) for j in range(seg + 1)]
    sec += [(-0.55, -0.35), (0.55, -0.35)]
    m = len(sec)
    V, F, ring = [], [], []
    for p, t, kk in zip(P, T, k):
        if kk <= 1e-6:
            ring.append([len(V)] * m)
            V.append((p[0], p[1], z0))
            continue
        nn = np.array([-t[1], t[0]])
        idx = []
        for (cx, cz) in sec:
            idx.append(len(V))
            V.append((p[0] + nn[0] * cx * width * kk, p[1] + nn[1] * cx * width * kk, z0 + cz * height * kk))
        ring.append(idx)
    V = _uncrowd(V, ring, closed)
    count = len(ring) if closed else len(ring) - 1
    for i in range(count):
        a, b = ring[i], ring[(i + 1) % len(ring)]
        for j in range(m):
            j2 = (j + 1) % m
            q = [a[j], b[j], b[j2], a[j2]]
            q = [v for x, v in enumerate(q) if v not in q[:x]]
            if len(q) >= 3:
                F.append(tuple(q))
    if not closed:
        # an end left open by a section that did not reach zero (taper <= 0) gets a flat cap,
        # wound against the side faces so that both ends look outwards
        if k[0] > 1e-6:
            F.append(tuple(ring[0]))
        if k[-1] > 1e-6:
            F.append(tuple(reversed(ring[-1])))
    return Geo(V, F, slot)


def ribbon(path, width=0.003, height=0.002, z0=0.0, step=0.004, closed=False, taper=0.25, seg=6, slot='trim'):
    """Raised rounded line in sheet space (ornament, border). path: (n,2). Sits on z0."""
    if PREMIUM:
        return _ribbon_fine(path, width, height, z0, closed, taper, slot)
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


def lathe(profile, seg=32, a0=0.0, a1=2 * math.pi, closed_profile=False, slot='gold', rz=1.0, ends=False):
    """Revolves [(r, y), ...] around +y. Points with r == 0 collapse into poles. ends=True closes the two
    cut faces of a partial turn (a0..a1) with a closed profile, so the lame is a solid casting."""
    full = abs(a1 - a0 - 2 * math.pi) < 1e-9
    seg = dense(seg, min(seg, max(6, seg // 2)))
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
    if ends and closed_profile and not full:
        F.append(tuple(row[0] for row in index))
        F.append(tuple(row[-1] for row in reversed(index)))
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
    sides = dense(sides, min(sides, max(6, sides // 2)))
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
    seg = dense(seg, min(seg, max(8, seg // 2)))
    rings = max(6, dense(rings, min(rings, max(6, rings // 2))) // 2 * 2)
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
