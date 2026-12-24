"""Every pair of pieces that run through each other in one form, with where they cross. The totem's
critical pairs are a pass/fail list in stance_check.py; this one lists all of them, to find a new
crossing after a change of shape or pose (docs/pipeline-das-armaduras.md, 8.4).

    node tools/qa/export-poses.mjs tmp/poses.json
    blender -b --factory-startup --python-exit-code 1 -P tools/blender/qa_crossings.py -- \\
        --form object [--rebuild coxal,estrutura] [--detail 2.8] [--glb public/models/sagittarius-classic-lite.glb]

For Virgo: node tools/qa/export-poses-virgo.mjs, then --poses tmp/poses-virgo.json --build build_virgo
--glb public/models/virgo-classic-lite.glb.

--form is object, worn or a moment of the worn cloth's shot (disparo-subida, -meio, -encaixe, -puxada,
-tensa, -seguimento, -descida: export-poses.mjs SHOT_FRAMES).

--rebuild builds those pieces from the current code instead of taking them from the GLB. Pieces of one
part (a wing and its feathers) are not compared with each other. Expected contacts in the totem: the
glove with the bow, the arrow and the string; the bracer with the arm; the bow with the arrow and the
string. Background only: it empties the scene it starts with.
"""
import argparse
import itertools
import os
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import live  # noqa: E402
from armorkit import kit  # noqa: E402


def soup(placed):
    """Triangles of every placed part in site axes, by part (a wing with its feathers counts as one)."""
    out = {}
    for part, root in placed.items():
        for ob in [root] + list(root.children_recursive):
            if ob.type != 'MESH' or ob.hide_render:
                continue
            me = ob.data
            v = np.empty(len(me.vertices) * 3)
            me.vertices.foreach_get('co', v)
            W = np.array(ob.matrix_world)
            v = v.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]
            v = np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1)
            me.calc_loop_triangles()
            t = np.empty(len(me.loop_triangles) * 3, int)
            me.loop_triangles.foreach_get('vertices', t)
            name = ob.name.split(':', 1)[1].split('.')[0]
            if name.startswith(('asa-e:', 'asa-d:')):
                name = name[:5]
            V, T = out.setdefault(name, ([], []))
            T.append(t.reshape(-1, 3) + sum(map(len, V)))
            V.append(v)
    return {k: (np.vstack(V), np.vstack(T)) for k, (V, T) in out.items()}


def crossings(parts):
    trees = {k: BVHTree.FromPolygons(V.tolist(), T.tolist()) for k, (V, T) in parts.items()}
    box = {k: (V.min(0), V.max(0)) for k, (V, T) in parts.items()}
    rows = []
    for a, b in itertools.combinations(parts, 2):
        if a.split(':')[0] == b.split(':')[0]:
            continue
        if (box[a][0] > box[b][1]).any() or (box[b][0] > box[a][1]).any():
            continue
        hit = trees[a].overlap(trees[b])
        if hit:
            V, T = parts[a]
            c = V[T[[h[0] for h in hit]]].mean(1)
            rows.append((len(hit), a, b, c.min(0), c.max(0)))
    return sorted(rows, key=lambda r: -r[0])


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--form', default='object', help='object, worn or disparo-* (export-poses.mjs)')
    ap.add_argument('--rebuild', default='')
    ap.add_argument('--detail', type=float, default=2.8)
    ap.add_argument('--glb', default=os.path.join(ROOT, 'public/models/sagittarius-classic-lite.glb'))
    ap.add_argument('--poses', default=os.path.join(ROOT, 'tmp/poses.json'))
    ap.add_argument('--build', default='build_sagittarius', help='the cloth\'s build module (build_virgo)')
    args = ap.parse_args(argv)
    if not bpy.app.background:
        sys.exit('qa_crossings.py empties the scene: run it with blender -b, never in an open file')
    kit.DETAIL = args.detail
    scn = bpy.context.scene
    for ob in list(scn.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    scn['live'], live.SCENE['name'] = True, scn.name
    placed = live.assemble(args.poses, args.glb, form=args.form, rebuild=[p for p in args.rebuild.split(',') if p], build=args.build)
    rows = crossings(soup(placed))
    for n, a, b, lo, hi in rows:
        print(f'[crossings] {n:6} {a} x {b}  x {lo[0]:.2f}..{hi[0]:.2f} y {lo[1]:.2f}..{hi[1]:.2f} z {lo[2]:.2f}..{hi[2]:.2f}')
    print(f'[crossings] {args.form}: {len(rows)} pairs')


main()
