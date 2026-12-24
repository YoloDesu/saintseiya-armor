"""Which part every pixel of a view shows, as a picture with one flat colour per part. It answers what a
render cannot: whether the sliver between two plates is the feather behind, the arm's dark core or a
gap (docs/pipeline-das-armaduras.md, 8.4). Found this way: the secondaries showing over the top of the
coverts at the wing's roots.

    node tools/qa/export-poses.mjs tmp/poses.json
    blender -b --factory-startup --python-exit-code 1 -P tools/blender/qa_partmap.py -- \\
        --form worn --view 180:5:0.21,1.42,-0.2:0.46 --out tmp/partmap/asa.png [--rebuild asa] [--split asa_braco]

--view is azimuth:elevation:x,y,z:size, the same framing as live.shots(): an orthographic camera
`size` metres wide looking at the point x,y,z (site axes, metres) from the azimuth (0 = front of the
cloth, 90 = its left, 180 = its back) and elevation in degrees. --split colours each connected
casting of the named objects apart (the wing's arm carries the coverts). The legend, printed, gives
each part's colour, share of the frame and the pixel at its middle. Background only: it empties the
scene it starts with.
"""
import argparse
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import live  # noqa: E402
from armorkit import kit  # noqa: E402


def castings(ob):
    """Connected component of every face of a mesh object."""
    me = ob.data
    par = np.arange(len(me.vertices))
    E = np.empty(2 * len(me.edges), int)
    me.edges.foreach_get('vertices', E)
    E = E.reshape(-1, 2)
    while True:
        lo = np.minimum(par[E[:, 0]], par[E[:, 1]])
        new = par.copy()
        np.minimum.at(new, E[:, 0], lo)
        np.minimum.at(new, E[:, 1], lo)
        new = new[new]
        if (new == par).all():
            break
        par = new
    rank = {r: i for i, r in enumerate(np.unique(par))}
    return [rank[par[p.vertices[0]]] for p in me.polygons]


def save_png(rgb, path, scale=2):
    rgb = rgb.repeat(scale, 0).repeat(scale, 1)
    h, w, _ = rgb.shape
    img = bpy.data.images.new('partmap', w, h, alpha=False)
    px = np.ones((h, w, 4), np.float32)
    px[:, :, :3] = rgb[::-1] / 255.0
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--form', choices=('object', 'worn'), default='worn')
    ap.add_argument('--view', required=True, help='azimuth:elevation:x,y,z:size')
    ap.add_argument('--out', required=True)
    ap.add_argument('--rebuild', default='')
    ap.add_argument('--split', default='asa_braco')
    ap.add_argument('--detail', type=float, default=1.0)
    ap.add_argument('--pixels', type=int, default=380)
    ap.add_argument('--glb', default=os.path.join(ROOT, 'public/models/sagittarius-classic-lite.glb'))
    ap.add_argument('--poses', default=os.path.join(ROOT, 'tmp/poses.json'))
    args = ap.parse_args(argv)
    if not bpy.app.background:
        sys.exit('qa_partmap.py empties the scene: run it with blender -b, never in an open file')
    kit.DETAIL = args.detail
    scn = bpy.context.scene
    for ob in list(scn.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    scn['live'], live.SCENE['name'] = True, scn.name
    live.assemble(args.poses, args.glb, form=args.form, rebuild=[p for p in args.rebuild.split(',') if p])
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()

    az, el, at, size = args.view.split(':')
    a, e, size = math.radians(float(az)), math.radians(float(el)), float(size)
    x, y, z = map(float, at.split(','))
    d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    q = (-d).to_track_quat('-Z', 'Y')
    right, up = q @ Vector((1, 0, 0)), q @ Vector((0, 1, 0))
    N = args.pixels
    eye = Vector((x, -z, y)) + d * 4
    split = [s for s in args.split.split(',') if s]
    ids, shells, img = {}, {}, np.zeros((N, N), int)
    for j in range(N):
        for i in range(N):
            o = eye + right * ((i + 0.5) / N - 0.5) * size + up * (0.5 - (j + 0.5) / N) * size
            hit, _, _, face, ob, _ = scn.ray_cast(dg, o, -d)
            if hit:
                name = ob.name.split(':', 1)[-1]
                k = 0
                if any(s in name for s in split):
                    if ob.name not in shells:
                        shells[ob.name] = castings(ob)
                    k = shells[ob.name][face]
                img[j, i] = ids.setdefault(f'{name}#{k}' if k or any(s in name for s in split) else name, len(ids) + 1)
    rng = np.random.default_rng(5)
    pal = np.vstack([[30, 30, 30], rng.integers(60, 255, (len(ids), 3))]).astype(np.uint8)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    save_png(pal[img], os.path.abspath(args.out))
    for name, v in sorted(ids.items(), key=lambda kv: -(img == kv[1]).sum()):
        where = np.argwhere(img == v)
        mid = where[len(where) // 2] * 2
        print(f'[partmap] #{pal[v][0]:02x}{pal[v][1]:02x}{pal[v][2]:02x} {100 * len(where) / N / N:5.1f}%  '
              f'at ({mid[1]}, {mid[0]})  {name}')
    print(f'[partmap] {args.out}: {len(ids)} parts')


main()
