"""The two occlusion channels of one piece, baked as the build bakes them, each seen alone as an emission
(docs/pipeline-das-armaduras.md, 6 and 8.4). Dark teeth round a relief or a smudge beside a rim in the
site come from one channel: this shows which, and whether `bake.wash` cures it. Found this way: the
teeth that remained round the reliefs were in the far channel, which was not softened then, and those
along the bow's grooves came from softening the near one across the grooves' walls.

    blender -b --factory-startup --python-exit-code 1 -P tools/blender/qa_occlusion.py -- \\
        --piece arco --views curva:90:0:0,0.3,0.04:0.2 [--detail 0.5] [--out tmp/occlusion/coxal]

Views are name:azimuth:elevation:x,y,z:size in the piece's own space (site axes, metres; azimuth 0
looks at the front, 90 at the piece's left); `auto` for x,y,z frames the piece's middle, for size the
whole piece. The extent printed first helps to aim at a part of it. Per view it writes <out>-<name>.png: four panels side
by side, near and far as baked (after fill_buried) and near and far after wash, which is what the
GLB carries, squared as the site's shader squares them. Background only: it resets the scene.
"""
import argparse
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_sagittarius as build  # noqa: E402
from armorkit import bake, blend, kit  # noqa: E402

CHANNELS = ('near_baked', 'far_baked', 'near', 'far')


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--piece', required=True)
    ap.add_argument('--views', required=True, help='one or more name:az:el:x,y,z:size, separated by spaces', nargs='+')
    ap.add_argument('--detail', type=float, default=0.5)
    ap.add_argument('--out', default=None)
    ap.add_argument('--pixels', type=int, default=620)
    args = ap.parse_args(argv)
    if not bpy.app.background:
        sys.exit('qa_occlusion.py resets the scene: run it with blender -b, never in an open file')
    out = os.path.abspath(args.out or os.path.join('tmp', 'occlusion', args.piece))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    kit.DETAIL = args.detail
    blend.reset()
    root = build.PIECES[args.piece]()
    objs = [o for o in [root] + list(root.children_recursive) if o.type == 'MESH' and len(o.data.vertices)]
    kept, read = {}, bake._read

    def keep(me, name):
        v = read(me, name)
        kept[(me.name, name)] = v[:, 0].copy()
        return v
    bake._read = keep
    try:
        bake.bake_groups(bake.groups_for([root], build.TOGETHER))
    finally:
        bake._read = read
    for o in objs:
        me = o.data
        near, far = kept[(me.name, '_near')], kept[(me.name, '_far')]
        values = dict(zip(CHANNELS, (*bake.fill_buried(me, near, far), *bake.wash(me, near, far))))
        for name, v in values.items():
            a = me.color_attributes.new('qa_' + name, 'FLOAT_COLOR', 'POINT')
            c = np.ones((len(v), 4), np.float32)
            c[:, :3] = np.clip(v, 0, 1)[:, None] ** 2
            a.data.foreach_set('color', c.ravel())

    scn = bpy.context.scene
    engines = [i.identifier for i in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
    scn.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in engines else 'BLENDER_EEVEE_NEXT'
    scn.render.resolution_x = scn.render.resolution_y = args.pixels
    scn.view_settings.view_transform = 'Raw'
    mat = bpy.data.materials.new('qa_channel')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    attr, emit, output = (nt.nodes.new(t) for t in ('ShaderNodeAttribute', 'ShaderNodeEmission', 'ShaderNodeOutputMaterial'))
    nt.links.new(attr.outputs['Color'], emit.inputs['Color'])
    nt.links.new(emit.outputs[0], output.inputs[0])
    for o in objs:
        for i in range(len(o.data.materials)):
            o.data.materials[i] = mat
    cam = bpy.data.objects.new('qa_cam', bpy.data.cameras.new('qa_cam'))
    scn.collection.objects.link(cam)
    scn.camera, cam.data.type = cam, 'ORTHO'
    site = lambda p: Vector((p[0], -p[2], p[1]))
    corners = np.array([[*(o.matrix_world @ Vector(c))] for o in objs for c in o.bound_box])
    lo, hi = corners.min(0), corners.max(0)
    print(f'[occlusion] {args.piece} spans x {lo[0]:.3f}..{hi[0]:.3f} y {lo[2]:.3f}..{hi[2]:.3f} z {-hi[1]:.3f}..{-lo[1]:.3f} (site axes)')
    for view in args.views:
        name, az, el, at, size = view.split(':')
        az, el = math.radians(float(az)), math.radians(float(el))
        d = site((math.sin(az) * math.cos(el), math.sin(el), math.cos(az) * math.cos(el)))
        cam.location = (Vector((lo + hi) / 2) if at == 'auto' else site([float(v) for v in at.split(',')])) + d * 2
        cam.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
        cam.data.ortho_scale = float(max(hi - lo)) * 1.1 if size == 'auto' else float(size)
        panels = []
        for channel in CHANNELS:
            attr.attribute_name = 'qa_' + channel
            scn.render.filepath = f'{out}-{name}-{channel}.png'
            bpy.ops.render.render(write_still=True)
            img = bpy.data.images.load(scn.render.filepath)
            px = np.empty(args.pixels * args.pixels * 4, np.float32)
            img.pixels.foreach_get(px)
            panels.append(px.reshape(args.pixels, args.pixels, 4))
            bpy.data.images.remove(img)
            os.remove(scn.render.filepath)
        sheet = np.concatenate(panels, axis=1)
        img = bpy.data.images.new('qa_sheet', sheet.shape[1], sheet.shape[0], alpha=False)
        img.pixels.foreach_set(sheet.ravel())
        img.filepath_raw, img.file_format = f'{out}-{name}.png', 'PNG'
        img.save()
        print(f'[occlusion] {out}-{name}.png: ' + ', '.join(CHANNELS))


main()
