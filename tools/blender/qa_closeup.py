"""Close-up QA of one piece: builds it with and without the close-up finish (kit.premium), measures
the mesh defects that close-ups expose and, with --shots, renders both versions from the same
cameras under the same lights, in a studio and in a zebra (mirror chrome in a striped world, which
shows folds and breaks in the reflections that the studio hides). See
docs/pipeline-das-armaduras.md, 4.9.

    blender -b --factory-startup -P tools/blender/qa_closeup.py -- --piece peitoral \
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
from armorkit import audit as ak_audit, blend, kit  # noqa: E402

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


def diagnose(objs, check_self_isect=True):
    """Evaluated-geometry (Depsgraph) defects per piece: open and non-manifold edges, loose
    geometry, degenerate and sliver triangles, flipped/inverted normals, smooth-shaded folds,
    self-intersections, casting intersections (split into intentional relief seats vs suspicious
    clashes), and coplanar overlaps (z-fighting)."""
    out = {'tris': 0, 'boundary': 0, 'nonmanifold': 0, 'flipped': 0, 'loose_verts': 0,
           'degenerate': 0, 'slivers': 0, 'inverted': 0, 'null_normals': 0, 'folds25': 0,
           'self_intersections': 0, 'intersections': 0, 'coplanar_mm2': 0.0,
           'pairs': [], 'suspicious_pairs': [], 'modifiers': []}
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in objs:
        if ob.get('_armor_helper') or ob.type not in ('MESH', 'CURVE'):
            continue
        if len(getattr(ob, 'modifiers', ())):
            out['modifiers'].append((ob.name, [m.type for m in ob.modifiers]))
        res = ak_audit.audit_object(ob, depsgraph=dg, check_bvh=True, check_self_isect=check_self_isect)
        ev = res['evaluated']
        if ev.get('empty_evaluated'):
            continue
        out['tris'] += ev['tris']
        out['boundary'] += ev['unintentional_open_edges']
        out['nonmanifold'] += ev['nonmanifold_edges']
        out['flipped'] += ev['flipped_edges']
        out['loose_verts'] += ev['loose_verts']
        out['degenerate'] += ev['degenerate_faces']
        out['slivers'] += ev['slivers']
        out['inverted'] += ev['inverted_components']
        out['null_normals'] += ev['null_corner_normals']
        out['folds25'] += ev['smooth_folds_25']
        # a check that did not run stays None (shown as n/c), never zero
        for key, src in (('self_intersections', 'self_intersections'), ('intersections', 'casting_intersections'),
                         ('coplanar_mm2', 'coplanar_mm2')):
            out[key] = None if out[key] is None or ev[src] is None else out[key] + ev[src]
        for p in ev['relief_seat_pairs'] + (ev['suspicious_pairs'] or []):
            out['pairs'].append((p['hits'], p['obj'], p['a'], p['b']))
        for p in ev['suspicious_pairs'] or []:
            out['suspicious_pairs'].append((p['hits'], p['obj'], p['a'], p['b']))
    return out


def report(name, d, top=40):
    """Open (unintentional) and non-manifold edges must be zero. Intersections include reliefs and
    rims sunk into their plates on purpose (a casting's union), while `suspicious` highlights
    same-slot/unexpected overlaps and `self-isect` flags intra-casting self-intersections."""
    print(f"[qa] {name}: {d['tris']:,} tris | open {d['boundary']} | non-manifold {d['nonmanifold']} | "
          f"flipped {d.get('flipped', 0)} | looseV {d.get('loose_verts', 0)} | "
          f"degenerate {d['degenerate']} | slivers (>60) {d['slivers']} | smooth folds >25 deg {d['folds25']} | "
          f"self-isect {'n/c' if d.get('self_intersections') is None else d['self_intersections']} | "
          f"casting isect {'n/c' if d['intersections'] is None else d['intersections']} ({len(d['pairs'])} pairs, "
          f"{len(d.get('suspicious_pairs', []))} suspicious) | "
          f"coplanar {'n/c' if d['coplanar_mm2'] is None else format(d['coplanar_mm2'], '.1f')} mm2", flush=True)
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
        m.use_nodes = True
        nt = m.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        out = nt.nodes.new('ShaderNodeOutputMaterial')
        bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
        if kind == 'zebra':
            bsdf.inputs['Base Color'].default_value = (0.9, 0.9, 0.9, 1)
            bsdf.inputs['Roughness'].default_value = 0.02
            bsdf.inputs['Metallic'].default_value = 1.0
        elif kind == 'clay':
            bsdf.inputs['Base Color'].default_value = (0.48, 0.48, 0.48, 1)
            bsdf.inputs['Roughness'].default_value = 0.72
            bsdf.inputs['Metallic'].default_value = 0.0
        elif kind == 'wireframe':
            wf = nt.nodes.new('ShaderNodeWireframe')
            wf.use_pixel_size = True
            wf.inputs['Size'].default_value = 1.15
            mix = nt.nodes.new('ShaderNodeMix')
            mix.data_type = 'RGBA'
            mix.inputs['A'].default_value = (0.74, 0.76, 0.79, 1)
            mix.inputs['B'].default_value = (0.02, 0.03, 0.05, 1)
            nt.links.new(wf.outputs['Fac'], mix.inputs['Factor'])
            nt.links.new(mix.outputs['Result'], bsdf.inputs['Base Color'])
            bsdf.inputs['Roughness'].default_value = 0.78
            bsdf.inputs['Metallic'].default_value = 0.0
        else:  # studio
            bsdf.inputs['Base Color'].default_value = col
            bsdf.inputs['Roughness'].default_value = rough
            bsdf.inputs['Metallic'].default_value = 0.0 if slot in blend.DIELECTRIC else 1.0
        nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])


def shots(objs, prefix, views, size, modes=('studio', 'zebra'), box=None):
    from armorkit import bake
    scn = bpy.context.scene
    eevee_eng = 'BLENDER_EEVEE'
    for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
        try:
            scn.render.engine = eng
            eevee_eng = eng
            break
        except TypeError:
            pass
    scn.render.resolution_x, scn.render.resolution_y = size
    scn.view_settings.view_transform = 'AgX'
    scn.view_settings.exposure = 0.2
    scn.eevee.taa_render_samples = 64
    if box is not None:
        lo, hi = Vector(box[0]), Vector(box[1])
    else:
        pts = [ob.matrix_world @ Vector(c) for ob in objs if not ob.get('_armor_helper') and ob.type in ('MESH', 'CURVE') for c in ob.bound_box]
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
    for kind in modes:
        if kind == 'matcap':
            scn.render.engine = 'BLENDER_WORKBENCH'
            scn.display.shading.light = 'MATCAP'
            scn.display.shading.studio_light = 'ceramic_lightbulb.exr'
            scn.display.shading.color_type = 'SINGLE'
            scn.display.shading.single_color = (0.85, 0.85, 0.85)
            scn.display.shading.show_cavity = True
            scn.display.shading.cavity_type = 'BOTH'
            scn.display.shading.background_type = 'VIEWPORT'
            scn.display.shading.background_color = (0.08, 0.10, 0.14)
        elif kind == 'wireframe':
            scn.render.engine = 'CYCLES'
            gpus = bake._use_gpu()
            scn.cycles.device = 'GPU' if gpus else 'CPU'
            scn.cycles.samples = 16
            scn.cycles.use_denoising = False
            scn.world = _world('studio')
            _materials('wireframe')
        else:
            scn.render.engine = eevee_eng
            scn.world = _world('zebra' if kind == 'zebra' else 'studio')
            _materials(kind)
        for lo_ in lights:
            lo_.hide_render = kind not in ('studio', 'clay', 'wireframe')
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
    ap.add_argument('--piece', required=True)
    ap.add_argument('--shots')
    ap.add_argument('--views', default='0:8:1,35:15:1,35:15:2.6,80:4:1.8,180:10:1')
    ap.add_argument('--modes', default='studio,zebra', help='comma-separated: studio,clay,matcap,zebra,wireframe')
    ap.add_argument('--size', default='960x720')
    args = ap.parse_args(argv)
    kit.premium = _forced
    views = [tuple(float(v) for v in p.split(':')) for p in args.views.split(',')]
    modes = tuple(m.strip() for m in args.modes.split(',') if m.strip())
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
            renders[label] = shots(objs, os.path.join(os.path.abspath(args.shots), f'{args.piece}-{label}'), views, size, modes=modes)
    if args.shots:
        for a, b in zip(renders['padrao'], renders['premium']):
            out = b.replace('-premium-', '-comparado-')
            side_by_side(a, b, out)
            print(f'[qa] {out}', flush=True)


if __name__ == '__main__':
    main()
