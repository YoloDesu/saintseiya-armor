"""Three-stage geometry & hierarchy QA audit for ArmorKit:
  1. Base geometry (`ob.data`)
  2. Evaluated geometry (`Depsgraph` + `ob.evaluated_get(dg).to_mesh()`)
  3. Exported GLB (post-Draco decoded nodes, including post-weld hole detection & hierarchy)

Checks all 9 required defect classes while distinguishing intentional design choices
(empty-armor open shells, base sheets awaiting Solidify, raised reliefs intentionally sunk
into supporting plates) from real defects:
  - Non-manifold edges (CRITICAL)
  - Unintentional open edges (CRITICAL) vs intentional open shells (INFO/WARNING)
  - Loose vertices & loose edges (CRITICAL)
  - Degenerate faces (CRITICAL in Blender; contextualized in post-Draco GLB)
  - Inconsistent normals: inverted closed components, flipped manifold edges, null corner
    normals (CRITICAL); normal-vs-winding deviations & smooth folds > 25 deg (WARNING)
  - Self-intersections within a connected component (WARNING / optional CRITICAL)
  - Coplanar overlaps / Z-fighting (WARNING with exact mm^2)
  - Cross-component intersections: separates expected relief seating (`gold x trim/pale`)
    from unintended shell clashes (`gold x gold`, sibling object penetrations) (WARNING)
  - Hierarchy, pivots, and transforms integrity (CRITICAL on contract breakage)
"""
from dataclasses import dataclass, field
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import blend


OPEN_SHELL_PROP = '_armor_open_shell'
HELPER_PROP = '_armor_helper'

# Material pairs where one casting is intentionally seated into its parent casting
# (e.g., raised trim/pale scrolls or cabochons sunk ~0.5-1.5 mm into a gold armor plate).
INTENTIONAL_RELIEF_PAIRS = {
    frozenset(('gold', 'trim')),
    frozenset(('gold', 'pale')),
    frozenset(('trim', 'pale')),
    frozenset(('gold', 'gem')),
    frozenset(('trim', 'gem')),
    frozenset(('gold', 'dark')),
    frozenset(('trim', 'dark')),
}


@dataclass
class AuditPolicy:
    """Controls criticality and intentionality allowlists without forcing global mesh closure."""
    allowed_open_nodes: set = field(default_factory=set)
    # Pre-existing legacy ceilings (node_name -> max allowed count) so untouched legacy pieces
    # emit contextualized warnings while ANY regression or any migrated/strict piece fails build.
    legacy_nonmanifold_ceiling: dict = field(default_factory=dict)
    legacy_open_ceiling: dict = field(default_factory=dict)
    legacy_flipped_ceiling: dict = field(default_factory=dict)
    legacy_degenerate_ceiling: dict = field(default_factory=dict)
    coplanar_warn_mm2: float = 1.0
    self_isect_warn_min: int = 1
    self_isect_critical_limit: int | None = None
    check_bvh: bool = True
    check_self_isect: bool = True
    check_cross_object_isect: bool = False
    pivot_tol: float = 1e-4
    scale_tol: float = 1e-4


def mark_open_shell(ob):
    """Marks an object as an intentionally open shell so boundary edges are not flagged critical."""
    ob[OPEN_SHELL_PROP] = True
    return ob


def _components(nv, ev):
    """Connected-component label per vertex (0..k-1)."""
    if nv == 0:
        return np.zeros(0, np.int64)
    if not len(ev):
        return np.arange(nv, dtype=np.int64)
    parent = np.arange(nv, dtype=np.int64)
    a, b = ev[:, 0], ev[:, 1]
    while True:
        pa, pb = parent[a], parent[b]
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
            return np.unique(parent, return_inverse=True)[1]


def _self_intersections(co, tri_verts):
    """Counts intersecting pairs of non-adjacent triangles (sharing 0 vertices) inside one mesh."""
    nt = len(tri_verts)
    if nt < 2:
        return 0
    tree = BVHTree.FromPolygons([tuple(v) for v in co], tri_verts.tolist(), all_triangles=True)
    raw = tree.overlap(tree)
    if not raw:
        return 0
    pairs = np.asarray(raw, dtype=np.int64)
    # Keep only unordered pairs i < j
    pairs = pairs[pairs[:, 0] < pairs[:, 1]]
    if not len(pairs):
        return 0
    va = tri_verts[pairs[:, 0]]  # (k, 3)
    vb = tri_verts[pairs[:, 1]]  # (k, 3)
    # Exclude any pair sharing at least one vertex (adjacent faces along an edge or corner)
    shared = (va[:, :, None] == vb[:, None, :]).any(axis=(1, 2))
    return int((~shared).sum())


def _post_weld_open_edges(me, dist=1e-5):
    """Counts boundary edges AFTER welding coincident split-normal vertices (used for GLB audits
    to distinguish genuine holes from glTF sharp-edge / material-seam vertex splits)."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    open_e = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    nonman = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    bm.free()
    return open_e, nonman


def inspect_mesh(me, matrix_world=None, *, name='', allow_open=False, check_bvh=True,
                 check_self_isect=True, glb_mode=False):
    """Comprehensive single-mesh topological, normal, and intersection inspection."""
    res = {
        'name': name,
        'verts': len(me.vertices),
        'polygons': len(me.polygons),
        'tris': 0,
        'open_edges': 0,
        'unintentional_open_edges': 0,
        'nonmanifold_edges': 0,
        'flipped_edges': 0,
        'loose_verts': 0,
        'loose_edges': 0,
        'degenerate_faces': 0,
        'slivers': 0,
        'inverted_components': 0,
        'null_corner_normals': 0,
        'normal_vs_winding': 0,
        'smooth_folds_25': 0,
        'self_intersections': 0,
        'coplanar_mm2': 0.0,
        'casting_intersections': 0,
        'relief_seat_pairs': [],
        'suspicious_pairs': [],
        'allow_open': bool(allow_open),
    }
    nv = len(me.vertices)
    nf = len(me.polygons)
    if nv == 0 or nf == 0:
        if nv > 0 and nf == 0:
            res['loose_verts'] = nv
        return res

    # Fast, crash-proof vectorized topology checks directly on Mesh arrays (avoids C BMesh
    # duplication / TBB vert_normals crashes on multi-million-triangle legacy meshes).
    ne = len(me.edges)
    nl = len(me.loops)
    ev = np.empty(ne * 2, dtype=np.int64)
    me.edges.foreach_get('vertices', ev)
    ev = ev.reshape(-1, 2)
    le = np.empty(nl, dtype=np.int64)
    me.loops.foreach_get('edge_index', le)
    lv = np.empty(nl, dtype=np.int64)
    me.loops.foreach_get('vertex_index', lv)
    use = np.bincount(le, minlength=ne)

    vert_used = np.zeros(nv, bool)
    if ne:
        vert_used[ev.ravel()] = True
    loose_v = int((~vert_used).sum())
    loose_e = int((use == 0).sum())
    open_e = int((use == 1).sum())
    nonman_e = int((use > 2).sum())

    # Manifold edge winding consistency: on a 2-face edge, adjacent faces are contiguous iff
    # they traverse the edge in opposite directions (different starting loop vertex_index).
    order = np.argsort(le, kind='stable')
    first = np.searchsorted(le[order], np.arange(ne))
    two_all = np.flatnonzero(use == 2)
    if len(two_all):
        l1 = order[first[two_all]]
        l2 = order[first[two_all] + 1]
        flipped_e = int((lv[l1] == lv[l2]).sum())
    else:
        flipped_e = 0

    res['loose_verts'] = loose_v
    res['loose_edges'] = loose_e
    res['nonmanifold_edges'] = nonman_e
    res['flipped_edges'] = flipped_e

    if glb_mode:
        welded_open, welded_nonman = _post_weld_open_edges(me, dist=1e-5)
        res['split_seam_edges'] = open_e
        res['open_edges'] = welded_open
        res['nonmanifold_edges'] = max(nonman_e, welded_nonman)
    else:
        res['open_edges'] = open_e
    res['unintentional_open_edges'] = 0 if allow_open else res['open_edges']

    # World coordinates & triangle geometry
    co = np.empty(nv * 3, dtype=np.float64)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    if matrix_world is not None:
        mw = np.asarray(matrix_world, dtype=np.float64)
        co = (mw @ np.c_[co, np.ones(nv)].T).T[:, :3]

    me.calc_loop_triangles()
    nt = len(me.loop_triangles)
    res['tris'] = nt
    if nt == 0:
        return res

    tri = np.empty(nt * 3, dtype=np.int64)
    me.loop_triangles.foreach_get('vertices', tri)
    tri = tri.reshape(-1, 3)
    tri_loops = np.empty(nt * 3, dtype=np.int64)
    me.loop_triangles.foreach_get('loops', tri_loops)
    tri_loops = tri_loops.reshape(-1, 3)

    A, B, C = co[tri[:, 0]], co[tri[:, 1]], co[tri[:, 2]]
    cr = np.cross(B - A, C - A)
    area2 = np.linalg.norm(cr, axis=1)
    fn = cr / np.maximum(area2[:, None], 1e-30)
    cen = (A + B + C) / 3.0
    longest = np.max(
        [np.linalg.norm(B - A, axis=1), np.linalg.norm(C - B, axis=1), np.linalg.norm(A - C, axis=1)],
        axis=0,
    )
    res['degenerate_faces'] = int((area2 < 2e-12).sum())
    res['slivers'] = int((longest ** 2 / np.maximum(area2, 1e-20) > 60.0).sum())

    # Corner normals: null normals + normal-vs-winding alignment
    nl = len(me.loops)
    ln = np.empty(nl * 3, dtype=np.float64)
    if hasattr(me, 'corner_normals'):
        me.corner_normals.foreach_get('vector', ln)
    else:
        me.loops.foreach_get('normal', ln)
    ln = ln.reshape(-1, 3)
    # Transform normals if matrix_world has rotation (skip translation)
    if matrix_world is not None:
        rot = np.asarray(matrix_world, dtype=np.float64)[:3, :3]
        if not np.allclose(rot, np.eye(3), atol=1e-6):
            inv_t = np.linalg.inv(rot).T
            ln = ln @ inv_t.T
            nlen = np.linalg.norm(ln, axis=1, keepdims=True)
            ln = np.where(nlen > 1e-12, ln / np.maximum(nlen, 1e-12), 0.0)
    corner_n = ln[tri_loops]  # (nt, 3, 3)
    lens = np.linalg.norm(corner_n, axis=2)
    res['null_corner_normals'] = int((lens < 0.5).any(axis=1).sum())
    valid = area2 >= 2e-12
    dots = np.einsum('tcj,tj->tc', corner_n, fn)
    res['normal_vs_winding'] = int(((dots < -0.2) & valid[:, None]).sum())

    # Connected components & closed-component volume sign (NEVER flags intentionally open shells!)
    label = _components(nv, ev)
    ncomp = int(label.max()) + 1 if nv else 0
    # Determine which components are CLOSED (zero boundary edges inside the component)
    comp_open = np.zeros(ncomp, dtype=np.int64)
    bnd_edges = np.flatnonzero(use == 1)
    if len(bnd_edges):
        np.add.at(comp_open, label[ev[bnd_edges, 0]], 1)
    vol = blend._tri_volumes(co, label, tri)
    comp_vol = np.zeros(ncomp, dtype=np.float64)
    np.add.at(comp_vol, label[tri[:, 0]], vol)
    # Only closed components must have strictly positive enclosed volume
    res['inverted_components'] = int(((comp_open == 0) & (comp_vol < -1e-9)).sum())

    # Smooth-shaded manifold folds > 25 deg
    sharp = np.zeros(ne, bool)
    if me.attributes.get('sharp_edge'):
        me.attributes['sharp_edge'].data.foreach_get('value', sharp)
    pn = np.empty(nf * 3, dtype=np.float64)
    me.polygons.foreach_get('normal', pn)
    pn = pn.reshape(-1, 3)
    tot = np.empty(nf, dtype=np.int64)
    me.polygons.foreach_get('loop_total', tot)
    owner = np.repeat(np.arange(nf), tot)
    two = np.flatnonzero((use == 2) & ~sharp)
    if len(two):
        f1, f2 = owner[order][first[two]], owner[order][first[two] + 1]
        dih = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', pn[f1], pn[f2]), -1.0, 1.0)))
        res['smooth_folds_25'] = int((dih > 25.0).sum())

    if not check_bvh:
        return res

    # Per-component BVH analysis: self-intersections, cross-component intersections, coplanar overlaps
    tcomp = label[tri[:, 0]]
    tpoly = np.empty(nt, dtype=np.int64)
    me.loop_triangles.foreach_get('polygon_index', tpoly)
    pmat = np.empty(nf, dtype=np.int64)
    me.polygons.foreach_get('material_index', pmat)
    tmat = pmat[tpoly]
    mat_names = [m.name.split('.')[0].replace('live_', '') if m else '-' for m in me.materials]

    comps = []
    info = {}
    for c in range(ncomp):
        sel = np.flatnonzero(tcomp == c)
        if not len(sel):
            continue
        comps.append((c, sel, cen[sel].min(0), cen[sel].max(0)))
        mid = cen[sel].mean(0)
        slot_id = int(np.bincount(tmat[sel]).argmax()) if len(mat_names) else -1
        slot_name = mat_names[slot_id] if 0 <= slot_id < len(mat_names) else '-'
        # Store center in three.js coordinates (x, y-up, z-front) for readable reports
        info[c] = (slot_name, (round(float(mid[0]), 3), round(float(mid[2]), 3), round(float(-mid[1]), 3)))

    trees = {}

    def get_tree(c, sel):
        if c not in trees:
            idx = np.unique(tri[sel])
            remap = -np.ones(nv, dtype=np.int64)
            remap[idx] = np.arange(len(idx))
            local_tris = remap[tri[sel]]
            trees[c] = (BVHTree.FromPolygons([tuple(v) for v in co[idx]], local_tris.tolist(), all_triangles=True), local_tris)
        return trees[c]

    if check_self_isect:
        for c, sel, _, _ in comps:
            # Skip single-triangle debris; check self-intersections inside each casting
            if len(sel) < 4:
                continue
            bvh, local_tris = get_tree(c, sel)
            raw = bvh.overlap(bvh)
            if not raw:
                continue
            pairs = np.asarray(raw, dtype=np.int64)
            pairs = pairs[pairs[:, 0] < pairs[:, 1]]
            if not len(pairs):
                continue
            va = local_tris[pairs[:, 0]]
            vb = local_tris[pairs[:, 1]]
            shared = (va[:, :, None] == vb[:, None, :]).any(axis=(1, 2))
            res['self_intersections'] += int((~shared).sum())

    for i, (ca, sa, la, ha) in enumerate(comps):
        for cb, sb, lb, hb in comps[i + 1:]:
            if np.any(ha < lb - 1e-3) or np.any(hb < la - 1e-3):
                continue
            ta, _ = get_tree(ca, sa)
            tb, _ = get_tree(cb, sb)
            hits = ta.overlap(tb)
            if hits:
                res['casting_intersections'] += len(hits)
                ma, ca_pos = info[ca]
                mb, cb_pos = info[cb]
                pair_rec = {'hits': len(hits), 'obj': name, 'a': (ma, ca_pos), 'b': (mb, cb_pos)}
                if frozenset((ma, mb)) in INTENTIONAL_RELIEF_PAIRS:
                    res['relief_seat_pairs'].append(pair_rec)
                else:
                    res['suspicious_pairs'].append(pair_rec)
            for s, (q, sq, lq, hq) in ((sa, (cb, sb, lb, hb)), (sb, (ca, sa, la, ha))):
                s = s[np.all((cen[s] > lq - 2e-3) & (cen[s] < hq + 2e-3), axis=1)]
                if not len(s):
                    continue
                tq, _ = get_tree(q, sq)
                for k in s:
                    loc, nrm, _, _ = tq.find_nearest(Vector(cen[k]), 4e-5)
                    if loc is not None and abs(float(np.dot(fn[k], np.array(nrm)))) > 0.995:
                        res['coplanar_mm2'] += float(area2[k]) * 0.5 * 1e6

    res['coplanar_mm2'] = round(res['coplanar_mm2'], 3)
    return res


def _has_solidify(ob):
    return any(m.type == 'SOLIDIFY' and m.show_viewport for m in getattr(ob, 'modifiers', ()))


def audit_object(ob, depsgraph=None, *, policy=None, check_bvh=True, check_self_isect=True):
    """Audits BOTH base geometry (`ob.data`) and Depsgraph-evaluated geometry (`evaluated_get().to_mesh()`)."""
    policy = policy or AuditPolicy()
    allow_open_eval = bool(ob.get(OPEN_SHELL_PROP)) or (ob.name in policy.allowed_open_nodes)
    # A single-sided base sheet that carries a SOLIDIFY modifier is intentionally open in `base`,
    # but MUST close cleanly in `evaluated` (unless also tagged _armor_open_shell).
    has_mods = bool(len(getattr(ob, 'modifiers', ())))
    allow_open_base = allow_open_eval or _has_solidify(ob)

    base_res = None
    if ob.type == 'MESH':
        base_res = inspect_mesh(
            ob.data, ob.matrix_world, name=ob.name, allow_open=allow_open_base,
            check_bvh=check_bvh if not has_mods else False,
            check_self_isect=check_self_isect if not has_mods else False,
        )

    if ob.type == 'MESH' and not has_mods and base_res is not None:
        # No modifiers: evaluated geometry is identical to base; avoid needless Depsgraph to_mesh()
        # duplication on multi-million-triangle meshes.
        eval_res = dict(base_res)
        eval_res['allow_open'] = allow_open_eval
        eval_res['unintentional_open_edges'] = 0 if allow_open_eval else eval_res['open_edges']
    else:
        dg = depsgraph or bpy.context.evaluated_depsgraph_get()
        eval_ob = ob.evaluated_get(dg)
        eval_me = eval_ob.to_mesh()
        try:
            if eval_me is None:
                eval_res = {'name': ob.name, 'verts': 0, 'tris': 0, 'empty_evaluated': True}
            else:
                eval_res = inspect_mesh(
                    eval_me, eval_ob.matrix_world, name=ob.name, allow_open=allow_open_eval,
                    check_bvh=check_bvh, check_self_isect=check_self_isect,
                )
        finally:
            eval_ob.to_mesh_clear()

    # Track modifier regressions (defects introduced between base and evaluated)
    regressions = []
    if base_res is not None and len(ob.modifiers) and not eval_res.get('empty_evaluated'):
        for key in ('nonmanifold_edges', 'flipped_edges', 'loose_verts', 'loose_edges', 'degenerate_faces', 'null_corner_normals'):
            if eval_res.get(key, 0) > base_res.get(key, 0):
                regressions.append(f'{key}: {base_res.get(key, 0)} -> {eval_res.get(key, 0)}')
        if not allow_open_eval and eval_res.get('open_edges', 0) > 0 and _has_solidify(ob):
            regressions.append(f'solidify left {eval_res["open_edges"]} open edges')

    return {
        'name': ob.name,
        'type': ob.type,
        'modifiers': [m.type for m in getattr(ob, 'modifiers', ())],
        'base': base_res,
        'evaluated': eval_res,
        'modifier_regressions': regressions,
    }


def capture_hierarchy(objs):
    """Snapshots exact hierarchy, parent links, local transforms, and pivots for regression checks."""
    snap = {}
    bpy.context.view_layer.update()
    for ob in objs:
        if ob.get(HELPER_PROP):
            continue
        snap[ob.name] = {
            'type': ob.type,
            'parent': ob.parent.name if ob.parent else None,
            'location': [round(float(x), 6) for x in ob.location],
            'rotation_euler': [round(float(x), 6) for x in ob.rotation_euler],
            'scale': [round(float(x), 6) for x in ob.scale],
        }
    return snap


def audit_hierarchy(objs, *, required=None, expected_children=None, pivot_baseline=None,
                    tol=1e-4, scale_tol=1e-4):
    """Validates hierarchy, parent-child links, transforms, negative scales, and pivot stability."""
    errors = []
    warnings = []
    bpy.context.view_layer.update()
    non_helpers = [o for o in objs if not o.get(HELPER_PROP)]
    by_name = {o.name: o for o in non_helpers}

    if required:
        missing = [n for n in required if n not in by_name]
        if missing:
            errors.append(f'hierarchy: missing required nodes: {missing}')

    if expected_children:
        for parent_name, children in expected_children.items():
            p = by_name.get(parent_name)
            if p is None:
                continue
            actual = {c.name for c in p.children if not c.get(HELPER_PROP)}
            missing_ch = sorted(set(children) - actual)
            if missing_ch:
                errors.append(f'hierarchy: {parent_name} lost children: {missing_ch}')

    for ob in non_helpers:
        mw = np.asarray(ob.matrix_world, dtype=np.float64)
        if not np.isfinite(mw).all():
            errors.append(f'transform: {ob.name} has NaN/Inf in matrix_world')
            continue
        det = float(np.linalg.det(mw[:3, :3]))
        if det < -1e-9:
            errors.append(f'transform: {ob.name} has negative scale determinant ({det:.4f}), which flips normals')
        sx, sy, sz = (float(v) for v in ob.scale)
        if any(abs(s - 1.0) > scale_tol for s in (sx, sy, sz)):
            warnings.append(f'transform: {ob.name} has non-unit scale ({sx:.4f}, {sy:.4f}, {sz:.4f})')

    if pivot_baseline:
        for name, ref in pivot_baseline.items():
            ob = by_name.get(name)
            if ob is None:
                errors.append(f'pivot: baseline node {name} disappeared')
                continue
            actual_parent = ob.parent.name if ob.parent else None
            if actual_parent != ref.get('parent'):
                errors.append(f'pivot: {name} parent changed ({ref.get("parent")} -> {actual_parent})')
            loc_diff = max(abs(float(a) - float(b)) for a, b in zip(ob.location, ref['location']))
            rot_diff = max(abs(float(a) - float(b)) for a, b in zip(ob.rotation_euler, ref['rotation_euler']))
            scl_diff = max(abs(float(a) - float(b)) for a, b in zip(ob.scale, ref['scale']))
            if loc_diff > tol:
                errors.append(f'pivot: {name} location shifted by {loc_diff*1000:.3f} mm')
            if rot_diff > tol:
                errors.append(f'pivot: {name} rotation shifted by {math.degrees(rot_diff):.3f} deg')
            if scl_diff > scale_tol:
                errors.append(f'pivot: {name} scale shifted by {scl_diff:.4f}')

    return errors, warnings


def _cross_object_intersections(objs, depsgraph=None):
    """Detects unintended overlaps between distinct sibling non-helper mesh objects."""
    dg = depsgraph or bpy.context.evaluated_depsgraph_get()
    entries = []
    for ob in objs:
        if ob.get(HELPER_PROP) or ob.type not in ('MESH', 'CURVE'):
            continue
        eob = ob.evaluated_get(dg)
        eme = eob.to_mesh()
        try:
            if eme is None or not len(eme.polygons):
                continue
            nv = len(eme.vertices)
            co = np.empty(nv * 3, dtype=np.float64)
            eme.vertices.foreach_get('co', co)
            mw = np.asarray(eob.matrix_world, dtype=np.float64)
            co = (mw @ np.c_[co.reshape(-1, 3), np.ones(nv)].T).T[:, :3]
            eme.calc_loop_triangles()
            nt = len(eme.loop_triangles)
            tri = np.empty(nt * 3, dtype=np.int64)
            eme.loop_triangles.foreach_get('vertices', tri)
            tri = tri.reshape(-1, 3)
            lo, hi = co.min(0), co.max(0)
            bvh = BVHTree.FromPolygons([tuple(v) for v in co], tri.tolist(), all_triangles=True)
            entries.append((ob.name, lo, hi, bvh))
        finally:
            eob.to_mesh_clear()

    clashes = []
    for i, (na, la, ha, ta) in enumerate(entries):
        for nb, lb, hb, tb in entries[i + 1:]:
            if np.any(ha < lb - 1e-3) or np.any(hb < la - 1e-3):
                continue
            hits = ta.overlap(tb)
            if hits:
                clashes.append({'a': na, 'b': nb, 'hits': len(hits)})
    return clashes


def _classify_object_result(obj_res, policy):
    """Splits an object's evaluated audit metrics into CRITICAL errors vs contextualized WARNINGS."""
    critical = []
    warnings = []
    name = obj_res['name']
    ev = obj_res['evaluated']

    if ev.get('empty_evaluated'):
        critical.append(f'{name}: evaluated geometry is empty')
        return critical, warnings

    # 1. Non-manifold edges
    nm = ev['nonmanifold_edges']
    nm_ceil = policy.legacy_nonmanifold_ceiling.get(name, 0)
    if nm > nm_ceil:
        critical.append(f'{name}: {nm} non-manifold edges (limit {nm_ceil})')
    elif nm > 0:
        warnings.append(f'{name}: {nm} legacy non-manifold edges (pre-existing, ceiling {nm_ceil})')

    # 2. Unintentional open edges vs intentional open shells
    uopen = ev['unintentional_open_edges']
    open_ceil = policy.legacy_open_ceiling.get(name, 0)
    if uopen > open_ceil:
        critical.append(f'{name}: {uopen} unintentional open edges (limit {open_ceil})')
    elif uopen > 0:
        warnings.append(f'{name}: {uopen} legacy open edges (pre-existing, ceiling {open_ceil})')
    elif ev['allow_open'] and ev['open_edges'] > 0:
        warnings.append(f'{name}: {ev["open_edges"]} intentional open-shell border edges (allowed)')

    # 3. Loose vertices & edges
    if ev['loose_verts'] or ev['loose_edges']:
        critical.append(f'{name}: loose geometry ({ev["loose_verts"]} verts, {ev["loose_edges"]} edges)')

    # 4. Degenerate faces
    dg = ev['degenerate_faces']
    dg_ceil = policy.legacy_degenerate_ceiling.get(name, 0)
    if dg > dg_ceil:
        critical.append(f'{name}: {dg} degenerate triangles (area < 1e-12 m^2)')
    elif dg > 0:
        warnings.append(f'{name}: {dg} degenerate triangles (within ceiling {dg_ceil})')

    # 5. Inconsistent normals
    if ev['inverted_components']:
        critical.append(f'{name}: {ev["inverted_components"]} inverted closed component(s)')
    fl = ev['flipped_edges']
    fl_ceil = policy.legacy_flipped_ceiling.get(name, 0)
    if fl > fl_ceil:
        critical.append(f'{name}: {fl} flipped manifold edges (limit {fl_ceil})')
    elif fl > 0:
        warnings.append(f'{name}: {fl} legacy flipped manifold edges (pre-existing, ceiling {fl_ceil})')
    if ev['null_corner_normals']:
        critical.append(f'{name}: {ev["null_corner_normals"]} faces with null corner normals (GPU NaN risk)')
    if ev['normal_vs_winding']:
        warnings.append(f'{name}: {ev["normal_vs_winding"]} corner normals opposing triangle winding')

    # 6. Modifier regressions
    if obj_res['modifier_regressions']:
        warnings.append(f'{name}: modifier changes ({", ".join(obj_res["modifier_regressions"])})')

    # 7. Self-intersections
    si = ev['self_intersections']
    if policy.self_isect_critical_limit is not None and si > policy.self_isect_critical_limit:
        critical.append(f'{name}: {si} self-intersecting triangle pairs')
    elif si >= policy.self_isect_warn_min:
        warnings.append(f'{name}: {si} self-intersecting triangle pairs within castings')

    # 8. Coplanar overlaps (Z-fighting)
    if ev['coplanar_mm2'] >= policy.coplanar_warn_mm2:
        warnings.append(f'{name}: {ev["coplanar_mm2"]:.1f} mm^2 coplanar overlap (Z-fighting risk)')

    # 9. Suspicious same-material cross-component intersections
    if ev['suspicious_pairs']:
        top = sorted(ev['suspicious_pairs'], key=lambda p: -p['hits'])[:3]
        desc = ', '.join(f'{p["a"][0]}x{p["b"][0]}({p["hits"]})' for p in top)
        warnings.append(f'{name}: {len(ev["suspicious_pairs"])} same-slot/unexpected casting intersections ({desc})')

    return critical, warnings


def audit_scene(objs, *, policy=None, required=None, expected_children=None, pivot_baseline=None):
    """Full 2-stage (base + evaluated) geometry & hierarchy audit over a list of Blender objects."""
    policy = policy or AuditPolicy()
    dg = bpy.context.evaluated_depsgraph_get()

    critical = []
    warnings = []
    objects_report = []

    h_err, h_warn = audit_hierarchy(
        objs, required=required, expected_children=expected_children,
        pivot_baseline=pivot_baseline, tol=policy.pivot_tol, scale_tol=policy.scale_tol,
    )
    critical.extend(h_err)
    warnings.extend(h_warn)

    for ob in objs:
        if ob.get(HELPER_PROP) or ob.type not in ('MESH', 'CURVE'):
            continue
        res = audit_object(
            ob, depsgraph=dg, policy=policy,
            check_bvh=policy.check_bvh, check_self_isect=policy.check_self_isect,
        )
        objects_report.append(res)
        c, w = _classify_object_result(res, policy)
        critical.extend(c)
        warnings.extend(w)

    cross_obj = []
    if policy.check_cross_object_isect:
        cross_obj = _cross_object_intersections(objs, depsgraph=dg)
        for cl in cross_obj:
            warnings.append(f'cross-object: {cl["a"]} x {cl["b"]} ({cl["hits"]} intersecting tri pairs)')

    summary = {
        'objects_audited': len(objects_report),
        'tris_evaluated': sum(r['evaluated'].get('tris', 0) for r in objects_report),
        'nonmanifold_edges': sum(r['evaluated'].get('nonmanifold_edges', 0) for r in objects_report),
        'unintentional_open_edges': sum(r['evaluated'].get('unintentional_open_edges', 0) for r in objects_report),
        'loose_verts': sum(r['evaluated'].get('loose_verts', 0) for r in objects_report),
        'degenerate_faces': sum(r['evaluated'].get('degenerate_faces', 0) for r in objects_report),
        'inverted_components': sum(r['evaluated'].get('inverted_components', 0) for r in objects_report),
        'flipped_edges': sum(r['evaluated'].get('flipped_edges', 0) for r in objects_report),
        'null_corner_normals': sum(r['evaluated'].get('null_corner_normals', 0) for r in objects_report),
        'self_intersections': sum(r['evaluated'].get('self_intersections', 0) for r in objects_report),
        'coplanar_mm2': round(sum(r['evaluated'].get('coplanar_mm2', 0.0) for r in objects_report), 2),
        'critical_count': len(critical),
        'warning_count': len(warnings),
    }

    return {
        'summary': summary,
        'critical': critical,
        'warnings': warnings,
        'objects': objects_report,
        'cross_object_intersections': cross_obj,
    }


def print_audit_report(report, prefix='[audit]', max_warnings=30):
    s = report['summary']
    print(f'{prefix} {s["objects_audited"]} objs | {s["tris_evaluated"]:,} eval tris | '
          f'nonman={s["nonmanifold_edges"]} open={s["unintentional_open_edges"]} '
          f'looseV={s["loose_verts"]} degen={s["degenerate_faces"]} inv={s["inverted_components"]} '
          f'flip={s["flipped_edges"]} nullN={s["null_corner_normals"]} '
          f'selfIsect={s["self_intersections"]} copl={s["coplanar_mm2"]:.1f}mm2 | '
          f'CRITICAL={s["critical_count"]} WARN={s["warning_count"]}', flush=True)
    for w in report['warnings'][:max_warnings]:
        print(f'{prefix} WARN: {w}', flush=True)
    if len(report['warnings']) > max_warnings:
        print(f'{prefix} WARN: ... and {len(report["warnings"]) - max_warnings} more warnings', flush=True)
    for c in report['critical']:
        print(f'{prefix} CRITICAL: {c}', flush=True)
