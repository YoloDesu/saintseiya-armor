"""Triangle topology shared by the three audit stages (base, evaluated, exported GLB).

Every stage measures the same thing on the same kind of data: a list of triangles over vertex
positions. Positions that are bitwise identical are welded first (glTF splits a vertex wherever
the normal, the UV or the material changes, and the source mesh can carry unwelded duplicates),
so closure, orientation and volume are judged on the surface as it is, not on the split copies.

Draco quantizes each glTF primitive on its own grid, so the copies of one source vertex that land
in two primitives (gold and inner of the same plate, say) drift apart by up to half a grid step
each. `match_draco_seams` pairs those boundary edges back together, but only with evidence: both
primitives compressed, positions sitting on their quantization lattice, the two edges running
along each other within the per-axis bound, and never inside a single primitive (one grid cannot
split one vertex). Anything that does not meet all of that is a real opening.

Only numpy here, so the measures can be tested on synthetic meshes.
"""
import numpy as np

F32_EPS = float(np.finfo(np.float32).eps)


def exact_weld(co):
    """Weld id per vertex: vertices with bitwise-identical positions share an id (-0.0 == 0.0)."""
    if not len(co):
        return np.zeros(0, np.int64)
    c = np.ascontiguousarray(np.asarray(co, dtype=np.float64) + 0.0)
    _, inv = np.unique(c, axis=0, return_inverse=True)
    return inv.reshape(-1).astype(np.int64)


def components(n, ea, eb):
    """Connected-component label (0..k-1) of n nodes joined by the edges (ea[i], eb[i])."""
    if n == 0:
        return np.zeros(0, np.int64)
    parent = np.arange(n, dtype=np.int64)
    if not len(ea):
        return parent
    ea = np.asarray(ea, np.int64)
    eb = np.asarray(eb, np.int64)
    while True:
        pa, pb = parent[ea], parent[eb]
        m = np.minimum(pa, pb)
        before = parent.copy()
        np.minimum.at(parent, pa, m)
        np.minimum.at(parent, pb, m)
        while True:
            nxt = parent[parent]
            if np.array_equal(nxt, parent):
                break
            parent = nxt
        if np.array_equal(parent, before):
            return np.unique(parent, return_inverse=True)[1].astype(np.int64)


def triangle_areas(co, tri):
    """Twice the area of each triangle (|cross|) and its unit normal (zero for degenerate)."""
    a, b, c = co[tri[:, 0]], co[tri[:, 1]], co[tri[:, 2]]
    cr = np.cross(b - a, c - a)
    area2 = np.linalg.norm(cr, axis=1)
    fn = cr / np.maximum(area2, 1e-300)[:, None]
    return area2, fn


def edge_table(tri):
    """Undirected edges of a triangle list with their use count and winding agreement.

    Returns (edge_lo, edge_hi, count, flipped, he_edge) where `flipped[e]` is True for an edge
    shared by exactly two triangles that traverse it in the same direction (inconsistent
    orientation) and `he_edge[3*t + k]` is the edge of half-edge k of triangle t."""
    a = tri.ravel()
    b = tri[:, [1, 2, 0]].ravel()
    lo = np.minimum(a, b)
    hi = np.maximum(a, b)
    n = int(max(int(hi.max()) if len(hi) else 0, 0)) + 1
    key = lo * n + hi
    uniq, he_edge, count = np.unique(key, return_inverse=True, return_counts=True)
    he_edge = he_edge.reshape(-1)
    edge_lo = uniq // n
    edge_hi = uniq % n
    flipped = np.zeros(len(uniq), bool)
    two = np.flatnonzero(count == 2)
    if len(two):
        order = np.argsort(he_edge, kind='stable')
        start = np.searchsorted(he_edge[order], two)
        h1 = order[start]
        h2 = order[start + 1]
        flipped[two] = a[h1] == a[h2]
    return edge_lo, edge_hi, count, flipped, he_edge


def _ray_hits(origin, direction, co, tri):
    """Number of triangles crossed by the ray (Moller-Trumbore, both faces)."""
    if not len(tri):
        return 0
    v0, v1, v2 = co[tri[:, 0]], co[tri[:, 1]], co[tri[:, 2]]
    e1 = v1 - v0
    e2 = v2 - v0
    p = np.cross(direction, e2)
    det = np.einsum('ij,ij->i', e1, p)
    ok = np.abs(det) > 1e-20
    inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
    s = origin - v0
    u = np.einsum('ij,ij->i', s, p) * inv
    q = np.cross(s, e1)
    v = (q @ direction) * inv
    t = np.einsum('ij,ij->i', e2, q) * inv
    hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-9)
    return int(hit.sum())


# An irrational-looking direction: never parallel to the axis-aligned plates of the kit.
_RAY = np.array([0.5772156649, 0.6180339887, 0.5338033997])
_RAY = _RAY / np.linalg.norm(_RAY)


def analyze(co, tri, *, groups=None, seam_pairs=None, weld=None):
    """Topology, orientation and closure measures of one mesh.

    co: (n, 3) positions; tri: (t, 3) vertex indices; groups: optional (t,) primitive/material id;
    seam_pairs: optional (k, 2) vertex pairs to weld on top of the exact weld (matched Draco
    seams); weld: optional precomputed exact-weld ids.

    Triangles whose welded corners repeat (a vertex collapsed onto another) are left out of the
    edge analysis and reported as `collapsed_tris`."""
    co = np.asarray(co, dtype=np.float64)
    tri = np.asarray(tri, dtype=np.int64).reshape(-1, 3)
    nv = len(co)
    res = {
        'verts': nv, 'tris': len(tri), 'duplicate_verts': 0, 'collapsed_tris': 0,
        'open_edges': 0, 'nonmanifold_edges': 0, 'flipped_edges': 0,
        'components': 0, 'closed_components': 0, 'inverted_components': 0, 'cavities': 0,
        'loose_verts': 0, 'degenerate_tris': 0,
    }
    if nv == 0 or not len(tri):
        res['loose_verts'] = nv
        return res, None
    wid = exact_weld(co) if weld is None else weld
    nw = int(wid.max()) + 1
    res['duplicate_verts'] = int(nv - nw)
    if seam_pairs is not None and len(seam_pairs):
        sp = np.asarray(seam_pairs, np.int64)
        merge = components(nw, wid[sp[:, 0]], wid[sp[:, 1]])
        wid = merge[wid]
        nw = int(wid.max()) + 1
    used = np.zeros(nv, bool)
    used[tri.ravel()] = True
    res['loose_verts'] = int((~used).sum())

    area2, fn = triangle_areas(co, tri)
    res['degenerate_tris'] = int((area2 < 2e-12).sum())

    wt = wid[tri]
    collapsed = (wt[:, 0] == wt[:, 1]) | (wt[:, 1] == wt[:, 2]) | (wt[:, 2] == wt[:, 0])
    res['collapsed_tris'] = int(collapsed.sum())
    keep = np.flatnonzero(~collapsed)
    wt = wt[keep]
    if not len(wt):
        return res, None
    elo, ehi, count, flipped, he_edge = edge_table(wt)
    res['open_edges'] = int((count == 1).sum())
    res['nonmanifold_edges'] = int((count > 2).sum())
    res['flipped_edges'] = int(flipped.sum())

    # components over the welded surface
    label_w = components(nw, elo, ehi)
    tcomp = label_w[wt[:, 0]]
    ncomp = int(tcomp.max()) + 1
    present = np.unique(tcomp)
    res['components'] = int(len(present))
    edge_comp = label_w[elo]
    comp_open = np.bincount(edge_comp[count == 1], minlength=ncomp)
    closed = np.zeros(ncomp, bool)
    closed[present] = comp_open[present] == 0
    res['closed_components'] = int(closed.sum())

    # signed volume of each closed component, around its own centre (orientation-independent apex)
    wco = np.zeros((nw, 3))
    wco[wid] = co
    cnt = np.bincount(tcomp, minlength=ncomp).astype(np.float64)
    centre = np.stack([np.bincount(tcomp, weights=wco[wt].mean(axis=1)[:, k], minlength=ncomp)
                       for k in range(3)], 1) / np.maximum(cnt, 1)[:, None]
    rel = wco[wt] - centre[tcomp][:, None, :]
    vol_t = np.einsum('ij,ij->i', rel[:, 0], np.cross(rel[:, 1], rel[:, 2])) / 6.0
    vol = np.bincount(tcomp, weights=vol_t, minlength=ncomp)
    lo = np.full((ncomp, 3), np.inf)
    hi = np.full((ncomp, 3), -np.inf)
    flat = wco[wt].reshape(-1, 3)
    rep = np.repeat(tcomp, 3)
    for k in range(3):
        np.minimum.at(lo[:, k], rep, flat[:, k])
        np.maximum.at(hi[:, k], rep, flat[:, k])
    diag = np.linalg.norm(np.where(np.isfinite(hi - lo), hi - lo, 0.0), axis=1)
    negative = closed & (vol < -np.maximum(1e-6 * diag ** 3, 1e-18))
    inverted = []
    cavities = []
    positive_closed = np.flatnonzero(closed & (vol > 0))
    for c in np.flatnonzero(negative):
        # A closed surface facing inward is a cavity when it sits inside another closed surface
        # that faces outward (a hollow casting); otherwise it is a solid turned inside out.
        others = positive_closed[positive_closed != c]
        inside = False
        if len(others):
            probe = wco[wt[tcomp == c][0, 0]]
            sel = np.isin(tcomp, others)
            inside = _ray_hits(probe, _RAY, wco, wt[sel]) % 2 == 1
        (cavities if inside else inverted).append(int(c))
    res['inverted_components'] = len(inverted)
    res['cavities'] = len(cavities)

    detail = {
        'weld': wid, 'vert_label': label_w, 'kept_tris': keep, 'edge_lo': elo, 'edge_hi': ehi, 'edge_count': count,
        'edge_flipped': flipped, 'he_edge': he_edge, 'tri_comp': tcomp, 'comp_volume': vol,
        'comp_closed': closed, 'inverted': inverted, 'cavities': cavities, 'area2': area2,
        'normal': fn, 'wco': wco,
    }
    return res, detail


def lattice_evidence(points, *, bits_range=range(8, 21), tol=0.02, need=0.98):
    """Looks for the Draco quantization lattice in decoded positions of one primitive.

    Draco stores each coordinate as origin + q * step with one step for all axes
    (step = largest extent / (2^bits - 1)) and the origin at the per-axis minimum. Returns
    (bits, step, fraction_on_lattice, resolvable); bits is None when no lattice is found.
    `resolvable` is False when the step is below float32 resolution at these coordinates, where
    the lattice cannot be seen (and the Draco offsets are below float32 noise anyway)."""
    p = np.asarray(points, dtype=np.float64)
    if len(p) < 3:
        return None, 0.0, 0.0, False
    lo = p.min(axis=0)
    ext = float((p.max(axis=0) - lo).max())
    if ext <= 0:
        return None, 0.0, 0.0, False
    ulp = F32_EPS * float(np.abs(p).max())
    best = (None, 0.0, 0.0, True)
    for bits in bits_range:
        step = ext / (2 ** bits - 1)
        if step < 8 * ulp:
            if best[0] is None:
                best = (None, step, 0.0, False)
            break
        r = (p - lo) / step
        frac = float((np.abs(r - np.round(r)) <= tol).all(axis=1).mean())
        if frac >= need:
            return bits, step, frac, True
        if frac > best[2]:
            best = (None, step, frac, True)
    return best


def match_draco_seams(co, tri, groups, group_step, weld=None):
    """Pairs boundary edges of different compressed primitives that are one source edge split by
    per-primitive quantization.

    groups: (t,) primitive id per triangle; group_step: {primitive id: quantization step in the
    units of `co`} for the primitives with compression evidence (the others never match).
    A boundary edge u->v of primitive A matches an edge of primitive B != A whose endpoints lie
    within (step_A + step_B) / 2 per axis of v and u (or of u and v: then the two sides disagree on
    winding). Returns (seam_vertex_pairs (k, 2) in source indices, matched_edges, mismatched)."""
    empty = (np.zeros((0, 2), np.int64), 0, 0)
    co = np.asarray(co, dtype=np.float64)
    tri = np.asarray(tri, np.int64).reshape(-1, 3)
    groups = np.asarray(groups, np.int64)
    if not len(tri) or not group_step:
        return empty
    wid = exact_weld(co) if weld is None else weld
    wt = wid[tri]
    ok = ~((wt[:, 0] == wt[:, 1]) | (wt[:, 1] == wt[:, 2]) | (wt[:, 2] == wt[:, 0]))
    t_idx = np.flatnonzero(ok)
    if not len(t_idx):
        return empty
    wt = wt[t_idx]
    _, _, count, _, he_edge = edge_table(wt)
    he_open = np.flatnonzero(count[he_edge] == 1)
    t_of = he_open // 3
    k_of = he_open % 3
    g_of = groups[t_idx[t_of]]
    eligible = np.isin(g_of, np.fromiter(group_step, np.int64))
    t_of, k_of, g_of = t_of[eligible], k_of[eligible], g_of[eligible]
    if not len(t_of):
        return empty
    u = wt[t_of, k_of]
    v = wt[t_of, (k_of + 1) % 3]
    nw = int(wid.max()) + 1
    wco = np.zeros((nw, 3))
    wco[wid] = co
    rep_src = np.zeros(nw, np.int64)
    rep_src[wid] = np.arange(len(co))
    step = np.array([float(group_step[int(g)]) for g in g_of])
    ulp = 4 * F32_EPS * float(np.abs(co).max())
    reach = float(step.max()) + ulp  # (step_A + step_B) / 2 never exceeds the largest step

    bverts = np.unique(np.concatenate([u, v]))
    keys = np.floor(wco[bverts] / max(reach, 1e-12)).astype(np.int64)
    buckets = {}
    for w, key in zip(bverts.tolist(), map(tuple, keys)):
        buckets.setdefault(key, []).append(w)
    key_of = dict(zip(bverts.tolist(), map(tuple, keys)))

    def near(w):
        kx, ky, kz = key_of[w]
        out = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for o in buckets.get((kx + dx, ky + dy, kz + dz), ()):
                        if np.all(np.abs(wco[o] - wco[w]) <= reach):
                            out.append(o)
        return out

    by_dir = {}
    for i, key in enumerate(zip(u.tolist(), v.tolist())):
        by_dir.setdefault(key, []).append(i)

    def dist(a, b):
        return float(np.abs(wco[a] - wco[b]).max())

    used = np.zeros(len(u), bool)
    pairs = []
    matched = mismatched = 0
    for i in range(len(u)):
        if used[i]:
            continue
        ui, vi, gi = int(u[i]), int(v[i]), int(g_of[i])
        best = None
        for same_dir in (False, True):
            first, second = (ui, vi) if same_dir else (vi, ui)
            for a in near(first):
                for b in near(second):
                    for j in by_dir.get((a, b), ()):
                        if j == i or used[j] or int(g_of[j]) == gi:
                            continue
                        bound = (step[i] + step[j]) / 2 + ulp
                        d = max(dist(a, first), dist(b, second))
                        if d <= bound and (best is None or d < best[0]):
                            best = (d, j, same_dir)
            if best is not None:
                break
        if best is None:
            continue
        _, j, same_dir = best
        used[i] = used[j] = True
        matched += 2
        uj, vj = int(u[j]), int(v[j])
        if same_dir:
            mismatched += 1
            pairs += [(rep_src[ui], rep_src[uj]), (rep_src[vi], rep_src[vj])]
        else:
            pairs += [(rep_src[ui], rep_src[vj]), (rep_src[vi], rep_src[uj])]
    return np.asarray(pairs, np.int64).reshape(-1, 2), matched, mismatched
