"""Read-only geometry audit of an exported cloth GLB (nothing is modified or re-exported).

    blender -b --factory-startup --python-exit-code 1 -P tools/qa/glb_geometry_audit.py -- \
        public/models/sagittarius-ex.glb tmp/render-audit/geometry.json

Per glTF node (after Draco decoding, in glTF space) it reports:
  tris                      triangles
  open_edges                border edges of open shells (expected: the plates are open shells)
  nonmanifold_edges         edges shared by three or more faces
  flipped_edges             manifold edges whose two faces disagree on winding (a face turned
                            inside out within an otherwise consistent surface)
  degenerate_tris           triangles with area under 1e-12 m^2 (no normal)
  zero_normals              corner normals of length ~0 as stored in the file
  normal_vs_winding         corners whose stored normal points against the triangle's own winding
                            (dot < -0.2): the renderer flips them for back faces, so they light
                            from the wrong side
  quant_step_mm             Draco position quantization step (largest extent / (2^14 - 1))
"""
import json
import os
import sys

import bmesh
import bpy
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
src, out = argv[0], argv[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.abspath(src))

QBITS = 16  # export_glb quantizes positions to 16 bits since the render audit
rows = []
for ob in bpy.data.objects:
    if ob.type != 'MESH':
        continue
    me = ob.data
    me.calc_loop_triangles()
    n_tri = len(me.loop_triangles)
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    extent = float((co.max(axis=0) - co.min(axis=0)).max()) if len(co) else 0.0

    # stored corner normals vs. the winding of each triangle
    tri_verts = np.empty(n_tri * 3, dtype=np.int64)
    me.loop_triangles.foreach_get('vertices', tri_verts)
    tri_verts = tri_verts.reshape(-1, 3)
    tri_loops = np.empty(n_tri * 3, dtype=np.int64)
    me.loop_triangles.foreach_get('loops', tri_loops)
    tri_loops = tri_loops.reshape(-1, 3)
    a, b, c = co[tri_verts[:, 0]], co[tri_verts[:, 1]], co[tri_verts[:, 2]]
    cross = np.cross(b - a, c - a)
    area2 = np.linalg.norm(cross, axis=1)
    degenerate = int((area2 < 2e-12).sum())
    fn = cross / np.maximum(area2, 1e-30)[:, None]
    ln = np.empty(len(me.loops) * 3)
    me.corner_normals.foreach_get('vector', ln) if hasattr(me, 'corner_normals') else me.loops.foreach_get('normal', ln)
    ln = ln.reshape(-1, 3)
    corner_n = ln[tri_loops]  # (tris, 3, 3)
    lens = np.linalg.norm(corner_n, axis=2)
    zero_normals = int((lens < 1e-6).sum())
    dots = np.einsum('tcj,tj->tc', corner_n, fn)
    valid = area2 >= 2e-12
    against = int(((dots < -0.2) & valid[:, None]).sum())

    bm = bmesh.new()
    bm.from_mesh(me)
    open_edges = nonman = flipped = 0
    for e in bm.edges:
        k = len(e.link_faces)
        if k == 1:
            open_edges += 1
        elif k > 2:
            nonman += 1
        elif k == 2 and not e.is_contiguous:
            flipped += 1
    bm.free()
    mats = sorted({m.name for m in me.materials if m})
    rows.append({
        'node': ob.name, 'materials': mats, 'tris': n_tri, 'open_edges': open_edges, 'nonmanifold_edges': nonman,
        'flipped_edges': flipped, 'degenerate_tris': degenerate, 'zero_normals': zero_normals,
        'normal_vs_winding': against, 'extent_m': round(extent, 4),
        'quant_step_mm': round(extent / (2 ** QBITS - 1) * 1000, 4),
    })
    print(f"{ob.name:28s} {n_tri:>9,} tris  open {open_edges:>7,}  nonman {nonman:>6,}  flipped {flipped:>6,}  "
          f"degen {degenerate:>5,}  zeroN {zero_normals:>4,}  N-vs-wind {against:>7,}  q {rows[-1]['quant_step_mm']:.3f} mm", flush=True)

os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
with open(out, 'w', encoding='utf-8') as fh:
    json.dump(rows, fh, indent=1)
tot = {k: sum(r[k] for r in rows) for k in ('tris', 'open_edges', 'nonmanifold_edges', 'flipped_edges', 'degenerate_tris', 'zero_normals', 'normal_vs_winding')}
print('[total]', tot, flush=True)
