"""Live iteration on a piece in the user's open Blender, through the Blender MCP (its tool that runs
Python in Blender, execute_blender_code). See docs/pipeline-das-armaduras.md, 8.1.

The user's Blender holds their own file. These helpers never touch it:
- everything is built into a scene of its own (scene()), never the user's scenes;
- never call blend.reset() or build_sagittarius.main() there: reset() reloads factory settings and
  throws the user's whole file away;
- the pieces' material slots are pointed at private copies (live_gold, ...), so changing a finish
  (zebra) never changes the user's materials of the same name;
- never save the file.

    import sys; sys.path.insert(0, r'C:/dev/saintseiya-armor/tools/blender')
    import live
    live.reload()                         # after every edit of the generator code
    live.scene('wip')                     # creates or reuses the scene and shows it
    root = live.build('peitoral', premium=True, into='v1')
    live.report(root)                     # the qa_closeup.py measures
    live.zebra(True)                      # chrome in a striped world, then MCP look(shading='rendered')
    live.zebra(False)
    live.clear('v1')                      # removes what was built into that collection

Each execute_blender_code call starts with a fresh namespace: import live again in every call.
"""
import sys

import bpy

SCENE = {'name': None}
PREVIEW = {
    'gold': ((0.74, 0.37, 0.070, 1), 0.22), 'trim': ((0.95, 0.58, 0.150, 1), 0.18),
    'pale': ((0.87, 0.65, 0.31, 1), 0.22), 'dark': ((0.13, 0.062, 0.018, 1), 0.48),
    'gem': ((0.1, 0.35, 0.95, 1), 0.05), 'inner': ((0.13, 0.075, 0.025, 1), 0.48),
}


def reload():
    """Drops the generator's modules so the next import reads the edited files."""
    for name in [m for m in list(sys.modules)
                 if m.startswith(('armorkit', 'sagittarius')) or m in ('build_sagittarius', 'qa_closeup')]:
        del sys.modules[name]


def scene(name='wip'):
    """The scene the pieces are built into, shown in the user's window. It is marked as a live scene;
    an existing scene with objects and no mark belongs to the user and is refused."""
    scn = bpy.data.scenes.get(name)
    if scn is None:
        scn = bpy.data.scenes.new(name)
    elif not scn.get('live') and len(scn.objects):
        raise RuntimeError(f"scene '{name}' belongs to the user (it has objects and is not a live scene): pick another name")
    scn['live'] = True
    bpy.context.window_manager.windows[0].scene = scn
    SCENE['name'] = scn.name
    return scn


def _current():
    scn = bpy.context.scene
    if not scn.get('live') or scn.name != SCENE['name']:
        raise RuntimeError("call live.scene('wip') first: pieces are never built into the user's scenes")
    return scn


def _collection(name):
    scn = _current()
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in scn.collection.children:
        scn.collection.children.link(c)
    return c


def _material(slot):
    m = bpy.data.materials.get('live_' + slot)
    if m is None:
        m = bpy.data.materials.new('live_' + slot)
        m.use_nodes = True
        bsdf = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        col, rough = PREVIEW.get(slot, ((0.8, 0.8, 0.8, 1), 0.3))
        bsdf.inputs['Base Color'].default_value = col
        bsdf.inputs['Roughness'].default_value = rough
        bsdf.inputs['Metallic'].default_value = 0.0 if slot == 'gem' else 1.0
    return m


def clear(into):
    c = bpy.data.collections.get(into)
    if c is None:
        return
    for ob in list(c.objects):
        data = ob.data
        bpy.data.objects.remove(ob, do_unlink=True)
        if data is not None and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)


def build(piece, premium=None, into='v1'):
    """Builds one piece of PIECES into collection `into` (replacing what was there). premium:
    True/False forces the close-up finish on or off; None keeps the build's own choice."""
    import build_sagittarius
    from armorkit import kit
    _current()
    clear(into)
    original = kit.premium
    try:
        if premium is None:
            root = build_sagittarius.PIECES[piece]()
        else:
            # forced for the whole piece, also for one whose builder does not ask for it yet
            class forced(original):
                def __init__(self, on=True):
                    super().__init__(premium)
            kit.premium = forced
            with forced():
                root = build_sagittarius.PIECES[piece]()
    finally:
        kit.premium = original
    c = _collection(into)
    for ob in [root] + list(root.children_recursive):
        for other in list(ob.users_collection):
            other.objects.unlink(ob)
        c.objects.link(ob)
        if ob.type == 'MESH':
            for i, m in enumerate(ob.data.materials):
                if m is not None and not m.name.startswith('live_'):
                    ob.data.materials[i] = _material(m.name.split('.')[0])
    return root


def assemble(poses, glb, form='object', into='montagem', rebuild=()):
    """Assembles a whole form in the live scene as the site does: the pieces come from the exported
    `glb`, placed by the `poses` JSON of tools/qa/export-poses.mjs. Pieces named in `rebuild` are built
    from the current code instead, to try a change before the full build. Returns {part: object}."""
    import json

    import numpy as np
    import build_sagittarius
    from armorkit import blend
    from armorkit.kit import M, tube
    from sagittarius.limbs import ANKLE
    _current()
    clear(into)
    c = _collection(into)
    with open(poses, encoding='utf-8') as f:
        data = json.load(f)[form]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb)
    sources = [o for o in bpy.data.objects if o not in before]
    models = {o.name.split('.')[0]: o for o in sources if o.parent is None}
    for piece in rebuild:
        fresh = set(bpy.data.objects)
        models[piece] = build_sagittarius.PIECES[piece]()
        sources += [o for o in bpy.data.objects if o not in fresh]
    placed = {}
    for part, matrix in data['parts']:
        root = models[part.removesuffix('-d').removesuffix('-e')]
        copies = {o: o.copy() for o in [root] + list(root.children_recursive)}
        for source, ob in copies.items():
            name = source.name.split('.')[0]
            ob.name = f'{into}:{part}' if source is root else f'{into}:{part}:{name}'
            c.objects.link(ob)
            ob.parent = copies.get(source.parent)
            if name in data['wing']:
                blend.place(ob, np.array(data['wing'][name]).reshape(4, 4).T)
            elif name == 'ombreira_lames':
                blend.place(ob, np.array(data['lames'][part]).reshape(4, 4).T)
            elif name == 'perneira_sapata':
                blend.place(ob, M(ANKLE, (np.degrees(data['ankle'][part]), 0, 0)))
            elif name == 'dorsal_encaixes':
                ob.hide_viewport = ob.hide_render = form == 'object'
            if ob.type == 'MESH':
                for i, m in enumerate(ob.data.materials):
                    if m is not None and not m.name.startswith('live_'):
                        ob.data.materials[i] = _material(m.name.split('.')[0])
        blend.place(copies[root], np.array(matrix).reshape(4, 4).T)
        placed[part] = copies[root]
        if part == 'arco':
            cord = blend.make_object(f'{into}:corda', tube(data['string'], 0.0016, slot='pale'), parent=copies[root])
            for other in list(cord.users_collection):
                other.objects.unlink(cord)
            c.objects.link(cord)
            cord.data.materials[0] = _material('pale')
    for o in sources:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.update()
    return placed


def report(root):
    """Prints and returns the qa_closeup.py evaluated-geometry measures of a built piece."""
    from qa_closeup import diagnose, report as show
    d = diagnose([root] + list(root.children_recursive))
    show(root.name, d)
    return d


def audit(root, check_bvh=True, check_cross_object=False):
    """Runs the 2-stage (base + Depsgraph evaluated) armorkit.audit check on a live piece."""
    from armorkit import audit as ak_audit
    policy = ak_audit.AuditPolicy(
        check_bvh=check_bvh,
        check_self_isect=check_bvh,
        check_cross_object_isect=check_cross_object,
    )
    rep = ak_audit.audit_scene([root] + list(root.children_recursive), policy=policy)
    ak_audit.print_audit_report(rep, prefix=f'[live-audit:{root.name}]')
    return rep


def zebra(on=True):
    """Mirror chrome in a world of horizontal stripes (on) or the preview gold in a dark world (off),
    for the live scene only. With the MCP's look(shading='rendered') the stripes read the normals:
    a fold or a break in the reflection shows as a kink in the bands."""
    scn = _current()
    name = 'live_zebra' if on else 'live_studio'
    w = bpy.data.worlds.get(name)
    if w is None:
        w = bpy.data.worlds.new(name)
        w.use_nodes = True
        nt = w.node_tree
        bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
        if on:
            tc = nt.nodes.new('ShaderNodeTexCoord')
            wave = nt.nodes.new('ShaderNodeTexWave')
            wave.wave_type, wave.bands_direction = 'BANDS', 'Z'
            wave.inputs['Scale'].default_value = 2.2
            wave.inputs['Distortion'].default_value = 0.0
            ramp = nt.nodes.new('ShaderNodeValToRGB')
            ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.48, 0.52
            nt.links.new(tc.outputs['Generated'], wave.inputs['Vector'])
            nt.links.new(wave.outputs['Fac'], ramp.inputs['Fac'])
            nt.links.new(ramp.outputs['Color'], bg.inputs['Color'])
        else:
            bg.inputs['Color'].default_value = (0.05, 0.07, 0.12, 1)
            bg.inputs['Strength'].default_value = 0.6
    scn.world = w
    for slot, (col, rough) in PREVIEW.items():
        bsdf = next(n for n in _material(slot).node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        bsdf.inputs['Base Color'].default_value = (0.9, 0.9, 0.9, 1) if on else col
        bsdf.inputs['Roughness'].default_value = 0.02 if on else rough
        bsdf.inputs['Metallic'].default_value = 1.0 if on or slot != 'gem' else 0.0
