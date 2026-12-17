"""Read-only geometry & hierarchy audit of an exported cloth GLB (nothing is modified or re-exported).

    blender -b --factory-startup --python-exit-code 1 -P tools/qa/glb_geometry_audit.py -- \
        public/models/sagittarius-classic.glb tmp/render-audit/geometry.json [--strict]

Per glTF mesh node (after Draco decoding, in glTF space) it reports:
  tris                      triangles
  open_edges                border edges in glTF primitive (includes sharp-edge / material splits)
  welded_open_edges         open border edges AFTER welding coincident sharp-edge seams (dist=1e-5 m):
                            true unintentional holes on closed solids!
  nonmanifold_edges         edges shared by three or more faces
  flipped_edges             manifold edges whose two faces disagree on winding
  loose_verts               orphan vertices not connected to any face
  degenerate_tris           triangles with area under 1e-12 m^2 (no normal)
  inverted_components       closed connected components with negative signed volume
  zero_normals              corner normals of length ~0 as stored in the file
  normal_vs_winding         corners whose stored normal points against the triangle's own winding
  quant_step_mm             Draco position quantization step (largest extent / (2^qbits - 1))

Also validates node hierarchy, parent-child links, and transform sanity (finite matrices, no
negative scale determinant). With --strict, exits with code 1 on any critical GLB defect.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS_BLENDER = os.path.abspath(os.path.join(HERE, '..', 'blender'))
if TOOLS_BLENDER not in sys.path:
    sys.path.insert(0, TOOLS_BLENDER)

import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402

from armorkit import audit as ak_audit  # noqa: E402


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('src', help='Path to input .glb file')
    ap.add_argument('out', help='Path to output .json report')
    ap.add_argument('--qbits', type=int, default=16, help='Draco position quantization bits (for step estimate)')
    ap.add_argument('--strict', action='store_true', help='Fail (exit 1) on critical GLB defects')
    ap.add_argument('--hierarchy-ref', help='Optional JSON snapshot of expected node hierarchy/pivots')
    args = ap.parse_args(argv)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(args.src))

    pivot_ref = None
    if args.hierarchy_ref and os.path.exists(args.hierarchy_ref):
        with open(args.hierarchy_ref, 'r', encoding='utf-8') as fh:
            pivot_ref = json.load(fh)

    h_errors, h_warnings = ak_audit.audit_hierarchy(list(bpy.data.objects), pivot_baseline=pivot_ref)

    rows = []
    critical = list(h_errors)
    warnings = list(h_warnings)

    for ob in sorted(bpy.data.objects, key=lambda o: o.name):
        if ob.type != 'MESH':
            continue
        me = ob.data
        me.calc_loop_triangles()
        n_tri = len(me.loop_triangles)
        nv = len(me.vertices)
        co = np.empty(nv * 3)
        me.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)
        extent = float((co.max(axis=0) - co.min(axis=0)).max()) if len(co) else 0.0

        info = ak_audit.inspect_mesh(
            me, matrix_world=None, name=ob.name, allow_open=False,
            check_bvh=False, check_self_isect=False, glb_mode=True,
        )

        # Stored corner normals vs triangle winding (matches original metric exactly)
        tri_verts = np.empty(n_tri * 3, dtype=np.int64)
        me.loop_triangles.foreach_get('vertices', tri_verts)
        tri_verts = tri_verts.reshape(-1, 3)
        tri_loops = np.empty(n_tri * 3, dtype=np.int64)
        me.loop_triangles.foreach_get('loops', tri_loops)
        tri_loops = tri_loops.reshape(-1, 3)
        a, b, c = co[tri_verts[:, 0]], co[tri_verts[:, 1]], co[tri_verts[:, 2]]
        cross = np.cross(b - a, c - a)
        area2 = np.linalg.norm(cross, axis=1)
        fn = cross / np.maximum(area2, 1e-30)[:, None]
        ln = np.empty(len(me.loops) * 3)
        me.corner_normals.foreach_get('vector', ln) if hasattr(me, 'corner_normals') else me.loops.foreach_get('normal', ln)
        ln = ln.reshape(-1, 3)
        corner_n = ln[tri_loops]
        zero_normals = int((np.linalg.norm(corner_n, axis=2) < 1e-6).sum())
        dots = np.einsum('tcj,tj->tc', corner_n, fn)
        against = int(((dots < -0.2) & (area2 >= 2e-12)[:, None]).sum())

        q_m = extent / (2 ** args.qbits - 1) if extent else 0.0
        # Separate real open holes from Draco per-primitive quantization offsets between material slots
        # (a shared vertex between e.g. gold and inner can shift by up to ~2.5-5x quant step).
        if info['open_edges'] > 0:
            quant_weld_dist = max(1e-5, q_m * 5.0)
            wider_open, _ = ak_audit._post_weld_open_edges(me, dist=quant_weld_dist)
            real_open = min(info['open_edges'], wider_open)
        else:
            real_open = 0

        mats = sorted({m.name for m in me.materials if m})
        row = {
            'node': ob.name,
            'parent': ob.parent.name if ob.parent else None,
            'materials': mats,
            'tris': n_tri,
            'open_edges': info.get('split_seam_edges', info['open_edges']),
            'welded_open_edges': info['open_edges'],
            'real_open_edges': real_open,
            'draco_seam_open_edges': max(0, info['open_edges'] - real_open),
            'nonmanifold_edges': info['nonmanifold_edges'],
            'flipped_edges': info['flipped_edges'],
            'loose_verts': info['loose_verts'],
            'degenerate_tris': info['degenerate_faces'],
            'inverted_components': info['inverted_components'],
            'zero_normals': zero_normals,
            'normal_vs_winding': against,
            'extent_m': round(extent, 4),
            'quant_step_mm': round(q_m * 1000, 4),
        }
        rows.append(row)

        if row['nonmanifold_edges']:
            critical.append(f"{ob.name}: {row['nonmanifold_edges']} nonmanifold_edges in GLB")
        if row['flipped_edges']:
            critical.append(f"{ob.name}: {row['flipped_edges']} flipped_edges in GLB")
        if row['loose_verts']:
            critical.append(f"{ob.name}: {row['loose_verts']} loose_verts in GLB")
        if row['zero_normals']:
            critical.append(f"{ob.name}: {row['zero_normals']} zero_normals in GLB")
        if row['inverted_components']:
            critical.append(f"{ob.name}: {row['inverted_components']} inverted_components in GLB")
        if row['real_open_edges']:
            warnings.append(f"{ob.name}: {row['real_open_edges']} real post-weld open edges in GLB")
        if row['draco_seam_open_edges']:
            warnings.append(f"{ob.name}: {row['draco_seam_open_edges']} Draco material-seam quant offsets (not holes)")
        if row['degenerate_tris']:
            warnings.append(f"{ob.name}: {row['degenerate_tris']} post-Draco degenerate tris")

        print(f"{ob.name:28s} {n_tri:>9,} tris  realOpen {row['real_open_edges']:>4,}  "
              f"dracoSeam {row['draco_seam_open_edges']:>5,}  nonman {row['nonmanifold_edges']:>4,}  "
              f"flip {row['flipped_edges']:>4,}  degen {row['degenerate_tris']:>4,}  zeroN {zero_normals:>3,}  "
              f"N-vs-wind {against:>6,}  q {row['quant_step_mm']:.3f} mm", flush=True)

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8') as fh:
        json.dump(rows, fh, indent=1)
    tot = {
        k: sum(r[k] for r in rows)
        for k in ('tris', 'open_edges', 'welded_open_edges', 'real_open_edges', 'draco_seam_open_edges',
                  'nonmanifold_edges', 'flipped_edges', 'loose_verts', 'degenerate_tris',
                  'inverted_components', 'zero_normals', 'normal_vs_winding')
    }
    print('[total]', tot, flush=True)
    if warnings:
        print(f'[glb-audit] {len(warnings)} contextualized warnings', flush=True)
    if critical:
        for msg in critical:
            print(f'[glb-audit] CRITICAL: {msg}', flush=True)
        if args.strict:
            sys.exit(1)


if __name__ == '__main__':
    main()
