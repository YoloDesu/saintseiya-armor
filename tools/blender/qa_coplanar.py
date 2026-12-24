"""Faces of different castings that lie on each other, facing the same way, where the camera can see
them: only those can flicker (z-fighting) in the site. Faces back to back (a plate glued on another)
never flicker and are only counted (docs/pipeline-das-armaduras.md, 8.4).

    blender -b --factory-startup --python-exit-code 1 -P tools/blender/qa_coplanar.py -- \\
        --form worn --parts asa-e,asa-d [--rebuild asa] [--detail 0.5] [--glb ...]

A casting is a connected piece of one object's mesh. A face counts when another casting has a face
within 0.04 mm of its centre with a normal within 5.7 degrees, and it is visible when a ray from it
escapes the whole assembly in at least one of 40 directions. Background only: it empties the scene.
"""
import argparse
import os
import sys
from collections import defaultdict

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import live  # noqa: E402
from armorkit import kit  # noqa: E402


def castings_of(placed, look):
    castings, allV, allT, off = [], [], [], 0
    for part, root in placed.items():
        if part not in look:
            continue
        for ob in [root] + list(root.children_recursive):
            if ob.type != 'MESH' or ob.hide_render:
                continue
            me = ob.data
            v = np.empty(len(me.vertices) * 3)
            me.vertices.foreach_get('co', v)
            W = np.array(ob.matrix_world)
            v = v.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]
            me.calc_loop_triangles()
            t = np.empty(len(me.loop_triangles) * 3, int)
            me.loop_triangles.foreach_get('vertices', t)
            t = t.reshape(-1, 3)
            if np.linalg.det(W[:3, :3]) < 0:
                t = t[:, ::-1]
            lab = np.arange(len(v))
            while True:
                m = lab[t].min(1)
                new = lab.copy()
                for k in range(3):
                    np.minimum.at(new, t[:, k], m)
                new = new[new]
                if (new == lab).all():
                    break
                lab = new
            c = lab[t[:, 0]]
            name = ob.name.split(':', 1)[1].split('.')[0]
            for k in np.unique(c):
                castings.append((name, v, t[c == k]))
            allV.append(v)
            allT.append(t + off)
            off += len(v)
    return castings, BVHTree.FromPolygons(np.vstack(allV).tolist(), np.vstack(allT).tolist(), all_triangles=True)


def coincident(castings, whole):
    rng = np.random.default_rng(1)
    D = rng.normal(size=(40, 3))
    D /= np.linalg.norm(D, axis=1)[:, None]

    def seen(p, n):
        q = Vector(p + n * 3e-4)
        return any(whole.ray_cast(q, Vector(d))[0] is None for d in D if d @ n > 0.15)

    trees = [BVHTree.FromPolygons(v.tolist(), t.tolist(), all_triangles=True) for _, v, t in castings]
    data = []
    for _, v, t in castings:
        A = v[t]
        cr = np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0])
        L = np.linalg.norm(cr, axis=1)
        data.append((A.mean(1), cr / np.maximum(L, 1e-12)[:, None], L / 2, A.reshape(-1, 3).min(0), A.reshape(-1, 3).max(0)))
    total, visible = defaultdict(float), defaultdict(list)
    for i in range(len(castings)):
        for j in range(len(castings)):
            if i == j or (data[i][4] < data[j][3] - 1e-4).any() or (data[j][4] < data[i][3] - 1e-4).any():
                continue
            cen, nor, area, _, _ = data[i]
            for k in np.flatnonzero(((cen > data[j][3] - 1e-4) & (cen < data[j][4] + 1e-4)).all(1)):
                loc, nrm, _, _ = trees[j].find_nearest(Vector(cen[k]), 4e-5)
                if loc is None:
                    continue
                d = float(nor[k] @ np.array(nrm))
                if abs(d) < 0.995:
                    continue
                key = ' x '.join(sorted((castings[i][0], castings[j][0])))
                total[('same way' if d > 0 else 'back to back', key)] += area[k] * 5e5  # each pair is met twice
                if d > 0 and seen(cen[k], nor[k]):
                    visible[key].append((area[k] * 5e5, cen[k]))
    return total, visible


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--form', choices=('object', 'worn'), default='worn')
    ap.add_argument('--parts', required=True, help='parts to look at, as in the poses (asa-e, coxal-d, peitoral...)')
    ap.add_argument('--rebuild', default='')
    ap.add_argument('--detail', type=float, default=2.8)
    ap.add_argument('--glb', default=os.path.join(ROOT, 'public/models/sagittarius-classic-lite.glb'))
    ap.add_argument('--poses', default=os.path.join(ROOT, 'tmp/poses.json'))
    args = ap.parse_args(argv)
    if not bpy.app.background:
        sys.exit('qa_coplanar.py empties the scene: run it with blender -b, never in an open file')
    kit.DETAIL = args.detail
    scn = bpy.context.scene
    for ob in list(scn.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    scn['live'], live.SCENE['name'] = True, scn.name
    placed = live.assemble(args.poses, args.glb, form=args.form, rebuild=[p for p in args.rebuild.split(',') if p])
    bpy.context.view_layer.update()
    total, visible = coincident(*castings_of(placed, args.parts.split(',')))
    sums = defaultdict(float)
    for (kind, _), a in total.items():
        sums[kind] += a
    shown = sum(a for r in visible.values() for a, _ in r)
    print(f'[coplanar] {args.form}: ' + ', '.join(f'{k} {a:.1f} mm2' for k, a in sums.items()) + f' | visible {shown:.1f} mm2')
    for key, r in sorted(visible.items(), key=lambda kv: -sum(a for a, _ in kv[1]))[:12]:
        P = np.array([p for _, p in r])
        P = np.c_[P[:, 0], P[:, 2], -P[:, 1]]
        print(f'[coplanar] {sum(a for a, _ in r):8.1f} mm2 {key}  x {P[:, 0].min():.3f}..{P[:, 0].max():.3f}'
              f' y {P[:, 1].min():.3f}..{P[:, 1].max():.3f} z {P[:, 2].min():.3f}..{P[:, 2].max():.3f}')


main()
