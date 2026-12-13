"""Per-vertex shading baked with Cycles, exported as COLOR_0 (linear):

    R  near occlusion: engravings, seams and rivet bases (the figure's panel-line wash)
    G  far occlusion: the inside of hollow shells and the gaps between layered plates
    B  convexity: crisp outer edges, where polished metal catches the light

Each bake group is rendered alone, so pieces built on top of each other at the origin do not
shadow one another, and articulated children (feathers, lids, lames) are baked on their own.
"""
import time

import bpy
import numpy as np

ATTR = 'Col'
LEVELS = 63


def _use_gpu():
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'HIP', 'CUDA', 'ONEAPI', 'METAL'):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type == kind]
        discrete = [d for d in gpus if not d.name.endswith('(TM) Graphics')] or gpus
        if discrete:
            for d in prefs.devices:
                d.use = d in discrete
            return [d.name for d in discrete]
    return []


def _setup(samples):
    scn = bpy.context.scene
    scn.render.engine = 'CYCLES'
    gpus = _use_gpu()
    scn.cycles.device = 'GPU' if gpus else 'CPU'
    scn.cycles.samples = samples
    scn.cycles.use_denoising = False
    if scn.world is None:
        scn.world = bpy.data.worlds.new('bake')
    print(f'[bake] device: {gpus or "CPU"}', flush=True)


def _attr(me, name):
    a = me.color_attributes.get(name)
    if a is None:
        a = me.color_attributes.new(name, 'FLOAT_COLOR', 'POINT')
    return a


def _read(me, name):
    a = me.color_attributes[name]
    out = np.empty(len(a.data) * 4, np.float32)
    a.data.foreach_get('color', out)
    return out.reshape(-1, 4)


def convexity(me, radius=0.0035):
    """Signed curvature per vertex (1/m): negative where the surface is concave."""
    n = len(me.vertices)
    co = np.empty(n * 3)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    nor = np.empty(n * 3)
    me.vertex_normals.foreach_get('vector', nor)
    nor = nor.reshape(-1, 3)
    e = np.empty(len(me.edges) * 2, np.int64)
    me.edges.foreach_get('vertices', e)
    e = e.reshape(-1, 2)
    a, b = e[:, 0], e[:, 1]
    d = co[b] - co[a]
    l2 = np.maximum(np.einsum('ij,ij->i', d, d), 1e-12)
    # how far the neighbour sits below the tangent plane, normalised by distance squared
    ka = -np.einsum('ij,ij->i', nor[a], d) / l2
    kb = np.einsum('ij,ij->i', nor[b], d) / l2
    k = np.zeros(n)
    cnt = np.zeros(n)
    np.add.at(k, a, ka)
    np.add.at(k, b, kb)
    np.add.at(cnt, a, 1)
    np.add.at(cnt, b, 1)
    k /= np.maximum(cnt, 1)
    # one ring of smoothing so faceting does not show up as noise
    for _ in range(2):
        s = np.zeros(n)
        np.add.at(s, a, k[b])
        np.add.at(s, b, k[a])
        k = 0.5 * k + 0.5 * s / np.maximum(cnt, 1)
    return 2 * k


def bake_groups(groups, near=0.010, far=0.11, samples=40):
    """groups: lists of mesh objects baked together (each list in isolation)."""
    _setup(samples)
    scn = bpy.context.scene
    meshes = [o for o in scn.objects if o.type == 'MESH']
    saved = {o: o.hide_render for o in meshes}
    t0 = time.time()
    for group in groups:
        group = [o for o in group if o.type == 'MESH' and len(o.data.vertices)]
        if not group:
            continue
        keep = set(group)
        for o in meshes:
            o.hide_render = o not in keep
        bpy.ops.object.select_all(action='DESELECT')
        for o in group:
            o.select_set(True)
        bpy.context.view_layer.objects.active = group[0]
        for name, dist in (('_near', near), ('_far', far)):
            for o in group:
                a = _attr(o.data, name)
                o.data.color_attributes.active_color = a
            scn.world.light_settings.distance = dist
            bpy.ops.object.bake(type='AO', target='VERTEX_COLORS')
        for o in group:
            me = o.data
            nr = _read(me, '_near')[:, 0]
            fr = _read(me, '_far')[:, 0]
            k = convexity(me)
            edge = np.clip(-k / 900.0, 0, 1)
            out = np.ones((len(me.vertices), 4), np.float32)
            out[:, 0] = np.clip(nr, 0, 1)
            out[:, 1] = np.clip(fr, 0, 1)
            out[:, 2] = edge
            # 64 levels are plenty for occlusion and let Draco's entropy coder shrink the
            # attribute (the exporter writes colours as 16-bit integers it cannot quantise).
            out = np.round(out * LEVELS) / LEVELS
            for name in ('_near', '_far'):
                me.color_attributes.remove(me.color_attributes[name])
            col = _attr(me, ATTR)
            col.data.foreach_set('color', out.ravel())
            me.color_attributes.active_color = col
            me.color_attributes.render_color_index = me.color_attributes.active_color_index
        print(f'[bake] {", ".join(o.name for o in group)[:80]}: {sum(len(o.data.vertices) for o in group):,} verts', flush=True)
    for o, h in saved.items():
        o.hide_render = h
    print(f'[bake] {len(groups)} groups in {time.time() - t0:.1f}s', flush=True)


def requantize(objs):
    """Snaps the baked colours back to LEVELS steps (after decimation blended them)."""
    for ob in objs:
        if ob.type != 'MESH':
            continue
        a = ob.data.color_attributes.get(ATTR)
        if a is None:
            continue
        c = np.empty(len(a.data) * 4, np.float32)
        a.data.foreach_get('color', c)
        a.data.foreach_set('color', np.round(np.clip(c, 0, 1) * LEVELS) / LEVELS)


def groups_for(roots, together=()):
    """One group per mesh object, except roots named in `together`, which bake as one."""
    out = []
    for root in roots:
        objs = [root] + list(root.children_recursive)
        meshes = [o for o in objs if o.type == 'MESH']
        if root.name in together:
            out.append(meshes)
        else:
            out.extend([m] for m in meshes)
    return out
