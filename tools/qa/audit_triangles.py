"""Deep triangle, vertex, density, and detail-type distribution audit for Sagittarius Cloth.

Runs inside headless Blender (read-only: does not modify any GLB or asset) to map every
triangle across all 15 pieces, 43 scene nodes, and detail categories, and quantifies
flat/straight over-tessellation (dihedral angle < 1 deg + short edge < 2.5 mm) so
selective optimization targets real waste without hurting visual silhouette or detail.

Usage:
    blender -b --factory-startup --python-exit-code 1 -P tools/qa/audit_triangles.py -- \
        --variant classic --detail 0.5 --out tmp/opt-bench/triangle_audit.json \
        --glb public/models/sagittarius-classic.glb
"""
import argparse
import json
import os
import sys
import time
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS_BLENDER = os.path.abspath(os.path.join(HERE, '..', 'blender'))
if TOOLS_BLENDER not in sys.path:
    sys.path.insert(0, TOOLS_BLENDER)

import bpy  # noqa: E402
import numpy as np  # noqa: E402

from armorkit import blend, kit, native  # noqa: E402


# Mirror multipliers in the Three.js viewer (sided pieces appear twice in Montada & Objeto)
SIDED_PIECES = {'ombreira', 'bracelete', 'manopla', 'coxal', 'perneira', 'asa'}
FORMS = {
    'montada': {'elmo', 'peitoral', 'dorsal', 'cinturao', 'saiote', 'ombreira', 'bracelete',
                'manopla', 'coxal', 'perneira', 'asa'},
    'objeto': {'elmo', 'peitoral', 'dorsal', 'cinturao', 'saiote', 'ombreira', 'bracelete',
               'manopla', 'coxal', 'perneira', 'asa', 'arco', 'flecha', 'estrutura'},
    'caixa': {'caixa'},
}


def _geo_tris(g):
    if g is None:
        return 0
    if isinstance(g, (list, tuple)):
        return sum(_geo_tris(x) for x in g)
    if not hasattr(g, 'F'):
        return 0
    return sum(max(0, len(f) - 2) for f in g.F)


def _mesh_metrics(me):
    """Exact triangles, vertices, surface area (cm^2), edge length stats, and flat-waste ratio."""
    nv = len(me.vertices)
    nf = len(me.polygons)
    if not nf:
        return {'verts': nv, 'tris': 0, 'area_cm2': 0.0, 'tris_per_cm2': 0.0,
                'median_edge_mm': 0.0, 'flat_short_edge_pct': 0.0}
    co = np.empty(nv * 3, dtype=np.float64)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)

    me.calc_loop_triangles()
    nt = len(me.loop_triangles)
    tv = np.empty(nt * 3, dtype=np.int64)
    me.loop_triangles.foreach_get('vertices', tv)
    tv = tv.reshape(-1, 3)

    a, b, c = co[tv[:, 0]], co[tv[:, 1]], co[tv[:, 2]]
    cross = np.cross(b - a, c - a)
    area_m2 = 0.5 * float(np.linalg.norm(cross, axis=1).sum())
    area_cm2 = area_m2 * 1e4

    # Edge lengths
    ne = len(me.edges)
    ev = np.empty(ne * 2, dtype=np.int64)
    me.edges.foreach_get('vertices', ev)
    ev = ev.reshape(-1, 2)
    elen = np.linalg.norm(co[ev[:, 1]] - co[ev[:, 0]], axis=1)
    med_mm = float(np.median(elen) * 1000.0) if ne else 0.0
    sub_1mm_pct = float((elen < 0.001).mean() * 100.0) if ne else 0.0
    sub_2mm_pct = float((elen < 0.002).mean() * 100.0) if ne else 0.0

    # Dihedral angle across manifold edges using polygon normals (fast vectorized)
    fn = np.empty(nf * 3, dtype=np.float64)
    me.polygons.foreach_get('normal', fn)
    fn = fn.reshape(-1, 3)
    nl = len(me.loops)
    le = np.empty(nl, dtype=np.int64)
    me.loops.foreach_get('edge_index', le)
    lt = np.empty(nf, dtype=np.int64)
    me.polygons.foreach_get('loop_total', lt)
    loop_poly = np.repeat(np.arange(nf, dtype=np.int64), lt)

    order = np.argsort(le, kind='mergesort')
    le_s = le[order]
    lp_s = loop_poly[order]
    # Find manifold edges (count == 2)
    counts = np.bincount(le, minlength=ne)
    starts = np.cumsum(counts) - counts
    man = np.flatnonzero(counts == 2)
    if len(man):
        p0 = lp_s[starts[man]]
        p1 = lp_s[starts[man] + 1]
        dots = np.clip(np.einsum('ij,ij->i', fn[p0], fn[p1]), -1.0, 1.0)
        flat_1deg = dots > 0.9998477  # cos(1 deg)
        flat_2deg = dots > 0.9993908  # cos(2 deg)
        short_25 = elen[man] < 0.0025
        flat_1_short_pct = float((flat_1deg & short_25).mean() * 100.0)
        flat_2_short_pct = float((flat_2deg & short_25).mean() * 100.0)
    else:
        flat_1_short_pct = 0.0
        flat_2_short_pct = 0.0

    return {
        'verts': nv,
        'tris': nt,
        'area_cm2': round(area_cm2, 2),
        'tris_per_cm2': round(nt / max(area_cm2, 1e-6), 1),
        'median_edge_mm': round(med_mm, 3),
        'edges_lt_1mm_pct': round(sub_1mm_pct, 1),
        'edges_lt_2mm_pct': round(sub_2mm_pct, 1),
        'flat_1deg_short_pct': round(flat_1_short_pct, 1),
        'flat_2deg_short_pct': round(flat_2_short_pct, 1),
    }


def _inspect_glb_file(path):
    """Imports a GLB and reports exact decoded vertex/tri/primitive/VRAM buffer sizes."""
    if not path or not os.path.exists(path):
        return None
    blend.reset()
    t0 = time.time()
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(path))
    imp_s = time.time() - t0
    nodes = {}
    tot_v = tot_t = tot_prims = tot_vram = 0
    for ob in sorted(bpy.data.objects, key=lambda o: o.name):
        if ob.type != 'MESH':
            continue
        me = ob.data
        me.calc_loop_triangles()
        nv = len(me.vertices)
        nt = len(me.loop_triangles)
        n_prims = max(1, len({p.material_index for p in me.polygons}))
        # Three.js runtime decoded GPU/CPU geometry bytes per attribute:
        # POSITION Float32x3 (12B) + NORMAL Float32x3 (12B) + COLOR_0 Uint16x4 (8B) = 32 B/vert
        # Index buffer: Uint16 (2B) if nv <= 65535 else Uint32 (4B) per triangle corner
        idx_b = (2 if nv <= 65535 else 4) * (nt * 3)
        vram_b = nv * 32 + idx_b
        nodes[ob.name] = {
            'verts': nv,
            'tris': nt,
            'primitives': n_prims,
            'gpu_bytes': vram_b,
        }
        tot_v += nv
        tot_t += nt
        tot_prims += n_prims
        tot_vram += vram_b
    return {
        'path': path,
        'disk_bytes': os.path.getsize(path),
        'blender_import_s': round(imp_s, 3),
        'total_verts': tot_v,
        'total_tris': tot_t,
        'total_primitives': tot_prims,
        'gpu_buffer_bytes': tot_vram,
        'cpu_plus_gpu_mb': round((tot_vram * 2) / (1024 * 1024), 2),
        'nodes': nodes,
    }


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--variant', default='classic', choices=('classic', 'ex'))
    ap.add_argument('--detail', type=float, default=0.5)
    ap.add_argument('--out', required=True)
    ap.add_argument('--glb', default='')
    ap.add_argument('--glb-lite', default='')
    args = ap.parse_args(argv)

    os.environ['ARMOR_DETAIL'] = str(args.detail)
    kit.DETAIL = args.detail

    import build_sagittarius
    from sagittarius import box, common, frame, limbs, torso, variant, wings, perneira_hybrid

    variant.NAME = args.variant

    # Instrument primitive builders non-destructively to attribute every triangle to a detail type!
    current_piece = {'name': None}
    current_ctx = {'stack': []}  # tracks nested calls (e.g., stud_geo inside lathe, slab inside chased_plate)
    cat_tris = defaultdict(lambda: defaultdict(int))
    cat_calls = defaultdict(lambda: defaultdict(int))

    def record(cat, n):
        p = current_piece['name']
        if p and n > 0:
            cat_tris[p][cat] += int(n)
            cat_calls[p][cat] += 1

    # Wrap kit.slab to split top_cap, bottom_inner_cap, and bevel_rings!
    orig_slab = kit.slab
    def wrapped_slab(outline, holes=(), t=0.005, bevel=0.0016, step=0.005, prof=None, slot='gold',
                     grid=None, guides=None, inner=None):
        in_chased = 'chased_plate' in current_ctx['stack']
        has_guides = guides is not None and len(guides) > 0
        g = orig_slab(outline, holes=holes, t=t, bevel=bevel, step=step, prof=prof, slot=slot,
                      grid=grid, guides=guides, inner=inner)
        if not current_ctx['stack'] or (len(current_ctx['stack']) == 1 and in_chased):
            # Classify each face of the slab by its vertex z range:
            # top cap: all z >= t - 1e-6; bottom cap: all z <= 1e-6; otherwise bevel ring!
            V = g.V
            top_t = bot_t = bev_t = 0
            for f in g.F:
                nt = max(0, len(f) - 2)
                zs = V[list(f), 2]
                if zs.min() >= t - 1e-5:
                    top_t += nt
                elif zs.max() <= 1e-5:
                    bot_t += nt
                else:
                    bev_t += nt
            top_cat = 'plates_chased_top' if (in_chased and has_guides) else 'plates_plain_top'
            record(top_cat, top_t)
            record('plates_bottom_inner' if inner else 'plates_bottom_cap', bot_t)
            record('plates_bevel_rings', bev_t)
        return g

    orig_chased = common.chased_plate
    def wrapped_chased(*a, **kw):
        current_ctx['stack'].append('chased_plate')
        try:
            return orig_chased(*a, **kw)
        finally:
            current_ctx['stack'].pop()

    orig_ribbon = kit.ribbon
    def wrapped_ribbon(*a, **kw):
        g = orig_ribbon(*a, **kw)
        if not current_ctx['stack']:
            record('ribbons_and_scrolls', _geo_tris(g))
        return g

    orig_plate_rim = common.plate_rim
    def wrapped_plate_rim(*a, **kw):
        current_ctx['stack'].append('plate_rim')
        try:
            g = orig_plate_rim(*a, **kw)
        finally:
            current_ctx['stack'].pop()
        if not current_ctx['stack']:
            record('plate_rims', _geo_tris(g))
        return g

    orig_plate_rivets = common.plate_rivets
    def wrapped_plate_rivets(*a, **kw):
        current_ctx['stack'].append('rivets')
        try:
            g = orig_plate_rivets(*a, **kw)
        finally:
            current_ctx['stack'].pop()
        if not current_ctx['stack']:
            record('rivets_and_studs', _geo_tris(g))
        return g

    orig_studs = kit.studs
    def wrapped_studs(*a, **kw):
        current_ctx['stack'].append('rivets')
        try:
            g = orig_studs(*a, **kw)
        finally:
            current_ctx['stack'].pop()
        if not current_ctx['stack']:
            record('rivets_and_studs', _geo_tris(g))
        return g

    orig_stud_geo = kit.stud_geo
    def wrapped_stud_geo(*a, **kw):
        current_ctx['stack'].append('rivet_geo')
        try:
            g = orig_stud_geo(*a, **kw)
        finally:
            current_ctx['stack'].pop()
        if not current_ctx['stack']:
            record('rivets_and_studs', _geo_tris(g))
        return g

    orig_gem_on = kit.gem_on
    def wrapped_gem_on(*a, **kw):
        current_ctx['stack'].append('gem')
        try:
            g = orig_gem_on(*a, **kw)
        finally:
            current_ctx['stack'].pop()
        if not current_ctx['stack']:
            record('gems_and_bezels', _geo_tris(g))
        return g

    orig_lathe = kit.lathe
    def wrapped_lathe(*a, **kw):
        g = orig_lathe(*a, **kw)
        if not current_ctx['stack']:
            record('lathes', _geo_tris(g))
        return g

    orig_tube = kit.tube
    def wrapped_tube(*a, **kw):
        g = orig_tube(*a, **kw)
        if not current_ctx['stack']:
            record('tubes', _geo_tris(g))
        return g

    orig_ellipsoid = kit.ellipsoid
    def wrapped_ellipsoid(*a, **kw):
        g = orig_ellipsoid(*a, **kw)
        if not current_ctx['stack']:
            record('ellipsoids_balls', _geo_tris(g))
        return g

    orig_feather = wings.feather
    def wrapped_feather(*a, **kw):
        current_ctx['stack'].append('feather')
        try:
            g = orig_feather(*a, **kw)
        finally:
            current_ctx['stack'].pop()
        p = current_piece['name']
        cat = 'feathers_wing_ex' if p == 'asa' else 'feathers_small'
        if not current_ctx['stack']:
            record(cat, _geo_tris(g))
        return g

    orig_statue_feather = wings._statue_feather
    def wrapped_statue_feather(*a, **kw):
        current_ctx['stack'].append('statue_feather')
        try:
            g = orig_statue_feather(*a, **kw)
        finally:
            current_ctx['stack'].pop()
        # Distinguish primary / secondary / covert via stack frame caller
        import inspect
        caller = inspect.stack()[1].function
        if caller == 'primary':
            cat = 'feathers_primaries'
        elif caller == 'secondary':
            cat = 'feathers_secondaries'
        else:
            cat = 'feathers_coverts'
        if not current_ctx['stack']:
            record(cat, _geo_tris(g))
        return g

    orig_sbez = native.surface_bezier_curve
    def wrapped_sbez(*a, **kw):
        ob = orig_sbez(*a, **kw)
        dg = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        try:
            nt = sum(len(p.vertices) - 2 for p in me.polygons) if me else 0
            record('native_bezier_curves', nt)
        finally:
            ev.to_mesh_clear()
        return ob

    # Patch everywhere modules hold direct references
    for mod in (kit, common, frame, wings, box, limbs, torso, perneira_hybrid, build_sagittarius):
        if hasattr(mod, 'slab'): mod.slab = wrapped_slab
        if hasattr(mod, 'chased_plate'): mod.chased_plate = wrapped_chased
        if hasattr(mod, 'ribbon'): mod.ribbon = wrapped_ribbon
        if hasattr(mod, 'plate_rim'): mod.plate_rim = wrapped_plate_rim
        if hasattr(mod, 'plate_rivets'): mod.plate_rivets = wrapped_plate_rivets
        if hasattr(mod, 'studs'): mod.studs = wrapped_studs
        if hasattr(mod, 'stud_geo'): mod.stud_geo = wrapped_stud_geo
        if hasattr(mod, 'gem_on'): mod.gem_on = wrapped_gem_on
        if hasattr(mod, 'lathe'): mod.lathe = wrapped_lathe
        if hasattr(mod, 'tube'): mod.tube = wrapped_tube
        if hasattr(mod, 'ellipsoid'): mod.ellipsoid = wrapped_ellipsoid
        if hasattr(mod, 'feather'): mod.feather = wrapped_feather
    wings._statue_feather = wrapped_statue_feather
    native.surface_bezier_curve = wrapped_sbez
    # Also check additional modules imported by build_sagittarius
    for mname in ('sagittarius.classic', 'sagittarius.helmet', 'sagittarius.bow', 'sagittarius.relief'):
        if mname in sys.modules:
            mod = sys.modules[mname]
            for fn_name, fn_wrap in (
                ('slab', wrapped_slab), ('chased_plate', wrapped_chased), ('ribbon', wrapped_ribbon),
                ('plate_rim', wrapped_plate_rim), ('plate_rivets', wrapped_plate_rivets),
                ('studs', wrapped_studs), ('stud_geo', wrapped_stud_geo), ('gem_on', wrapped_gem_on),
                ('lathe', wrapped_lathe), ('tube', wrapped_tube), ('ellipsoid', wrapped_ellipsoid),
                ('feather', wrapped_feather),
            ):
                if hasattr(mod, fn_name):
                    setattr(mod, fn_name, fn_wrap)

    blend.reset()
    pieces_report = {}
    objects_report = []
    global_cats = defaultdict(int)
    t_all = time.time()

    for pname, builder in build_sagittarius.PIECES.items():
        current_piece['name'] = pname
        t0 = time.time()
        root = builder()
        dt = time.time() - t0
        # Collect evaluated mesh metrics for root + children
        objs = [o for o in ([root] + list(root.children_recursive))
                if not native.is_helper(o) and o.type in ('MESH', 'CURVE')]
        p_tris = p_verts = 0
        p_area = 0.0
        p_objs = []
        dg = bpy.context.evaluated_depsgraph_get()
        for ob in objs:
            use_eval = ob.type == 'CURVE' or bool(len(ob.modifiers))
            if use_eval:
                eob = ob.evaluated_get(dg)
                me = eob.to_mesh()
            else:
                eob, me = None, ob.data
            try:
                m = _mesh_metrics(me)
            finally:
                if eob is not None:
                    eob.to_mesh_clear()
            m['name'] = ob.name
            m['piece'] = pname
            m['materials'] = [mat.name.split('.')[0] for mat in ob.data.materials if mat]
            m['draw_primitives'] = max(1, len(m['materials']))
            objects_report.append(m)
            p_objs.append(m)
            p_tris += m['tris']
            p_verts += m['verts']
            p_area += m['area_cm2']

        # Attribute any uncategorized triangles (custom lofts, gloves, bow, relief, Solidify+Bevel)
        tracked = sum(cat_tris[pname].values())
        residual = p_tris - tracked
        if residual > 0:
            cat_tris[pname]['custom_or_modifiers'] += residual
        elif residual < 0:
            # e.g. merged/welded or bmesh_repair removed a few tris
            cat_tris[pname]['weld_delta'] = residual

        for k, v in cat_tris[pname].items():
            if v > 0:
                global_cats[k] += v

        mult = 2 if pname in SIDED_PIECES else 1
        pieces_report[pname] = {
            'tris_single': p_tris,
            'verts_single': p_verts,
            'mirror_mult': mult,
            'tris_scene': p_tris * mult,
            'area_cm2': round(p_area, 1),
            'tris_per_cm2': round(p_tris / max(p_area, 1e-6), 1),
            'object_count': len(p_objs),
            'draw_primitives_single': sum(o['draw_primitives'] for o in p_objs),
            'draw_primitives_scene': sum(o['draw_primitives'] for o in p_objs) * mult,
            'build_s': round(dt, 2),
            'categories': dict(sorted(cat_tris[pname].items(), key=lambda kv: -kv[1])),
            'category_calls': dict(cat_calls[pname]),
        }
        print(f'[audit] {pname:12s}: {p_tris:9,d} tris (x{mult}={p_tris*mult:9,d}) | '
              f'{p_tris/max(p_area,1e-6):6.1f} tris/cm2 | {dt:5.2f}s', flush=True)

    total_tris = sum(v['tris_single'] for v in pieces_report.values())
    total_verts = sum(v['verts_single'] for v in pieces_report.values())

    forms_summary = {}
    for fname, pset in FORMS.items():
        ft = sum(pieces_report[p]['tris_scene'] for p in pset if p in pieces_report)
        fv = sum(pieces_report[p]['verts_single'] * pieces_report[p]['mirror_mult'] for p in pset if p in pieces_report)
        fp = sum(pieces_report[p]['draw_primitives_scene'] for p in pset if p in pieces_report)
        forms_summary[fname] = {'tris_visible': ft, 'verts_visible': fv, 'mesh_primitives': fp}

    glb_full = _inspect_glb_file(args.glb) if args.glb else None
    glb_lite = _inspect_glb_file(args.glb_lite) if args.glb_lite else None

    report = {
        'variant': args.variant,
        'detail': args.detail,
        'total_build_s': round(time.time() - t_all, 2),
        'total_tris_single': total_tris,
        'total_verts_single': total_verts,
        'forms_visible': forms_summary,
        'global_categories': {
            k: {'tris': v, 'pct': round(v * 100.0 / max(total_tris, 1), 2)}
            for k, v in sorted(global_cats.items(), key=lambda kv: -kv[1])
        },
        'pieces': dict(sorted(pieces_report.items(), key=lambda kv: -kv[1]['tris_single'])),
        'objects': sorted(objects_report, key=lambda o: -o['tris']),
        'glb_full': glb_full,
        'glb_lite': glb_lite,
    }

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8') as fh:
        json.dump(report, fh, indent=2)

    print('\n=== GLOBAL DETAIL CATEGORIES ===')
    for k, info in report['global_categories'].items():
        print(f'  {k:24s}: {info["tris"]:10,d} tris ({info["pct"]:5.2f}%)')
    print(f'\nTotal single-side: {total_tris:,} tris, {total_verts:,} verts')
    print('Forms visible:', forms_summary)
    print(f'Saved -> {args.out}')


if __name__ == '__main__':
    main()
