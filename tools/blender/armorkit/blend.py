"""Blender side: objects, materials, glTF export and preview renders."""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from .kit import Geo, merge

SLOTS = ['gold', 'trim', 'pale', 'dark', 'gem']
PREVIEW_COLORS = {
    'gold': ((0.74, 0.37, 0.070, 1), 0.29),
    'trim': ((0.95, 0.58, 0.150, 1), 0.20),
    'pale': ((0.87, 0.65, 0.31, 1), 0.25),
    'dark': ((0.13, 0.062, 0.018, 1), 0.48),
    'gem': ((0.1, 0.35, 0.95, 1), 0.05),
}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(slot):
    m = bpy.data.materials.get(slot)
    if m:
        return m
    m = bpy.data.materials.new(slot)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get('Principled BSDF')
    col, rough = PREVIEW_COLORS[slot]
    bsdf.inputs['Base Color'].default_value = col
    bsdf.inputs['Metallic'].default_value = 0.0 if slot == 'gem' else 1.0
    bsdf.inputs['Roughness'].default_value = rough
    return m


def to_blender(V):
    """three.js (x, y-up, z-front) -> Blender (x, -z, y)."""
    return np.stack([V[:, 0], -V[:, 2], V[:, 1]], axis=1)


def make_object(name, geos, parent=None, sharp_deg=38.0):
    """One mesh object holding every geometry of a rigid part (one material slot per Geo.slot)."""
    by_slot = {}
    for g in geos if isinstance(geos, (list, tuple)) else [geos]:
        if len(g.V):
            by_slot.setdefault(g.slot, []).append(g)
    slots = [s for s in SLOTS if s in by_slot]
    V_all, F_all, mi = [], [], []
    off = 0
    for si, s in enumerate(slots):
        g = merge(by_slot[s], s)
        V_all.append(to_blender(g.V))
        for f in g.F:
            F_all.append([i + off for i in f])
            mi.append(si)
        off += len(g.V)
    me = bpy.data.meshes.new(name)
    if V_all:
        me.from_pydata(np.vstack(V_all).tolist(), [], F_all)
        me.polygons.foreach_set('material_index', mi)
    for s in slots:
        me.materials.append(material(s))
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    if hasattr(me, 'set_sharp_from_angle'):
        me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if parent:
        ob.parent = parent
    return ob


def empty(name, parent=None):
    ob = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(ob)
    if parent:
        ob.parent = parent
    return ob


def place(ob, M4):
    """Sets an object's local transform from a three.js-space 4x4 matrix."""
    C = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)  # three -> blender
    B = C @ np.asarray(M4) @ np.linalg.inv(C)
    ob.matrix_local = Matrix(B.tolist())


def count_tris(objs):
    n = 0
    for ob in objs:
        if ob.type == 'MESH':
            n += sum(len(p.vertices) - 2 for p in ob.data.polygons)
    return n


def export_glb(path, draco=True):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format='GLB',
        use_selection=False,
        export_apply=True,
        export_yup=True,
        export_texcoords=False,
        export_normals=True,
        export_materials='EXPORT',
        export_draco_mesh_compression_enable=draco,
        export_draco_mesh_compression_level=7,
        export_draco_position_quantization=14,
        export_draco_normal_quantization=10,
        export_extras=False,
    )


# ---------------------------------------------------------------- previews


def _studio():
    scn = bpy.context.scene
    for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
        try:
            scn.render.engine = eng
            break
        except TypeError:
            pass
    world = bpy.data.worlds.new('w')
    scn.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.05, 0.07, 0.12, 1)
    bg.inputs['Strength'].default_value = 0.6
    scn.view_settings.view_transform = 'AgX'
    scn.view_settings.exposure = 0.2
    scn.eevee.taa_render_samples = 48
    rigs = []
    for (loc, size, energy, col) in [
        ((2.5, -3.0, 3.5), 2.5, 900, (1, 0.95, 0.85)),
        ((-3.0, -1.5, 1.5), 3.0, 450, (0.75, 0.85, 1)),
        ((0.0, 3.5, 2.5), 3.0, 600, (1, 0.9, 0.75)),
        ((0.0, -1.0, -2.5), 4.0, 120, (0.9, 0.9, 1)),
    ]:
        ld = bpy.data.lights.new('l', 'AREA')
        ld.size = size
        ld.energy = energy
        ld.color = col
        lo = bpy.data.objects.new('l', ld)
        scn.collection.objects.link(lo)
        lo.location = loc
        d = Vector((0, 0, 0.8)) - lo.location
        lo.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        rigs.append(lo)
    # reflection cards so metal has something to mirror
    for (loc, rot, s, e) in [((0, -4, 1.5), (math.radians(90), 0, 0), 6, 1.2), ((4, 0, 2), (0, math.radians(90), 0), 4, 0.6), ((0, 0, 5), (0, 0, 0), 6, 1.0)]:
        bpy.ops.mesh.primitive_plane_add(size=s, location=loc, rotation=rot)
        card = bpy.context.active_object
        m = bpy.data.materials.new('card')
        m.use_nodes = True
        nt = m.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        out = nt.nodes.new('ShaderNodeOutputMaterial')
        em = nt.nodes.new('ShaderNodeEmission')
        em.inputs['Strength'].default_value = e
        nt.links.new(em.outputs[0], out.inputs[0])
        card.data.materials.append(m)
        card.visible_camera = False
        card.visible_shadow = False
        rigs.append(card)
    return rigs


def render_views(objs, out_prefix, views=((30, 12), (0, 5), (90, 5), (180, 10)), size=520):
    """Renders the given objects from several (azimuth, elevation) angles in degrees.
    Azimuth 0 looks at the front (three.js +z), 90 at the character's left side."""
    scn = bpy.context.scene
    rigs = _studio()
    pts = []
    for ob in objs:
        if ob.type == 'MESH':
            mw = ob.matrix_world
            pts.extend(mw @ Vector(c) for c in ob.bound_box)
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    center = (lo + hi) / 2
    radius = (hi - lo).length / 2
    cam_data = bpy.data.cameras.new('cam')
    cam_data.type = 'ORTHO'
    cam = bpy.data.objects.new('cam', cam_data)
    scn.collection.objects.link(cam)
    scn.camera = cam
    scn.render.resolution_x = size
    scn.render.resolution_y = size
    files = []
    for k, (az, el) in enumerate(views):
        a, e = math.radians(az), math.radians(el)
        # three azimuth 0 = front (+z three = -y blender)
        d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
        cam.location = center + d * (radius * 3 + 1)
        cam.rotation_euler = (center - cam.location).to_track_quat('-Z', 'Y').to_euler()
        inverse = cam.rotation_euler.to_matrix().transposed()
        projected = [inverse @ (p - center) for p in pts]
        x0, x1 = min(p.x for p in projected), max(p.x for p in projected)
        y0, y1 = min(p.y for p in projected), max(p.y for p in projected)
        cam.location += cam.rotation_euler.to_matrix() @ Vector(((x0 + x1) / 2, (y0 + y1) / 2, 0))
        cam_data.ortho_scale = max(x1 - x0, y1 - y0) * 1.16
        f = os.path.abspath(f'{out_prefix}-{k}.png')
        scn.render.filepath = f
        bpy.ops.render.render(write_still=True)
        files.append(f)
    for r in rigs:
        bpy.data.objects.remove(r, do_unlink=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    return files
