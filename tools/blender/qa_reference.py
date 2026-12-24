"""Compare a cloth against a rigged reference model (docs/pipeline-das-armaduras.md, 8.4).

The reference models are game characters in Armaduras_Classicas/ (one GLB per Gold Saint, kept only on
the machine, out of git). They share one rig: the arms stand out in a T and the legs open about 30
degrees. `bake` poses that rig like the wearer of our worn form (the joints B of the cloth's model in
the site), scales it to those joints, puts the soles on the floor and saves the deformed meshes as
plain static meshes in a .blend, without the rig or the textures:

    blender -b --factory-startup -P tools/blender/qa_reference.py -- bake \\
        Armaduras_Classicas/09_Sagitario_Aiolos.glb tmp/ref/sagitario.blend [--joints joints.json]

--joints overrides the wearer's joints (site axes, metres, the left side: shoulder, elbow, wrist, hand,
hip, knee, ankle); the default is Sagittarius' B. The cloth meshes go to the collection ref_cloth and
the character's own body (face, hair, arms, legs) to ref_body, each mesh under its game name
(CLOTH_helmet, CLOTH_body2...).

`load` brings those meshes into the live scene and `diff` renders the silhouettes of a collection of
ours against them, from the same orthographic cameras: gold where only ours is, blue where only the
reference is, grey where both are. `unload` removes everything load brought.

    import qa_reference as qr
    qr.load(r'C:/dev/saintseiya-armor/tmp/ref/sagitario.blend')
    qr.diff(['frente:0:0:0,1.76,0:0.62'], r'C:/.../out/elmo', ours='v1', ref=['CLOTH_helmet'])
    qr.unload()

The views are those of live.shots ('name:azimuth:elevation:x,y,z:size', site axes). Each writes
<out>-<name>.png: ours | the diff | the reference, side by side. Run diff in the live scene (it never
touches the user's scenes) or in a headless Blender.
"""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

# Sagittarius' wearer at rest (B in src/app/cloths/sagittarius/model/sagittarius.model.ts), left side.
JOINTS = {
    'shoulder': (0.1764, 1.593, 0), 'elbow': (0.275, 1.292, 0), 'wrist': (0.33, 1.04, 0.035),
    'hand': (0.352, 0.865, 0.055), 'hip': (0.095, 1.091, 0), 'knee': (0.085, 0.624, -0.019),
    'ankle': (0.0825, 0.0845, -0.024), 'head': (0, 1.778, 0),
}
# rig bone, the bone whose head ends its segment, and the wearer's segment it is turned onto
CHAINS = [
    ('Leg1', 'Leg2', 'hip', 'knee'), ('Leg2', 'Foot', 'knee', 'ankle'),
    ('Arm1', 'Arm2', 'shoulder', 'elbow'), ('Arm2', 'handXR', 'elbow', 'wrist'),
    ('handXR', 'Middle1', 'wrist', 'hand'),
]
# the joints written next to the baked meshes (<out>.joints.json), by the rig's bone whose head is there
POSED = {
    'waist': 'Waist', 'stomach': 'Stomach', 'chest': 'Chest', 'neck': 'Neck', 'head': 'Head',
    'clavicle': 'LClavicle', 'shoulder': 'LArm1', 'elbow': 'LArm2', 'wrist': 'LhandXR', 'hand': 'LMiddle1',
    'fingertip': 'LMiddle3', 'thumb': 'LThumb1', 'hip': 'LLeg1', 'knee': 'LLeg2', 'ankle': 'LFoot', 'toe': 'LToe',
    'heel': 'Heel', 'tiptoe': 'Tiptoe',
}
BODY = ('FACE_normal', 'PARTS_face', 'PARTS_hair', 'SHARE_body', 'SHARE_leg', 'SHARE_finger', 'Arm')
COLORS = {'ours': (0.80, 0.58, 0.24), 'ref': (0.35, 0.55, 0.85)}
LOADED = {'objects': [], 'meshes': [], 'materials': [], 'collections': []}


def _site_to_blender(v):
    return Vector((v[0], -v[2], v[1]))


def _aim(arm, bone, child, target):
    """Turns `bone` about its head so the segment to `child`'s head points along `target` (Blender axes)."""
    pb = arm.pose.bones
    bpy.context.view_layer.update()
    mw = arm.matrix_world
    head, end = mw @ pb[bone].head, mw @ pb[child].head
    turn = (end - head).rotation_difference(target.normalized()).to_matrix()
    local = (mw.inverted().to_3x3() @ turn @ mw.to_3x3()).to_4x4()
    h = mw.inverted() @ head
    pb[bone].matrix = Matrix.Translation(h) @ local @ Matrix.Translation(-h) @ pb[bone].matrix
    bpy.context.view_layer.update()


def bake(glb, out, joints=None):
    """Poses, scales and grounds the reference character and saves its meshes, static, in `out`."""
    joints = {**JOINTS, **(joints or {})}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=glb)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    seg = lambda a, b: _site_to_blender(np.subtract(joints[b], joints[a]))
    for side, k in (('L', 1), ('R', -1)):
        for bone, child, a, b in CHAINS:
            d = seg(a, b)
            _aim(arm, side + bone, side + child, Vector((d.x * k, d.y, d.z)))
    pb, mw = arm.pose.bones, arm.matrix_world
    height = lambda b: (mw @ pb[b].head).z
    meshes = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent is arm]
    dg = bpy.context.evaluated_depsgraph_get()
    # the boots: CLOTH_foots, or the whole leg where the game model has no separate boot (Virgo)
    names = [o.name.removeprefix('Mesh_') for o in meshes]
    boots = 'CLOTH_foots' if any(n.startswith('CLOTH_foots') for n in names) else 'CLOTH_legs'
    sole = min(min((o.matrix_world @ v.co).z for v in o.evaluated_get(dg).to_mesh().vertices)
               for o in meshes if o.name.removeprefix('Mesh_').startswith(boots))
    scale = float(np.mean([joints['shoulder'][1] / (height('LArm1') - sole),
                           joints['hip'][1] / (height('LLeg1') - sole),
                           joints['knee'][1] / (height('LLeg2') - sole)]))
    to_floor = Matrix.Translation((0, 0, -sole * scale)) @ Matrix.Scale(scale, 4)
    print(f'[qa_reference] scale {scale:.4f}, soles at {sole:.4f} m before scaling')
    # where the posed and grounded rig's joints are (site axes, left side): a cloth built on the game
    # model's own proportions (Virgo) takes its wearer from here
    posed = {}
    for key, bone in POSED.items():
        if bone in pb:
            w = to_floor @ mw @ pb[bone].head
            posed[key] = [round(w.x, 4), round(w.z, 4), round(-w.y, 4)]
    with open(out[:-6] + '.joints.json' if out.endswith('.blend') else out + '.joints.json', 'w', encoding='utf-8') as fh:
        json.dump(posed, fh, indent=1)
    cloth = bpy.data.collections.new('ref_cloth')
    body = bpy.data.collections.new('ref_body')
    dg = bpy.context.evaluated_depsgraph_get()
    baked = []
    for o in meshes:
        name = o.name.removeprefix('Mesh_')
        if not (name.startswith('CLOTH_') or name.startswith('modelOPT') or name in BODY):
            continue
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
        me.transform(to_floor @ o.matrix_world)
        me.materials.clear()
        ob = bpy.data.objects.new(name, me)
        (body if name in BODY else cloth).objects.link(ob)
        baked.append(ob)
    keep = set(baked) | {o.data for o in baked}
    for o in list(bpy.data.objects):
        if o not in keep:
            bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.context.scene.collection.children):
        bpy.context.scene.collection.children.unlink(c)
    for c in (cloth, body):
        bpy.context.scene.collection.children.link(c)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
    print(f'[qa_reference] {len(baked)} meshes -> {out}')


def load(path, into='ref'):
    """Appends the baked meshes into the current live scene, in collection `into` (one flat blue)."""
    scn = bpy.context.scene
    if not scn.get('live'):
        raise RuntimeError("call live.scene('wip') first: the reference is never loaded into the user's scenes")
    unload()
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = list(src.objects)
    c = bpy.data.collections.new(into)
    scn.collection.children.link(c)
    mat = bpy.data.materials.new('live_reference')
    mat.diffuse_color = (*COLORS['ref'], 1)
    for ob in dst.objects:
        c.objects.link(ob)
        ob.data.materials.append(mat)
        LOADED['objects'].append(ob)
        LOADED['meshes'].append(ob.data)
    LOADED['materials'].append(mat)
    LOADED['collections'].append(c)
    return c


def unload():
    for ob in LOADED['objects']:
        if ob.name in bpy.data.objects:
            bpy.data.objects.remove(ob, do_unlink=True)
    for kind in ('meshes', 'materials', 'collections'):
        store = getattr(bpy.data, kind)
        for d in LOADED[kind]:
            try:
                if d.name in store:
                    store.remove(d)
            except ReferenceError:
                pass
    for k in LOADED:
        LOADED[k] = []


def diff(views, out, ours='v1', ref=(), refc='ref', pixels=700):
    """Silhouettes of collection `ours` against the reference meshes named in `ref` (all of `refc` if
    empty), one orthographic camera per view. Writes <out>-<name>.png (ours | diff | reference) and
    returns the share of each view's union that only one side covers, (only ours, only reference)."""
    scn = bpy.context.scene
    r, sh = scn.render, scn.display.shading
    layers = {lc.name: lc for lc in scn.view_layers[0].layer_collection.children}
    kept = (r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath, r.film_transparent,
            scn.camera, sh.light, sh.color_type, tuple(sh.single_color), sh.show_cavity, sh.show_shadows,
            {n: lc.exclude for n, lc in layers.items()})
    hidden = {}
    if ref:
        for ob in bpy.data.collections[refc].objects:
            hidden[ob] = ob.hide_render
            ob.hide_render = ob.name.split('.')[0] not in ref
    cam = bpy.data.objects.get('live_cam') or bpy.data.objects.new('live_cam', bpy.data.cameras.new('live_cam'))
    if cam.name not in scn.collection.objects:
        scn.collection.objects.link(cam)
    cam.data.type, cam.data.clip_end, scn.camera = 'ORTHO', 50.0, cam
    r.engine, r.film_transparent = 'BLENDER_WORKBENCH', True
    r.resolution_x = r.resolution_y = pixels
    r.resolution_percentage = 100
    sh.light, sh.color_type, sh.show_cavity, sh.show_shadows = 'STUDIO', 'SINGLE', True, False
    sh.cavity_type = 'BOTH'
    scores = {}

    def shot(view, which):
        name, az, el, at, size = view.split(':')
        a, e = math.radians(float(az)), math.radians(float(el))
        x, y, z = map(float, at.split(','))
        d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
        cam.location = Vector((x, -z, y)) + d * 10
        cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
        cam.data.ortho_scale = float(size)
        for n, lc in layers.items():
            lc.exclude = n != (ours if which == 'ours' else refc)
        sh.single_color = COLORS[which]
        r.filepath = f'{out}-{name}-{which}.png'
        bpy.ops.render.render(write_still=True, scene=scn.name)
        img = bpy.data.images.load(r.filepath, check_existing=False)
        px = np.array(img.pixels[:], dtype=np.float32).reshape(img.size[1], img.size[0], 4)
        bpy.data.images.remove(img)
        return px

    try:
        for view in views:
            name = view.split(':')[0]
            a, b = shot(view, 'ours'), shot(view, 'ref')
            ma, mb = a[..., 3] > 0.5, b[..., 3] > 0.5
            mid = np.zeros_like(a)
            mid[..., :3], mid[..., 3] = 0.08, 1
            mid[ma & ~mb, :3] = (0.95, 0.62, 0.15)
            mid[mb & ~ma, :3] = (0.25, 0.5, 1.0)
            both = ma & mb
            mid[both, :3] = 0.45 * a[both, :3] + 0.25
            bg = np.array([0.08, 0.08, 0.08, 1], np.float32)
            sheet = np.concatenate([np.where(ma[..., None], a, bg), mid, np.where(mb[..., None], b, bg)], axis=1)
            sheet[..., 3] = 1
            img = bpy.data.images.new('qa_reference', sheet.shape[1], sheet.shape[0], alpha=True)
            img.pixels = sheet.ravel()
            img.filepath_raw, img.file_format = f'{out}-{name}.png', 'PNG'
            img.save()
            bpy.data.images.remove(img)
            union = max(int((ma | mb).sum()), 1)
            scores[name] = (round(float((ma & ~mb).sum()) / union, 3), round(float((mb & ~ma).sum()) / union, 3))
    finally:
        (r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath, r.film_transparent,
         scn.camera, sh.light, sh.color_type, color, sh.show_cavity, sh.show_shadows, excluded) = kept
        sh.single_color = color
        for n, lc in layers.items():
            lc.exclude = excluded[n]
        for ob, h in hidden.items():
            ob.hide_render = h
    print('[qa_reference]', scores)
    return scores


if __name__ == '__main__' and '--' in sys.argv:
    argv = sys.argv[sys.argv.index('--') + 1:]
    if argv[:1] == ['bake']:
        extra = None
        if '--joints' in argv:
            with open(argv[argv.index('--joints') + 1], encoding='utf-8') as f:
                extra = json.load(f)
        bake(argv[1], argv[2], extra)
