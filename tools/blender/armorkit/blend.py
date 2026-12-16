"""Blender side: objects, materials, glTF export and preview renders."""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from .kit import Geo, merge

SLOTS = ['gold', 'trim', 'pale', 'dark', 'gem', 'inner', 'marble', 'stone']
# slots that are not metal (stones and stone-like gems)
DIELECTRIC = {'gem', 'marble', 'stone'}
PREVIEW_COLORS = {
    'gold': ((0.74, 0.37, 0.070, 1), 0.29),
    'trim': ((0.95, 0.58, 0.150, 1), 0.20),
    'pale': ((0.87, 0.65, 0.31, 1), 0.25),
    'dark': ((0.13, 0.062, 0.018, 1), 0.48),
    'gem': ((0.1, 0.35, 0.95, 1), 0.05),
    'inner': ((0.13, 0.075, 0.025, 1), 0.48),
    'marble': ((0.78, 0.74, 0.68, 1), 0.3),
    'stone': ((0.03, 0.035, 0.05, 1), 0.25),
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
    bsdf.inputs['Metallic'].default_value = 0.0 if slot in DIELECTRIC else 1.0
    bsdf.inputs['Roughness'].default_value = rough
    return m


def to_blender(V):
    """three.js (x, y-up, z-front) -> Blender (x, -z, y)."""
    return np.stack([V[:, 0], -V[:, 2], V[:, 1]], axis=1)


def make_object(name, geos, parent=None, sharp_deg=38.0):
    """One mesh object holding every geometry of a rigid part (one material slot per Geo.slot)."""
    V_all, F_all, fs = [], [], []
    off = 0
    for g in geos if isinstance(geos, (list, tuple)) else [geos]:
        if not len(g.V):
            continue
        V_all.append(to_blender(g.V))
        F_all.extend([i + off for i in f] for f in g.F)
        fs.extend(g.face_slots())
        off += len(g.V)
    slots = [s for s in SLOTS if s in set(fs)]
    index = {s: i for i, s in enumerate(slots)}
    mi = [index[s] for s in fs]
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
    _orient_outward(me)
    me.shade_smooth()
    if hasattr(me, 'set_sharp_from_angle'):
        me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    _fix_null_normals(me)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if parent:
        ob.parent = parent
    return ob


def _components(n, edges):
    """Connected-component label per vertex (min-label propagation with pointer jumping)."""
    parent = np.arange(n)
    a, b = edges[:, 0], edges[:, 1]
    while True:
        pa, pb = parent[a], parent[b]
        m = np.minimum(pa, pb)
        before = parent.copy()
        np.minimum.at(parent, pa, m)
        np.minimum.at(parent, pb, m)
        while True:
            nxt = parent[parent]
            if np.array_equal(nxt, parent):
                break
            parent = nxt
        if np.array_equal(parent, before):
            return parent


def _tri_volumes(co, label, tri):
    """Signed volume of each triangle's tetrahedron around its component's centroid. Summed per
    component it is the enclosed volume for a closed part (where the apex does not matter) and,
    for an open shell, positive when the shell faces away from its own middle."""
    ncomp = int(label.max()) + 1
    count = np.bincount(label, minlength=ncomp)
    centre = np.stack([np.bincount(label, weights=co[:, k], minlength=ncomp) for k in range(3)], 1)
    centre /= np.maximum(count, 1)[:, None]
    rel = co - centre[label]
    return np.einsum('ij,ij->i', rel[tri[:, 0]], np.cross(rel[tri[:, 1]], rel[tri[:, 2]])) / 6


def _orient_outward(me):
    """recalc_face_normals can turn a self-intersecting casting inside out. Every closed part
    must enclose a positive volume: flip the components that do not.

    The volume is taken around each component's own centroid. For a closed part that is the
    same number as around the origin; for an open shell (a partial lathe, a relief strip) the
    origin made the sign mean "faces away from the world origin", which turned the belly lames
    and the archer's head on the box relief inside out."""
    nv, nf = len(me.vertices), len(me.polygons)
    if not nf:
        return
    co = np.empty(nv * 3)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    e = np.empty(len(me.edges) * 2, np.int64)
    me.edges.foreach_get('vertices', e)
    label = _components(nv, e.reshape(-1, 2))
    me.calc_loop_triangles()
    tri = np.empty(len(me.loop_triangles) * 3, np.int64)
    me.loop_triangles.foreach_get('vertices', tri)
    tri = tri.reshape(-1, 3)
    vol = _tri_volumes(co, label, tri)
    comp_vol = np.zeros(nv)
    np.add.at(comp_vol, label[tri[:, 0]], vol)
    start = np.empty(nf, np.int64)
    me.polygons.foreach_get('loop_start', start)
    lv = np.empty(len(me.loops), np.int64)
    me.loops.foreach_get('vertex_index', lv)
    face_comp = label[lv[start]]
    flip = np.flatnonzero(comp_vol[face_comp] < -1e-12)
    # Loose debris (a lone face left where a tapered ribbon collapsed) has no usable normal and
    # shows up as NaN sparkles in the web viewer.
    count = np.bincount(face_comp, minlength=nv)
    area = np.empty(nf)
    me.polygons.foreach_get('area', area)
    debris = np.flatnonzero((count[face_comp] < 4) | (area < 1e-11))
    if not len(flip) and not len(debris):
        return
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    if len(flip):
        bmesh.ops.reverse_faces(bm, faces=[bm.faces[i] for i in flip])
    if len(debris):
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in debris], context='FACES')
        loose_e = [e for e in bm.edges if not e.link_faces]
        if loose_e:
            bmesh.ops.delete(bm, geom=loose_e, context='EDGES')
        loose_v = [v for v in bm.verts if not v.link_edges]
        if loose_v:
            bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
    bm.to_mesh(me)
    bm.free()


def _bad_corner_faces(me):
    nl = len(me.loops)
    cn = np.empty(nl * 3)
    me.corner_normals.foreach_get('vector', cn)
    bad = np.linalg.norm(cn.reshape(-1, 3), axis=1) < 0.5
    if not bad.any():
        return np.zeros(0, np.int64)
    total = np.empty(len(me.polygons), np.int64)
    me.polygons.foreach_get('loop_total', total)
    owner = np.repeat(np.arange(len(me.polygons)), total)
    return np.unique(owner[bad])


def _fix_null_normals(me):
    """Where a smoothing fan cancels out (the pinched tip of a tapered ribbon, a bow-tie quad) the
    corner normal is zero, which the GPU normalises into NaN sparkles. Triangulate those faces,
    and drop whatever still has no normal."""
    for step in ('triangulate', 'delete', 'delete', 'delete'):
        faces = _bad_corner_faces(me)
        if not len(faces):
            return
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        geom = [bm.faces[i] for i in faces]
        if step == 'triangulate':
            bmesh.ops.triangulate(bm, faces=geom)
        else:
            bmesh.ops.delete(bm, geom=geom, context='FACES')
        bm.to_mesh(me)
        bm.free()


def audit(objs):
    """Mesh defects that show up in the web viewer (evaluated via Depsgraph so modifiers and
    curves are validated too): parts turned inside out and null corner normals."""
    problems = []
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in objs:
        if ob.get('_armor_helper') or ob.type not in ('MESH', 'CURVE'):
            continue
        use_eval = ob.type == 'CURVE' or bool(len(ob.modifiers))
        if use_eval:
            eob = ob.evaluated_get(dg)
            me = eob.to_mesh()
        else:
            eob, me = None, ob.data
        try:
            if me is None or not len(me.polygons):
                continue
            nv = len(me.vertices)
            co = np.empty(nv * 3)
            me.vertices.foreach_get('co', co)
            co = co.reshape(-1, 3)
            ne = len(me.edges)
            e = np.empty(ne * 2, np.int64)
            me.edges.foreach_get('vertices', e)
            ev = e.reshape(-1, 2)
            label = _components(nv, ev)
            le = np.empty(len(me.loops), np.int64)
            me.loops.foreach_get('edge_index', le)
            use = np.bincount(le, minlength=ne)
            comp_open = np.zeros(nv, np.int64)
            bnd = np.flatnonzero(use == 1)
            if len(bnd):
                np.add.at(comp_open, label[ev[bnd, 0]], 1)
            me.calc_loop_triangles()
            tri = np.empty(len(me.loop_triangles) * 3, np.int64)
            me.loop_triangles.foreach_get('vertices', tri)
            tri = tri.reshape(-1, 3)
            vol = _tri_volumes(co, label, tri)
            comp_vol = np.zeros(nv)
            np.add.at(comp_vol, label[tri[:, 0]], vol)
            inverted = int(((comp_open == 0) & (comp_vol < -1e-9)).sum())
            null = len(_bad_corner_faces(me))
            if inverted or null:
                problems.append(f'{ob.name}: {inverted} inverted parts, {null} faces with null normals')
        finally:
            if eob is not None:
                eob.to_mesh_clear()
    return problems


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


def count_tris(objs, evaluated=True):
    n = 0
    dg = None
    for ob in objs:
        if ob.get('_armor_helper'):
            continue
        if ob.type == 'MESH':
            if evaluated and len(ob.modifiers):
                dg = dg or bpy.context.evaluated_depsgraph_get()
                eob = ob.evaluated_get(dg)
                eme = eob.to_mesh()
                try:
                    n += sum(len(p.vertices) - 2 for p in eme.polygons)
                finally:
                    eob.to_mesh_clear()
            else:
                n += sum(len(p.vertices) - 2 for p in ob.data.polygons)
        elif evaluated and ob.type == 'CURVE':
            dg = dg or bpy.context.evaluated_depsgraph_get()
            eob = ob.evaluated_get(dg)
            eme = eob.to_mesh()
            try:
                if eme is not None:
                    n += sum(len(p.vertices) - 2 for p in eme.polygons)
            finally:
                eob.to_mesh_clear()
    return n


def export_glb(path, draco=True, pos_bits=16, normal_bits=12, color_bits=8, draco_level=10):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    has_helpers = False
    for ob in bpy.context.scene.objects:
        if ob.get('_armor_helper'):
            has_helpers = True
            ob.select_set(False)
        else:
            ob.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format='GLB',
        use_selection=has_helpers,
        export_apply=True,
        export_yup=True,
        export_texcoords=False,
        export_normals=True,
        export_materials='EXPORT',
        export_vertex_color='ACTIVE',
        export_all_vertex_colors=False,
        export_draco_mesh_compression_enable=draco,
        export_draco_mesh_compression_level=int(draco_level),
        export_draco_position_quantization=int(pos_bits),
        export_draco_normal_quantization=int(normal_bits),  # 10 bits banded the reflections on the polished gold up close
        export_draco_color_quantization=int(color_bits),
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


def preview_shading():
    """Rewires the slot materials for previews: the baked occlusion (COLOR_0) darkens the metal
    the way the web viewer does. Meshes without a colour attribute render as plain metal."""
    for slot, (col, rough) in PREVIEW_COLORS.items():
        m = bpy.data.materials.get(slot)
        if m is None:
            continue
        m.use_nodes = True
        nt = m.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        out = nt.nodes.new('ShaderNodeOutputMaterial')
        bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
        bsdf.inputs['Metallic'].default_value = 0.0 if slot in DIELECTRIC else 1.0
        bsdf.inputs['Roughness'].default_value = rough
        attr = nt.nodes.new('ShaderNodeVertexColor')
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(attr.outputs['Color'], sep.inputs['Color'])
        # occlusion = near * (0.3 + 0.7 * far); objects without the attribute read black, so
        # fall back on the alpha (1 when baked, 0 when missing).
        far = nt.nodes.new('ShaderNodeMath')
        far.operation = 'MULTIPLY_ADD'
        nt.links.new(sep.outputs['Green'], far.inputs[0])
        far.inputs[1].default_value = 0.7
        far.inputs[2].default_value = 0.3
        occ = nt.nodes.new('ShaderNodeMath')
        occ.operation = 'MULTIPLY'
        nt.links.new(sep.outputs['Red'], occ.inputs[0])
        nt.links.new(far.outputs[0], occ.inputs[1])
        has = nt.nodes.new('ShaderNodeMath')
        has.operation = 'GREATER_THAN'
        nt.links.new(attr.outputs['Alpha'], has.inputs[0])
        has.inputs[1].default_value = 0.5
        pick = nt.nodes.new('ShaderNodeMix')
        pick.data_type = 'FLOAT'
        nt.links.new(has.outputs[0], pick.inputs['Factor'])
        pick.inputs['A'].default_value = 1.0
        nt.links.new(occ.outputs[0], pick.inputs['B'])
        base = nt.nodes.new('ShaderNodeMix')
        base.data_type = 'RGBA'
        base.blend_type = 'MULTIPLY'
        base.inputs['Factor'].default_value = 1.0
        base.inputs['A'].default_value = col
        nt.links.new(pick.outputs['Result'], base.inputs['B'])
        nt.links.new(base.outputs['Result'], bsdf.inputs['Base Color'])
        nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])


def render_views(objs, out_prefix, views=((30, 12), (0, 5), (90, 5), (180, 10)), size=520, box=None):
    """Renders the given objects from several (azimuth, elevation) angles in degrees.
    Azimuth 0 looks at the front (three.js +z), 90 at the character's left side.
    box: optional (x0, y0, z0, x1, y1, z1) in three.js space to frame instead of the objects."""
    scn = bpy.context.scene
    preview_shading()
    rigs = _studio()
    pts = []
    if box:
        x0, y0, z0, x1, y1, z1 = box
        pts = [Vector((x, -z, y)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    for ob in objs if not box else ():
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
