"""Per-vertex shading baked with Cycles, exported as COLOR_0 (linear):

    R  near occlusion: engravings, seams and rivet bases (the figure's panel-line wash)
    G  far occlusion: the inside of hollow shells and the gaps between layered plates
    B  convexity: crisp outer edges, where polished metal catches the light

Each bake group is rendered alone, so pieces built on top of each other at the origin do not
shadow one another, and articulated children (feathers, lids, lames) are baked on their own.
"""
import math
import time

import bpy
import numpy as np

ATTR = 'Col'
LEVELS = 63
PASSES = 3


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


def fill_buried(me, near, far, floor=0.03):
    """A vertex buried under another casting (a plate under a raised scroll, the chest under its
    medallion, a ribbon's own sunken base) bakes black, and the GPU spreads that black across the
    visible part of every triangle it belongs to: a saw-toothed dark fringe that follows the
    triangulation around each relief, the "low resolution" look of the fine details. Buried
    vertices take the occlusion of their visible neighbours instead, wave by wave; the contact
    shadow at the seam still comes from those neighbours and from the screen-space pass."""
    known = near > floor
    if known.all() or not known.any():
        return near, far
    n = len(me.vertices)
    e = np.empty(len(me.edges) * 2, np.int64)
    me.edges.foreach_get('vertices', e)
    a, b = e.reshape(-1, 2).T
    near, far = near.copy(), far.copy()
    for _ in range(256):
        todo = ~known
        if not todo.any():
            break
        total_near, total_far, count = np.zeros(n), np.zeros(n), np.zeros(n)
        for src, dst in ((b, a), (a, b)):
            m = known[src] & todo[dst]
            np.add.at(total_near, dst[m], near[src[m]])
            np.add.at(total_far, dst[m], far[src[m]])
            np.add.at(count, dst[m], 1)
        reached = count > 0
        if not reached.any():
            break  # a part buried whole: leave it as baked
        near[reached] = total_near[reached] / count[reached]
        far[reached] = total_far[reached] / count[reached]
        known |= reached
    return near, far


def _edges(me, turn=None):
    """Both ends of every edge; with `turn`, only the edges inside a face: those whose ends look the
    same way within that many degrees."""
    e = np.empty(len(me.edges) * 2, np.int64)
    me.edges.foreach_get('vertices', e)
    a, b = e.reshape(-1, 2).T
    if turn is None:
        return a, b
    nor = np.empty(len(me.vertices) * 3)
    me.vertex_normals.foreach_get('vector', nor)
    nor = nor.reshape(-1, 3)
    same = np.einsum('ij,ij->i', nor[a], nor[b]) > math.cos(math.radians(turn))
    return a[same], b[same]


def fill_pits(value, a, b):
    """The grid of a plate falls at any distance from the raised lines on it, and here and there a
    single vertex lands right at the foot of one and bakes dark: a smudge beside an even rim. A vertex
    is raised to the second darkest of its neighbours; a real shadow runs along the relief, so it always
    has two as dark."""
    n = len(value)
    dst, src = np.concatenate([a, b]), np.concatenate([b, a])
    order = np.lexsort((value[src], dst))
    dst, near = dst[order], value[src][order]
    first = np.searchsorted(dst, np.arange(n))
    many = np.bincount(dst, minlength=n) >= 4
    out = value.copy()
    out[many] = np.maximum(value[many], near[first[many] + 1])
    return out


def soften(value, a, b, passes=PASSES):
    """The contact band a relief casts on the plate under it is narrower than the plate's mesh
    (about a millimetre between vertices, more on a plain field), and sampling it once per vertex drew
    it as a row of teeth that follow the triangulation. A few passes of neighbour averaging widen it past
    two vertex spacings so it reads as a soft wash. The crisp contact shadow comes from the screen-space
    pass."""
    n = len(value)
    count = np.bincount(a, minlength=n) + np.bincount(b, minlength=n)
    out = value.astype(float)
    for _ in range(passes):
        total = np.bincount(a, weights=out[b], minlength=n) + np.bincount(b, weights=out[a], minlength=n)
        out = np.where(count > 0, 0.5 * out + 0.5 * total / np.maximum(count, 1), out)
    return out


def wash(me, near, far):
    """The two occlusions as the site wants them, both softened inside each face only (edges whose
    ends turn less than 10 degrees). The far one so the dark inside of a shell stays out of its lit lip;
    the near one so the dark floor of an engraved groove stays in it: averaged across the groove's walls,
    it spread over the field beside it as far as the grid there happened to reach, and the bow's
    grooves came out with a row of teeth along each side (tools/blender/qa_occlusion.py shows the
    channels alone)."""
    near, far = fill_buried(me, near, far)
    face = _edges(me, turn=10)
    return soften(fill_pits(near, *face), *face), soften(fill_pits(far, *face), *face)


def bake_groups(groups, near=0.010, far=0.11, samples=40):
    """groups: lists of mesh objects baked together (each list in isolation).
    Objects carrying live modifiers (Bevel, Solidify, Boolean, Geometry Nodes) or Curve
    geometry are realized via Depsgraph right before baking so Cycles stores per-vertex
    COLOR_0 on the exact evaluated vertices exported to GLB."""
    from . import native
    _setup(samples)
    scn = bpy.context.scene
    # Realize any modified/curve objects in the bake groups cleanly (helpers stay ignored)
    dg = bpy.context.evaluated_depsgraph_get()
    realized_groups = []
    for group in groups:
        g = []
        for o in group:
            if o.get('_armor_helper'):
                continue
            if o.type == 'CURVE' or (o.type == 'MESH' and len(o.modifiers)):
                o = native.realize_to_mesh(o, depsgraph=dg)
                dg = bpy.context.evaluated_depsgraph_get()
            if o.type == 'MESH' and len(o.data.vertices):
                g.append(o)
        if g:
            realized_groups.append(g)
    meshes = [o for o in scn.objects if o.type == 'MESH']
    saved = {o: o.hide_render for o in meshes}
    t0 = time.time()
    for group in realized_groups:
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
            nr, fr = wash(me, _read(me, '_near')[:, 0], _read(me, '_far')[:, 0])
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
    print(f'[bake] {len(realized_groups)} groups in {time.time() - t0:.1f}s', flush=True)


def requantize(objs):
    """Snaps the baked colours back to LEVELS steps (after decimation blended them)."""
    for ob in objs:
        if ob.type != 'MESH' or ob.get('_armor_helper'):
            continue
        a = ob.data.color_attributes.get(ATTR)
        if a is None:
            continue
        c = np.empty(len(a.data) * 4, np.float32)
        a.data.foreach_get('color', c)
        a.data.foreach_set('color', np.round(np.clip(c, 0, 1) * LEVELS) / LEVELS)


def groups_for(roots, together=()):
    """One group per mesh/curve object, except roots named in `together`, which bake as one."""
    out = []
    for root in roots:
        objs = [root] + list(root.children_recursive)
        meshes = [o for o in objs if o.type in ('MESH', 'CURVE') and not o.get('_armor_helper')]
        if root.name in together:
            out.append(meshes)
        else:
            out.extend([m] for m in meshes)
    return out
