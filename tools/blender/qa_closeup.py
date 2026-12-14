"""Close-up QA of one piece: builds it with and without the close-up finish (kit.premium), measures
the mesh defects that close-ups expose and, with --shots, renders both versions from the same
cameras under the same lights, in a studio and in a zebra (mirror chrome in a striped world, which
shows folds and breaks in the reflections that the studio hides). See
docs/pipeline-das-armaduras.md, 4.9.

    blender -b --factory-startup -P tools/blender/qa_closeup.py -- --variant classic --piece peitoral \
        [--shots DIR] [--views 0:8:1,35:15:1,35:15:2.6,80:4:1.8,180:10:1] [--size 960x720]

Views are azimuth:elevation:zoom in degrees (azimuth 0 looks at the front, 90 at the piece's left
side); zoom > 1 closes in on the middle of the piece. Nothing is written to the repository.
"""
import argparse
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import build_sagittarius as build  # noqa: E402
from armorkit import blend, kit  # noqa: E402
from sagittarius import variant  # noqa: E402

FORCED = {'on': False}


class _forced(kit.premium):
    """kit.premium that follows this script's switch instead of the build's own choice."""

    def __init__(self, on=True):
        super().__init__(FORCED['on'])


def _components(nv, ev):
    parent = np.arange(nv)
    a, b = ev[:, 0], ev[:, 1]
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
            return np.unique(parent, return_inverse=True)[1]


def diagnose(objs):
    """Defects per piece: open and non-manifold edges, degenerate and sliver triangles, smooth-shaded
    folds, intersections between the separate castings of an object and coplanar overlaps
    (z-fighting) between them."""
    out = {'tris': 0, 'boundary': 0, 'nonmanifold': 0, 'degenerate': 0, 'slivers': 0, 'folds25': 0,
           'intersections': 0, 'coplanar_mm2': 0.0, 'pairs': []}
    for ob in objs:
        if ob.type != 'MESH' or not len(ob.data.polygons):
            continue
        me = ob.data
        nv = len(me.vertices)
        co = np.empty(nv * 3)
        me.vertices.foreach_get('co', co)
        co = (np.array(ob.matrix_world) @ np.c_[co.reshape(-1, 3), np.ones(nv)].T).T[:, :3]
        me.calc_loop_triangles()
        nt = len(me.loop_triangles)
        tri = np.empty(nt * 3, np.int64)
        me.loop_triangles.foreach_get('vertices', tri)
        tri = tri.reshape(-1, 3)
        ne = len(me.edges)
        ev = np.empty(ne * 2, np.int64)
        me.edges.foreach_get('vertices', ev)
        ev = ev.reshape(-1, 2)
        le = np.empty(len(me.loops), np.int64)
        me.loops.foreach_get('edge_index', le)
        use = np.bincount(le, minlength=ne)
        A, B, C = co[tri[:, 0]], co[tri[:, 1]], co[tri[:, 2]]
        cr = np.cross(B - A, C - A)
        area2 = np.linalg.norm(cr, axis=1)
        fn = cr / np.maximum(area2[:, None], 1e-20)
        cen = (A + B + C) / 3
        longest = np.max([np.linalg.norm(B - A, axis=1), np.linalg.norm(C - B, axis=1), np.linalg.norm(A - C, axis=1)], axis=0)
        out['tris'] += nt
        out['boundary'] += int((use == 1).sum())
        out['nonmanifold'] += int((use > 2).sum())
        out['degenerate'] += int((area2 < 2e-12).sum())
        out['slivers'] += int((longest ** 2 / np.maximum(area2, 1e-20) > 60).sum())
        # dihedral across smooth-shaded manifold edges
        sharp = np.zeros(ne, bool)
        if me.attributes.get('sharp_edge'):
            me.attributes['sharp_edge'].data.foreach_get('value', sharp)
        pn = np.empty(len(me.polygons) * 3)
        me.polygons.foreach_get('normal', pn)
        pn = pn.reshape(-1, 3)
        tot = np.empty(len(me.polygons), np.int64)
        me.polygons.foreach_get('loop_total', tot)
        owner = np.repeat(np.arange(len(me.polygons)), tot)
        order = np.argsort(le, kind='stable')
        first = np.searchsorted(le[order], np.arange(ne))
        two = np.flatnonzero((use == 2) & ~sharp)
        f1, f2 = owner[order][first[two]], owner[order][first[two] + 1]
        dih = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', pn[f1], pn[f2]), -1, 1)))
        out['folds25'] += int((dih > 25).sum())
        # castings: connected components, their intersections and coplanar overlaps
        label = _components(nv, ev)
        tcomp = label[tri[:, 0]]
        tpoly = np.empty(nt, np.int64)
        me.loop_triangles.foreach_get('polygon_index', tpoly)
        pmat = np.empty(len(me.polygons), np.int64)
        me.polygons.foreach_get('material_index', pmat)
        tmat = pmat[tpoly]
        names = [m.name if m else '-' for m in me.materials]
        comps = []
        info = {}
        for c in range(int(label.max()) + 1):
            sel = np.flatnonzero(tcomp == c)
            if len(sel):
                comps.append((c, sel, cen[sel].min(0), cen[sel].max(0)))
                mid = cen[sel].mean(0)
                # material and centre in three.js coordinates (x, y-up, z-front), metres
                info[c] = (names[int(np.bincount(tmat[sel]).argmax())], (mid[0], mid[2], -mid[1]))
        trees = {}

        def tree(c, sel):
            if c not in trees:
                idx = np.unique(tri[sel])
                remap = -np.ones(nv, np.int64)
                remap[idx] = np.arange(len(idx))
                trees[c] = BVHTree.FromPolygons([tuple(v) for v in co[idx]], remap[tri[sel]].tolist(), all_triangles=True)
            return trees[c]
        for i, (ca, sa, la, ha) in enumerate(comps):
            for cb, sb, lb, hb in comps[i + 1:]:
                if np.any(ha < lb - 1e-3) or np.any(hb < la - 1e-3):
                    continue
                hits = tree(ca, sa).overlap(tree(cb, sb))
                if hits:
                    out['intersections'] += len(hits)
                    out['pairs'].append((len(hits), ob.name, info[ca], info[cb]))
                for s, (q, sq, lq, hq) in ((sa, (cb, sb, lb, hb)), (sb, (ca, sa, la, ha))):
                    s = s[np.all((cen[s] > lq - 2e-3) & (cen[s] < hq + 2e-3), axis=1)]
                    t = tree(q, sq)
                    for k in s:
                        loc, nrm, _, _ = t.find_nearest(Vector(cen[k]), 4e-5)
                        if loc is not None and abs(float(np.dot(fn[k], np.array(nrm)))) > 0.995:
                            out['coplanar_mm2'] += area2[k] / 2 * 1e6
    return out


def report(name, d, top=40):
    """Open and non-manifold edges must be zero. Intersections include the reliefs and rims sunk into
    their plates on purpose (a casting's union), so read the pairs: a defect is a pair that should
    not touch (a rim through a shell, an ornament fused into a frame)."""
    print(f"[qa] {name}: {d['tris']:,} tris | open edges {d['boundary']} | non-manifold {d['nonmanifold']} | "
          f"degenerate {d['degenerate']} | slivers (aspect > 60) {d['slivers']} | smooth folds > 25 deg {d['folds25']} | "
          f"intersecting triangle pairs {d['intersections']} in {len(d['pairs'])} pairs of castings | "
          f"coplanar overlap {d['coplanar_mm2']:.1f} mm2", flush=True)
    for hits, ob, (ma, ca), (mb, cb) in sorted(d['pairs'], key=lambda p: -p[0])[:top]:
        print(f"[qa]   {hits:6d}  {ob}: {ma} at ({ca[0]:+.3f}, {ca[1]:+.3f}, {ca[2]:+.3f}) x {mb} at ({cb[0]:+.3f}, {cb[1]:+.3f}, {cb[2]:+.3f})", flush=True)


# ---------------------------------------------------------------- shots

def _world(kind):
    w = bpy.data.worlds.new('qa_' + kind)
    w.use_nodes = True
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    nt.links.new(bg.outputs[0], out.inputs[0])
    if kind == 'studio':
        bg.inputs['Color'].default_value = (0.05, 0.07, 0.12, 1)
        bg.inputs['Strength'].default_value = 0.6
    else:
        tc = nt.nodes.new('ShaderNodeTexCoord')
        wave = nt.nodes.new('ShaderNodeTexWave')
        wave.wave_type = 'BANDS'
        wave.bands_direction = 'Z'
        wave.inputs['Scale'].default_value = 2.2
        wave.inputs['Distortion'].default_value = 0.0
        ramp = nt.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position = 0.48
        ramp.color_ramp.elements[1].position = 0.52
        nt.links.new(tc.outputs['Generated'], wave.inputs['Vector'])
        nt.links.new(wave.outputs['Fac'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], bg.inputs['Color'])
    return w


def _materials(kind):
    for slot, (col, rough) in blend.PREVIEW_COLORS.items():
        m = bpy.data.materials.get(slot)
        if m is None:
            continue
        bsdf = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        zebra = kind == 'zebra'
        bsdf.inputs['Base Color'].default_value = (0.9, 0.9, 0.9, 1) if zebra else col
        bsdf.inputs['Roughness'].default_value = 0.02 if zebra else rough
        bsdf.inputs['Metallic'].default_value = 1.0 if zebra or slot not in blend.DIELECTRIC else 0.0


def shots(objs, prefix, views, size):
    scn = bpy.context.scene
    for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
        try:
            scn.render.engine = eng
            break
        except TypeError:
            pass
    scn.render.resolution_x, scn.render.resolution_y = size
    scn.view_settings.view_transform = 'AgX'
    scn.view_settings.exposure = 0.2
    scn.eevee.taa_render_samples = 64
    pts = [ob.matrix_world @ Vector(c) for ob in objs if ob.type == 'MESH' for c in ob.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    centre, radius = (lo + hi) / 2, (hi - lo).length / 2
    lights = []
    for loc, s, energy, col in [((2.5, -3.0, 3.5), 2.5, 900, (1, 0.95, 0.85)), ((-3.0, -1.5, 1.5), 3.0, 450, (0.75, 0.85, 1)),
                                ((0.0, 3.5, 2.5), 3.0, 600, (1, 0.9, 0.75)), ((0.0, -1.0, -2.5), 4.0, 120, (0.9, 0.9, 1))]:
        ld = bpy.data.lights.new('qa', 'AREA')
        ld.size, ld.energy, ld.color = s, energy, col
        lo_ = bpy.data.objects.new('qa', ld)
        scn.collection.objects.link(lo_)
        lo_.location = loc
        lo_.rotation_euler = (centre - lo_.location).to_track_quat('-Z', 'Y').to_euler()
        lights.append(lo_)
    cd = bpy.data.cameras.new('qa')
    cd.lens = 50
    cd.clip_start = 0.002
    cam = bpy.data.objects.new('qa', cd)
    scn.collection.objects.link(cam)
    scn.camera = cam
    files = []
    for kind in ('studio', 'zebra'):
        scn.world = _world(kind)
        _materials(kind)
        for lo_ in lights:
            lo_.hide_render = kind != 'studio'
        for k, (az, el, zoom) in enumerate(views):
            a, e = math.radians(az), math.radians(el)
            d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
            cam.location = centre + d * (radius * 2.9 / zoom)
            cam.rotation_euler = (centre - cam.location).to_track_quat('-Z', 'Y').to_euler()
            f = f'{prefix}-{k}-{kind}.png'
            scn.render.filepath = f
            bpy.ops.render.render(write_still=True)
            files.append(f)
    return files


def side_by_side(a, b, out):
    ia, ib = bpy.data.images.load(a), bpy.data.images.load(b)
    w, h = ia.size
    pa = np.array(ia.pixels[:]).reshape(h, w, 4)
    pb = np.array(ib.pixels[:]).reshape(h, w, 4)
    img = np.concatenate([pa, np.ones((h, 6, 4)), pb], axis=1)
    o = bpy.data.images.new('sbs', img.shape[1], h, alpha=True)
    o.pixels = img.ravel().tolist()
    o.filepath_raw = out
    o.file_format = 'PNG'
    o.save()


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--variant', choices=variant.NAMES, default='classic')
    ap.add_argument('--piece', required=True)
    ap.add_argument('--shots')
    ap.add_argument('--views', default='0:8:1,35:15:1,35:15:2.6,80:4:1.8,180:10:1')
    ap.add_argument('--size', default='960x720')
    args = ap.parse_args(argv)
    variant.NAME = args.variant
    kit.premium = _forced
    views = [tuple(float(v) for v in p.split(':')) for p in args.views.split(',')]
    size = tuple(int(v) for v in args.size.split('x'))
    renders = {}
    for label, on in (('padrao', False), ('premium', True)):
        blend.reset()
        FORCED['on'] = on
        # the switch holds for the whole piece, also for one whose builder does not ask for the
        # finish yet (a piece about to be converted)
        with kit.premium():
            root = build.PIECES[args.piece]()
        objs = [root] + list(root.children_recursive)
        report(f'{args.piece} {label}', diagnose(objs))
        if args.shots:
            os.makedirs(args.shots, exist_ok=True)
            renders[label] = shots(objs, os.path.join(os.path.abspath(args.shots), f'{args.piece}-{label}'), views, size)
    if args.shots:
        for a, b in zip(renders['padrao'], renders['premium']):
            out = b.replace('-premium-', '-comparado-')
            side_by_side(a, b, out)
            print(f'[qa] {out}', flush=True)


if __name__ == '__main__':
    main()
