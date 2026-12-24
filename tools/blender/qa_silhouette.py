"""Scores a form of ours against the reference game model by silhouette (docs/pipeline-das-armaduras.md, 8.4).

Background only (it empties the scene it starts with). Our worn form is assembled from a GLB and the poses
of tools/qa/export-poses.mjs; the game character is posed on the wearer's joints (qa_reference.JOINTS, or
--joints), scaled to them and grounded. Each group of a --spec file renders our pieces and the reference
meshes from the same orthographic views and writes <out>-<group>_<view>-cmp.png (ours | the diff | the
reference: gold only ours, blue only the reference, grey both) and, with --scores, a JSON of each view's
IoU (area both cover over area either covers) and the shares only one side covers.

    node tools/qa/export-poses.mjs tmp/poses.json
    blender -b --factory-startup --python-exit-code 1 -P tools/blender/qa_silhouette.py -- tmp/sil/v1 \
        --spec tools/blender/sagittarius/silhouette.json --scores tmp/sil/v1.json [--rebuild bracelete,manopla]

A spec is a list of {"name", "ours": "piece,piece" (empty: all but the bow and arrow), "ref": "Mesh,Mesh"
(empty: every CLOTH_* mesh), "views": ["name:azimuth:elevation:x,y,z:size", ...]} in site axes.
"""
import argparse
import json
import math
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import bpy, numpy as np
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index('--') + 1:]
ap = argparse.ArgumentParser()
ap.add_argument('out')
ap.add_argument('--scale', type=float, default=0)
ap.add_argument('--views', nargs='+', default=['front:0:0:0,1,0:2.3', 'back:180:0:0,1,0:2.3', 'left:90:0:0,1,0:2.3'])
ap.add_argument('--parts', default='')      # our parts to keep (default: all but bow/arrow)
ap.add_argument('--refparts', default='')   # reference meshes to keep (default: all CLOTH + OPT)
ap.add_argument('--rebuild', default='')
ap.add_argument('--glb', default=os.path.join(ROOT, 'public/models/sagittarius-classic-lite.glb'))
ap.add_argument('--ref', default=os.path.join(ROOT, 'Armaduras_Classicas/09_Sagitario_Aiolos.glb'))
ap.add_argument('--pixels', type=int, default=900)
ap.add_argument('--form', default='worn')
ap.add_argument('--spec', default='')
ap.add_argument('--poses', default=os.path.join(ROOT, 'tmp/poses.json'))
ap.add_argument('--joints', default='')
ap.add_argument('--scores', default='')
args = ap.parse_args(argv)

bpy.ops.wm.read_factory_settings(use_empty=True)
import live
scn = bpy.context.scene
scn['live'] = True
live.SCENE['name'] = scn.name
placed = live.assemble(args.poses, args.glb, form=args.form, into='ours',
                       rebuild=[p for p in args.rebuild.split(',') if p])
keep = set(p for p in args.parts.split(',') if p)
for part, root in placed.items():
    show = (part in keep) if keep else part not in ('arco', 'flecha')
    for ob in [root] + list(root.children_recursive):
        ob.hide_render = not show
for ob in bpy.data.collections['ours'].objects:
    if ob.name.endswith(':corda'):
        ob.hide_render = bool(keep) and 'arco' not in keep or not keep

# ---- reference
ref = bpy.data.collections.new('ref'); scn.collection.children.link(ref)
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=args.ref)
new = [o for o in bpy.data.objects if o not in before]
for o in new:
    for c in list(o.users_collection):
        c.objects.unlink(o)
    ref.objects.link(o)
arm = next(o for o in new if o.type == 'ARMATURE')
rkeep = set(p for p in args.refparts.split(',') if p)
for o in new:
    if o.type == 'MESH':
        n = o.name.removeprefix('Mesh_')
        o.hide_render = not ((n in rkeep) if rkeep else (n.startswith('CLOTH') or n == 'modelOPT_00'))
        if o.name == 'Icosphere':
            o.hide_render = True

def site2b(v):
    return Vector((v[0], -v[2], v[1]))

pb = arm.pose.bones
def head(name):
    return arm.matrix_world @ pb[name].head

def aim(name, child, target):
    """Turns bone `name` about its head so its segment to `child`'s head points along `target` (blender)."""
    bpy.context.view_layer.update()
    h, c = head(name), head(child)
    R = (c - h).rotation_difference(Vector(target).normalized()).to_matrix().to_4x4()
    mw = arm.matrix_world
    hl = mw.inverted() @ h
    Rl = (mw.inverted().to_3x3() @ R.to_3x3() @ mw.to_3x3()).to_4x4()
    pb[name].matrix = Matrix.Translation(hl) @ Rl @ Matrix.Translation(-hl) @ pb[name].matrix
    bpy.context.view_layer.update()

from qa_reference import JOINTS
B = dict(JOINTS)
if args.joints:
    B.update(json.loads(args.joints))
def d(a, b):
    return site2b(np.subtract(B[b], B[a]))
for s, k in (('L', 1), ('R', -1)):
    m = lambda v: Vector((v.x * k, v.y, v.z))
    aim(f'{s}Leg1', f'{s}Leg2', m(d('hip', 'knee')))
    aim(f'{s}Leg2', f'{s}Foot', m(d('knee', 'ankle')))
    aim(f'{s}Arm1', f'{s}Arm2', m(d('shoulder', 'elbow')))
    aim(f'{s}Arm2', f'{s}hand' + 'XR', m(d('elbow', 'wrist')))
    aim(f'{s}handXR', f'{s}Middle1', m(d('wrist', 'hand')))
bpy.context.view_layer.update()

dg = bpy.context.evaluated_depsgraph_get()
def lowest():
    lo = 9
    for o in new:
        if o.type == 'MESH' and o.name.startswith('Mesh_CLOTH_foots'):
            ev = o.evaluated_get(dg); me = ev.to_mesh()
            lo = min(lo, min((o.matrix_world @ v.co).z for v in me.vertices)); ev.to_mesh_clear()
    return lo
lm = {n: head(n) for n in ('Waist', 'Chest', 'Neck', 'Head', 'LArm1', 'LArm2', 'LhandXR', 'LLeg1', 'LLeg2', 'LFoot')}
sole = lowest()
print('REF landmarks (site y, above sole):', {n: (round(v.x, 3), round(v.z - sole, 3)) for n, v in lm.items()})
s = args.scale
if not s:
    s = np.mean([B['shoulder'][1] / (lm['LArm1'].z - sole), B['hip'][1] / (lm['LLeg1'].z - sole), B['knee'][1] / (lm['LLeg2'].z - sole)])
print('REF scale', round(s, 4))
arm.matrix_world = Matrix.Translation((0, 0, -sole * s)) @ Matrix.Scale(s, 4) @ arm.matrix_world
bpy.context.view_layer.update()
lm2 = {n: head(n) for n in lm}
print('REF scaled landmarks (site x,y,z):', {n: (round(v.x, 3), round(v.z, 3), round(-v.y, 3)) for n, v in lm2.items()})
print('OURS B:', B)

# ---- renders: masks of each set
r = scn.render
r.engine = 'BLENDER_WORKBENCH'
r.resolution_x = r.resolution_y = args.pixels
r.film_transparent = True
r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'
sh = scn.display.shading
sh.light, sh.color_type = 'STUDIO', 'SINGLE'
sh.show_cavity = True; sh.cavity_type = 'BOTH'; sh.show_shadows = False
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
scn.collection.objects.link(cam); scn.camera = cam
cam.data.type = 'ORTHO'; cam.data.clip_end = 50
layers = {lc.name: lc for lc in scn.view_layers[0].layer_collection.children}

def render(view, which, color):
    name, az, el, at, size = view.split(':')
    a, e = math.radians(float(az)), math.radians(float(el))
    x, y, z = map(float, at.split(','))
    dd = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.location = Vector((x, -z, y)) + dd * 10
    cam.rotation_euler = (-dd).to_track_quat('-Z', 'Y').to_euler()
    cam.data.ortho_scale = float(size)
    for n, lc in layers.items():
        lc.exclude = n != which
    sh.single_color = color
    path = f'{args.out}-{name}-{which}.png'
    r.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path, check_existing=False)
    px = np.array(img.pixels[:], dtype=np.float32).reshape(img.size[1], img.size[0], 4)
    bpy.data.images.remove(img)
    return px


groups = json.load(open(args.spec)) if args.spec else [{'name': 'all', 'ours': args.parts, 'ref': args.refparts, 'views': args.views}]
def apply(ours, refp):
    keep = set(p for p in ours.split(',') if p)
    for part, root in placed.items():
        show = (part in keep) if keep else part not in ('arco', 'flecha')
        for ob in [root] + list(root.children_recursive):
            ob.hide_render = not show
    for ob in bpy.data.collections['ours'].objects:
        if ob.name.endswith(':corda'):
            ob.hide_render = 'arco' not in keep
    rk = set(p for p in refp.split(',') if p)
    for o in new:
        if o.type == 'MESH':
            n = o.name.removeprefix('Mesh_')
            o.hide_render = o.name == 'Icosphere' or not ((n in rk) if rk else (n.startswith('CLOTH') or n == 'modelOPT_00'))
SC = {}
for g in groups:
    apply(g['ours'], g['ref'])
    for view in g['views']:
        vname = g['name'] + '_' + view.split(':')[0]
        view = vname + ':' + view.split(':', 1)[1]
        a = render(view, 'ours', (0.80, 0.58, 0.24))
        b = render(view, 'ref', (0.35, 0.55, 0.85))
        ma, mb = a[..., 3] > 0.5, b[..., 3] > 0.5
        out = np.zeros_like(a); out[..., 3] = 1; out[..., :3] = 0.08
        out[ma & ~mb, :3] = (0.95, 0.62, 0.15)
        out[mb & ~ma, :3] = (0.25, 0.5, 1.0)
        both = ma & mb
        uni = (ma | mb).sum()
        SC[vname] = dict(iou=float(both.sum() / uni), ours_only=float((ma & ~mb).sum() / uni), ref_only=float((mb & ~ma).sum() / uni))
        out[both, :3] = 0.45 * a[both, :3] + 0.25
        # side-by-side: ours | diff | ref
        sbs = np.concatenate([np.where(ma[..., None], a, [0.08, 0.08, 0.08, 1]), out, np.where(mb[..., None], b, [0.08, 0.08, 0.08, 1])], axis=1)
        sbs[..., 3] = 1
        h, w = sbs.shape[:2]
        img = bpy.data.images.new('sbs', w, h, alpha=True)
        img.pixels = sbs.ravel()
        img.filepath_raw = f'{args.out}-{view.split(":")[0]}-cmp.png'; img.file_format = 'PNG'; img.save()
        bpy.data.images.remove(img)
        print('saved', f'{args.out}-{view.split(":")[0]}-cmp.png')

if args.scores:
    json.dump(SC, open(args.scores, 'w'), indent=1)
    print('scores ->', args.scores)
