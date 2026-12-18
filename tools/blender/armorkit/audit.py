"""Geometry & hierarchy audit for ArmorKit, stages 1 and 2:
  1. Base geometry (`ob.data`)
  2. Evaluated geometry (`Depsgraph` + `ob.evaluated_get(dg).to_mesh()`)
Stage 3 (the exported GLB) lives in glb_audit.py. All three measure topology with the same core
(topology.analyze: coincident vertices welded before closure, orientation and volume are judged)
and are approved by the same policy (policy.py: PASS / WARNING / FAIL / NOT_CHECKED /
KNOWN_EXCEPTION, with per-node legacy exceptions). See docs/pipeline-das-armaduras.md, 8.3.

Measures per object:
  - empty mesh objects, loose vertices and edges
  - open edges after welding coincident vertices (raw open edges kept for reference), unless the
    object is marked as an intentional open shell (or is a base sheet waiting for Solidify)
  - non-manifold edges, flipped edges (two triangles traversing an edge the same way)
  - closed components turned inside out (signed volume < 0 and not a cavity of another solid)
  - degenerate triangles, slivers, null corner normals, normals against the winding, smooth folds
  - coincident unwelded vertices
  - deep checks (BVH, optional): self-intersections inside a component, intersections between
    components (relief seats `gold x trim` vs suspicious clashes), coplanar overlaps. When they
    do not run they are reported as NOT_CHECKED (None), never as zero.
  - hierarchy, required nodes, children, transforms and pivots (quaternions compared with q == -q)
"""
from dataclasses import dataclass, field
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import policy as ak_policy
from . import topology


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
    """What to measure. Approval (which counts fail) is policy.py plus the exception table."""
    allowed_open_nodes: set = field(default_factory=set)
    check_bvh: bool = True
    check_self_isect: bool = True
    check_cross_object_isect: bool = False
    pivot_tol: float = 1e-4
    scale_tol: float = 1e-4


def mark_open_shell(ob):
    """Marks an object as an intentionally open shell so boundary edges are not flagged critical."""
    ob[OPEN_SHELL_PROP] = True
    return ob


def _self_intersections(co, tri_verts, weld=None):
    """Counts intersecting pairs of non-adjacent triangles (sharing no welded vertex) in one mesh."""
    nt = len(tri_verts)
    if nt < 2:
        return 0
    tree = BVHTree.FromPolygons([tuple(v) for v in co], np.asarray(tri_verts).tolist(), all_triangles=True)
    raw = tree.overlap(tree)
    if not raw:
        return 0
    pairs = np.asarray(raw, dtype=np.int64)
    pairs = pairs[pairs[:, 0] < pairs[:, 1]]
    if not len(pairs):
        return 0
    wt = np.asarray(tri_verts) if weld is None else weld[np.asarray(tri_verts)]
    va, vb = wt[pairs[:, 0]], wt[pairs[:, 1]]
    shared = (va[:, :, None] == vb[:, None, :]).any(axis=(1, 2))
    return int((~shared).sum())


def _empty_result(name, nv, allow_open):
    return {
        'name': name, 'empty': True, 'verts': nv, 'polygons': 0, 'tris': 0,
        'open_edges': 0, 'raw_open_edges': 0, 'unintentional_open_edges': 0, 'nonmanifold_edges': 0,
        'flipped_edges': 0, 'loose_verts': nv, 'loose_edges': 0, 'degenerate_faces': 0, 'slivers': 0,
        'inverted_components': 0, 'cavities': 0, 'duplicate_verts': 0, 'components': 0,
        'null_corner_normals': 0, 'normal_vs_winding': 0, 'smooth_folds_25': 0,
        'self_intersections': None, 'coplanar_mm2': None, 'casting_intersections': None,
        'relief_seat_pairs': [], 'suspicious_pairs': [], 'allow_open': bool(allow_open),
    }


def inspect_mesh(me, matrix_world=None, *, name='', allow_open=False, check_bvh=True, check_self_isect=True):
    """Topology, normals and (optionally) intersection inspection of one Blender mesh."""
    nv = len(me.vertices)
    nf = len(me.polygons)
    me.calc_loop_triangles()
    nt = len(me.loop_triangles)
    if nv == 0 or nf == 0 or nt == 0:
        return _empty_result(name, nv, allow_open)

    co = np.empty(nv * 3, dtype=np.float64)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    if matrix_world is not None:
        mw = np.asarray(matrix_world, dtype=np.float64)
        co = (mw @ np.c_[co, np.ones(nv)].T).T[:, :3]
    tri = np.empty(nt * 3, dtype=np.int64)
    me.loop_triangles.foreach_get('vertices', tri)
    tri = tri.reshape(-1, 3)
    tri_loops = np.empty(nt * 3, dtype=np.int64)
    me.loop_triangles.foreach_get('loops', tri_loops)
    tri_loops = tri_loops.reshape(-1, 3)

    topo, detail = topology.analyze(co, tri)

    ne = len(me.edges)
    ev = np.empty(ne * 2, dtype=np.int64)
    me.edges.foreach_get('vertices', ev)
    ev = ev.reshape(-1, 2)
    le = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get('edge_index', le)
    use = np.bincount(le, minlength=ne)

    res = {
        'name': name, 'empty': False, 'verts': nv, 'polygons': nf, 'tris': nt,
        'open_edges': topo['open_edges'], 'raw_open_edges': int((use == 1).sum()),
        'unintentional_open_edges': 0 if allow_open else topo['open_edges'],
        'nonmanifold_edges': topo['nonmanifold_edges'], 'flipped_edges': topo['flipped_edges'],
        'loose_verts': topo['loose_verts'], 'loose_edges': int((use == 0).sum()),
        'degenerate_faces': topo['degenerate_tris'], 'inverted_components': topo['inverted_components'],
        'cavities': topo['cavities'], 'duplicate_verts': topo['duplicate_verts'],
        'components': topo['components'], 'allow_open': bool(allow_open),
        'relief_seat_pairs': [], 'suspicious_pairs': [],
    }

    area2 = detail['area2'] if detail is not None else topology.triangle_areas(co, tri)[0]
    fn = detail['normal'] if detail is not None else topology.triangle_areas(co, tri)[1]
    A, B, C = co[tri[:, 0]], co[tri[:, 1]], co[tri[:, 2]]
    longest = np.max([np.linalg.norm(B - A, axis=1), np.linalg.norm(C - B, axis=1),
                      np.linalg.norm(A - C, axis=1)], axis=0)
    res['slivers'] = int((longest ** 2 / np.maximum(area2, 1e-20) > 60.0).sum())

    # corner normals: null normals and normals against the winding
    ln = np.empty(len(me.loops) * 3, dtype=np.float64)
    if hasattr(me, 'corner_normals'):
        me.corner_normals.foreach_get('vector', ln)
    else:
        me.loops.foreach_get('normal', ln)
    ln = ln.reshape(-1, 3)
    if matrix_world is not None:
        rot = np.asarray(matrix_world, dtype=np.float64)[:3, :3]
        if not np.allclose(rot, np.eye(3), atol=1e-6):
            ln = ln @ np.linalg.inv(rot)
            nlen = np.linalg.norm(ln, axis=1, keepdims=True)
            ln = np.where(nlen > 1e-12, ln / np.maximum(nlen, 1e-12), 0.0)
    corner_n = ln[tri_loops]
    res['null_corner_normals'] = int((np.linalg.norm(corner_n, axis=2) < 0.5).any(axis=1).sum())
    valid = area2 >= 2e-12
    dots = np.einsum('tcj,tj->tc', corner_n, fn)
    res['normal_vs_winding'] = int(((dots < -0.2) & valid[:, None]).sum())

    # smooth-shaded manifold folds > 25 deg (mesh polygons, sharp edges excluded)
    sharp = np.zeros(ne, bool)
    if me.attributes.get('sharp_edge'):
        me.attributes['sharp_edge'].data.foreach_get('value', sharp)
    pn = np.empty(nf * 3, dtype=np.float64)
    me.polygons.foreach_get('normal', pn)
    pn = pn.reshape(-1, 3)
    tot = np.empty(nf, dtype=np.int64)
    me.polygons.foreach_get('loop_total', tot)
    owner = np.repeat(np.arange(nf), tot)
    order = np.argsort(le, kind='stable')
    first = np.searchsorted(le[order], np.arange(ne))
    two = np.flatnonzero((use == 2) & ~sharp)
    res['smooth_folds_25'] = 0
    if len(two):
        f1, f2 = owner[order][first[two]], owner[order][first[two] + 1]
        dih = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', pn[f1], pn[f2]), -1.0, 1.0)))
        res['smooth_folds_25'] = int((dih > 25.0).sum())

    if not check_bvh or detail is None:
        res['self_intersections'] = None
        res['coplanar_mm2'] = None
        res['casting_intersections'] = None
        res['suspicious_pairs'] = None
        return res
    _deep_checks(res, me, co, tri, detail, area2, fn, name, check_self_isect)
    return res


def _deep_checks(res, me, co, tri, detail, area2, fn, name, check_self_isect):
    """Per-component BVH analysis: self-intersections, cross-component intersections, coplanar overlap."""
    weld = detail['weld']
    tcomp = detail['vert_label'][weld[tri[:, 0]]]
    nt = len(tri)
    nf = len(me.polygons)
    tpoly = np.empty(nt, dtype=np.int64)
    me.loop_triangles.foreach_get('polygon_index', tpoly)
    pmat = np.empty(nf, dtype=np.int64)
    me.polygons.foreach_get('material_index', pmat)
    tmat = pmat[tpoly]
    mat_names = [m.name.split('.')[0].replace('live_', '') if m else '-' for m in me.materials]
    cen = co[tri].mean(axis=1)

    comps = []
    info = {}
    for c in np.unique(tcomp):
        sel = np.flatnonzero(tcomp == c)
        pts = co[tri[sel]].reshape(-1, 3)
        comps.append((int(c), sel, pts.min(0), pts.max(0)))
        mid = cen[sel].mean(0)
        slot_id = int(np.bincount(tmat[sel]).argmax()) if len(mat_names) else -1
        slot_name = mat_names[slot_id] if 0 <= slot_id < len(mat_names) else '-'
        # centre in three.js coordinates (x, y-up, z-front) for readable reports
        info[int(c)] = (slot_name, (round(float(mid[0]), 3), round(float(mid[2]), 3), round(float(-mid[1]), 3)))

    trees = {}

    def get_tree(c, sel):
        if c not in trees:
            idx = np.unique(tri[sel])
            remap = -np.ones(len(co), dtype=np.int64)
            remap[idx] = np.arange(len(idx))
            local = remap[tri[sel]]
            trees[c] = (BVHTree.FromPolygons([tuple(v) for v in co[idx]], local.tolist(), all_triangles=True), weld[tri[sel]])
        return trees[c]

    res['self_intersections'] = 0 if check_self_isect else None
    if check_self_isect:
        for c, sel, _, _ in comps:
            if len(sel) < 2:
                continue
            bvh, wt = get_tree(c, sel)
            raw = bvh.overlap(bvh)
            if not raw:
                continue
            pairs = np.asarray(raw, dtype=np.int64)
            pairs = pairs[pairs[:, 0] < pairs[:, 1]]
            if not len(pairs):
                continue
            va, vb = wt[pairs[:, 0]], wt[pairs[:, 1]]
            shared = (va[:, :, None] == vb[:, None, :]).any(axis=(1, 2))
            res['self_intersections'] += int((~shared).sum())

    res['casting_intersections'] = 0
    res['coplanar_mm2'] = 0.0
    for i, (ca, sa, la, ha) in enumerate(comps):
        for cb, sb, lb, hb in comps[i + 1:]:
            # vertex bounds (not centroids): two lone crossing triangles must still be compared
            if np.any(ha < lb - 1e-6) or np.any(hb < la - 1e-6):
                continue
            ta, _ = get_tree(ca, sa)
            tb, _ = get_tree(cb, sb)
            hits = ta.overlap(tb)
            if hits:
                res['casting_intersections'] += len(hits)
                ma, ca_pos = info[ca]
                mb, cb_pos = info[cb]
                rec = {'hits': len(hits), 'obj': name, 'a': (ma, ca_pos), 'b': (mb, cb_pos)}
                if frozenset((ma, mb)) in INTENTIONAL_RELIEF_PAIRS:
                    res['relief_seat_pairs'].append(rec)
                else:
                    res['suspicious_pairs'].append(rec)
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


def policy_metrics(res):
    """Maps an inspect_mesh result onto the policy checks (None = not checked)."""
    if res is None:
        return {}
    if res.get('empty_evaluated') or res.get('empty'):
        return {'empty_mesh': 1}
    sp = res.get('suspicious_pairs')
    return {
        'empty_mesh': 0,
        'open_edges': res['unintentional_open_edges'],
        'nonmanifold_edges': res['nonmanifold_edges'],
        'flipped_edges': res['flipped_edges'],
        'inverted_components': res['inverted_components'],
        'loose_geometry': res['loose_verts'] + res['loose_edges'],
        'degenerate_tris': res['degenerate_faces'],
        'null_normals': res['null_corner_normals'],
        'duplicate_verts': res['duplicate_verts'],
        'normal_vs_winding': res['normal_vs_winding'],
        'self_intersections': res['self_intersections'],
        'suspicious_intersections': None if sp is None else len(sp),
        'coplanar_mm2': res['coplanar_mm2'],
    }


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
            check_bvh=check_bvh and not has_mods, check_self_isect=check_self_isect and not has_mods,
        )

    if ob.type == 'MESH' and not has_mods and base_res is not None:
        # No modifiers: the evaluated geometry is the base geometry.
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

    regressions = []
    if base_res is not None and has_mods and not eval_res.get('empty_evaluated'):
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


def _basis(ob):
    loc, rot, scl = ob.matrix_basis.decompose()
    return loc, rot.normalized(), scl


def quat_angle(q1, q2):
    """Angle in radians between two rotations given as (w, x, y, z); q and -q are the same."""
    a = np.asarray(q1, dtype=np.float64)
    b = np.asarray(q2, dtype=np.float64)
    a = a / max(np.linalg.norm(a), 1e-300)
    b = b / max(np.linalg.norm(b), 1e-300)
    return 2.0 * math.acos(min(1.0, abs(float(np.dot(a, b)))))


def capture_hierarchy(objs):
    """Snapshot of hierarchy, parents and local transforms (pivots), whatever the rotation mode."""
    snap = {}
    bpy.context.view_layer.update()
    for ob in objs:
        if ob.get(HELPER_PROP):
            continue
        loc, rot, scl = _basis(ob)
        snap[ob.name] = {
            'type': ob.type,
            'parent': ob.parent.name if ob.parent else None,
            'location': [round(float(x), 7) for x in loc],
            'rotation_quaternion': [round(float(x), 7) for x in rot],
            'scale': [round(float(x), 7) for x in scl],
        }
    return snap


def audit_hierarchy(objs, *, required=None, expected_children=None, pivot_baseline=None,
                    tol=1e-4, scale_tol=1e-4, angle_tol=math.radians(0.01)):
    """Validates hierarchy, parent-child links, transforms, negative scales, and pivot stability.

    With a pivot baseline (capture_hierarchy), every baseline node must exist with the same
    parent, location, rotation (compared as quaternions, q == -q) and scale."""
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
                if required is not None:
                    errors.append(f'hierarchy: parent {parent_name} missing')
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
        _, _, scl = _basis(ob)
        if any(abs(float(s) - 1.0) > scale_tol for s in scl):
            warnings.append(f'transform: {ob.name} has non-unit scale ({scl[0]:.4f}, {scl[1]:.4f}, {scl[2]:.4f})')

    if pivot_baseline:
        for name, ref in pivot_baseline.items():
            ob = by_name.get(name)
            if ob is None:
                errors.append(f'pivot: baseline node {name} disappeared')
                continue
            actual_parent = ob.parent.name if ob.parent else None
            if actual_parent != ref.get('parent'):
                errors.append(f'pivot: {name} parent changed ({ref.get("parent")} -> {actual_parent})')
            loc, rot, scl = _basis(ob)
            loc_diff = max(abs(float(a) - float(b)) for a, b in zip(loc, ref['location']))
            if 'rotation_quaternion' in ref:
                ang = quat_angle(tuple(rot), ref['rotation_quaternion'])
            else:
                ang = max(abs(float(a) - float(b)) for a, b in zip(ob.rotation_euler, ref['rotation_euler']))
            scl_diff = max(abs(float(a) - float(b)) for a, b in zip(scl, ref['scale']))
            if loc_diff > tol:
                errors.append(f'pivot: {name} location shifted by {loc_diff*1000:.3f} mm')
            if ang > angle_tol:
                errors.append(f'pivot: {name} rotation shifted by {math.degrees(ang):.3f} deg')
            if scl_diff > scale_tol:
                errors.append(f'pivot: {name} scale shifted by {scl_diff:.4f}')
        extra = sorted(set(by_name) - set(pivot_baseline))
        if extra:
            warnings.append(f'pivot: nodes not in the baseline: {extra[:10]}')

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
            if np.any(ha < lb - 1e-6) or np.any(hb < la - 1e-6):
                continue
            hits = ta.overlap(tb)
            if hits:
                clashes.append({'a': na, 'b': nb, 'hits': len(hits)})
    return clashes


def audit_scene(objs, *, policy=None, required=None, expected_children=None, pivot_baseline=None,
                exceptions=None, profile=None, absolute=False):
    """Stages 1 and 2 (base + evaluated) audit of a list of Blender objects, approved by policy.py.

    exceptions: policy.ExceptionTable (legacy nodes only); profile: 'lod0' | 'lod1' | 'lod2' |
    None; absolute: ignore every exception."""
    policy = policy or AuditPolicy()
    dg = bpy.context.evaluated_depsgraph_get()

    h_err, h_warn = audit_hierarchy(
        objs, required=required, expected_children=expected_children,
        pivot_baseline=pivot_baseline, tol=policy.pivot_tol, scale_tol=policy.scale_tol,
    )
    findings = []
    objects_report = []
    for ob in objs:
        if ob.get(HELPER_PROP) or ob.type not in ('MESH', 'CURVE'):
            continue
        res = audit_object(ob, depsgraph=dg, policy=policy,
                           check_bvh=policy.check_bvh, check_self_isect=policy.check_self_isect)
        objects_report.append(res)
        for stage in ('base', 'evaluated'):
            m = policy_metrics(res[stage])
            if m:
                findings += ak_policy.evaluate_node(ob.name, stage, m, exceptions=exceptions,
                                                    profile=profile, absolute=absolute)

    warnings = list(h_warn)
    cross_obj = []
    if policy.check_cross_object_isect:
        cross_obj = _cross_object_intersections(objs, depsgraph=dg)
        for cl in cross_obj:
            warnings.append(f'cross-object: {cl["a"]} x {cl["b"]} ({cl["hits"]} intersecting tri pairs)')

    status, counts = ak_policy.summarize(findings)
    if h_err:
        status = ak_policy.FAIL
    critical = list(h_err) + [ak_policy.format_finding(f) for f in findings if f['status'] == ak_policy.FAIL]
    warnings += [ak_policy.format_finding(f) for f in findings if f['status'] == ak_policy.WARNING]

    def total(key):
        vals = [r['evaluated'].get(key, 0) for r in objects_report if not r['evaluated'].get('empty_evaluated')]
        return None if any(v is None for v in vals) else sum(vals)

    summary = {
        'objects_audited': len(objects_report),
        'tris_evaluated': sum(r['evaluated'].get('tris', 0) for r in objects_report),
        'nonmanifold_edges': total('nonmanifold_edges'),
        'unintentional_open_edges': total('unintentional_open_edges'),
        'loose_verts': total('loose_verts'),
        'degenerate_faces': total('degenerate_faces'),
        'inverted_components': total('inverted_components'),
        'flipped_edges': total('flipped_edges'),
        'null_corner_normals': total('null_corner_normals'),
        'self_intersections': total('self_intersections'),
        'coplanar_mm2': total('coplanar_mm2'),
        'status': status,
        'status_counts': counts,
        'critical_count': len(critical),
        'warning_count': len(warnings),
    }
    return {
        'summary': summary,
        'status': status,
        'findings': findings,
        'critical': critical,
        'warnings': warnings,
        'hierarchy_errors': h_err,
        'objects': objects_report,
        'cross_object_intersections': cross_obj,
    }


def print_audit_report(report, prefix='[audit]', max_warnings=30):
    s = report['summary']

    def show(v, fmt='{}'):
        return 'n/c' if v is None else fmt.format(v)
    print(f'{prefix} {s["objects_audited"]} objs | {s["tris_evaluated"]:,} eval tris | '
          f'nonman={show(s["nonmanifold_edges"])} open={show(s["unintentional_open_edges"])} '
          f'looseV={show(s["loose_verts"])} degen={show(s["degenerate_faces"])} inv={show(s["inverted_components"])} '
          f'flip={show(s["flipped_edges"])} nullN={show(s["null_corner_normals"])} '
          f'selfIsect={show(s["self_intersections"])} copl={show(s["coplanar_mm2"], "{:.1f}mm2")} | '
          f'{s["status"]} CRITICAL={s["critical_count"]} WARN={s["warning_count"]}', flush=True)
    for e in report.get('hierarchy_errors', ()):
        print(f'{prefix} FAIL hierarchy: {e}', flush=True)
    ak_policy.print_findings(report.get('findings', []), prefix=prefix, max_lines=max_warnings)
