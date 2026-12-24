"""Where a node of an exported GLB has edges shared by more than two faces, and which castings meet there.
The stage-3 audit says how many such edges a node has; this says where they are and what touches
(docs/pipeline-das-armaduras.md, 8.4). Found this way: ribbon corners crowded into one Draco cell
(kit.CROWD).

    blender -b --factory-startup --python-exit-code 1 -P tools/blender/qa_nonmanifold.py -- \\
        public/models/sagittarius-classic.glb peitoral

Positions are welded as the decoder sees them (float32), so seams that only quantization closes count.
Background only: it empties the scene it starts with.
"""
import sys
from collections import defaultdict

import bpy
import numpy as np


def main():
    if not bpy.app.background:
        sys.exit('qa_nonmanifold.py empties the scene: run it with blender -b, never in an open file')
    path, node = sys.argv[sys.argv.index('--') + 1:][:2]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    ob = bpy.data.objects[node]
    me = ob.data
    me.calc_loop_triangles()
    V = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', V)
    V = V.reshape(-1, 3)
    T = np.empty(len(me.loop_triangles) * 3, int)
    me.loop_triangles.foreach_get('vertices', T)
    T = T.reshape(-1, 3)
    mat = np.array([t.material_index for t in me.loop_triangles])
    U, inv = np.unique(V.astype(np.float32), axis=0, return_inverse=True)
    W = inv.ravel()[T]
    ok = (W[:, 0] != W[:, 1]) & (W[:, 1] != W[:, 2]) & (W[:, 0] != W[:, 2])
    edges = defaultdict(list)
    for i in np.nonzero(ok)[0]:
        a, b, c = W[i]
        for p, q in ((a, b), (b, c), (c, a)):
            edges[(min(p, q), max(p, q))].append(i)
    bad = {k: v for k, v in edges.items() if len(v) > 2}
    print(f'[nonmanifold] {node}: {len(W)} triangles, {len(bad)} edges with more than 2 faces, '
          f'{sum(len(v) == 1 for v in edges.values())} open edges')
    adj = defaultdict(list)
    for v in edges.values():
        if len(v) == 2:
            adj[v[0]].append(v[1])
            adj[v[1]].append(v[0])

    def casting(t):
        seen, todo = {t}, [t]
        while todo:
            for y in adj[todo.pop()]:
                if y not in seen:
                    seen.add(y)
                    todo.append(y)
        return seen
    for (a, b), faces in list(bad.items())[:40]:
        p, q = U[a], U[b]
        print(f'[nonmanifold] edge {np.round(p, 5)} {np.round(q, 5)}, {np.linalg.norm(p - q) * 1000:.4f} mm')
        done = []
        for f in faces:
            if any(f in d for d in done):
                print(f'[nonmanifold]    face {f}: same casting as above')
                continue
            c = casting(f)
            done.append(c)
            P = U[W[list(c)].ravel()]
            print(f'[nonmanifold]    face {f}: {me.materials[mat[f]].name}, casting of {len(c)} triangles, '
                  f'box {np.round(P.min(0), 3)} {np.round(P.max(0), 3)}')


main()
