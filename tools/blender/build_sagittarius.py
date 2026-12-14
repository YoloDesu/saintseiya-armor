"""Builds the detailed Sagittarius Gold Cloth and exports it as a Draco-compressed GLB.

    blender -b --factory-startup -P tools/blender/build_sagittarius.py -- \
        --out public/models/sagittarius.glb [--only peitoral,asa] [--preview DIR]

Each piece is exported as a root node named after the piece (left-side pieces only: the web
viewer mirrors them for the right side). Wing feathers are separate child nodes so the viewer
can fan them open. Materials are named gold / trim / pale / dark and mapped to finishes in code.
"""
import argparse
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from armorkit import bake, blend  # noqa: E402
from armorkit.kit import M  # noqa: E402
from sagittarius import box, frame, head, limbs, torso, weapons, wings  # noqa: E402


def wing(name='asa'):
    root = blend.empty(name)
    blend.make_object(f'{name}_raiz', wings.wing_root(), parent=root)
    arm = blend.make_object(f'{name}_braco', wings.wing_arm(), parent=root)
    feathers = []
    for i in range(wings.FEATHERS):
        f = blend.make_object(f'{name}_pena{i}', wings.primary(i), parent=root)
        feathers.append(f)
    for i in range(wings.SECONDARIES):
        f = blend.make_object(f'{name}_sec{i}', wings.secondary(i), parent=root)
        t = i / (wings.SECONDARIES - 1)
        blend.place(f, M((0.04 + 0.36 * t, -0.03, 0.012 + 0.004 * i), (0, 0, -100 + 60 * t - 90)))
    # preview pose (the web viewer drives these at runtime)
    a = math.radians(10)
    blend.place(arm, M(r=(0, 0, math.degrees(a))))
    for i, f in enumerate(feathers):
        t = i / (wings.FEATHERS - 1)
        px = 0.05 + 0.46 * t
        x, y = px * math.cos(a) + 0.02 * math.sin(a), px * math.sin(a) - 0.02 * math.cos(a)
        phi = -105 + 95 * t
        blend.place(f, M((x, y, -0.008 * i), (0, 0, phi - 90)))
    return root


def back_plate():
    root = blend.make_object('dorsal', torso.back())
    blend.make_object('dorsal_encaixes', torso.back_sockets(), parent=root)
    return root


def shoulder():
    root = blend.make_object('ombreira', wings.shoulder())
    blend.make_object('ombreira_lames', wings.shoulder_lames(), parent=root)
    return root


def greave():
    root = blend.make_object('perneira', limbs.greave())
    foot = blend.make_object('perneira_sapata', limbs.boot(), parent=root)
    blend.place(foot, M(limbs.ANKLE))
    return root


PIECES = {
    'elmo': lambda: blend.make_object('elmo', head.helmet()),
    'peitoral': lambda: blend.make_object('peitoral', torso.chest()),
    'dorsal': lambda: back_plate(),
    'cinturao': lambda: blend.make_object('cinturao', torso.belt()),
    'saiote': lambda: blend.make_object('saiote', torso.skirt()),
    'ombreira': shoulder,
    'bracelete': lambda: blend.make_object('bracelete', limbs.bracer()),
    'manopla': lambda: blend.make_object('manopla', limbs.gauntlet()),
    'coxal': lambda: blend.make_object('coxal', limbs.thigh()),
    'perneira': greave,
    'asa': wing,
    'arco': lambda: blend.make_object('arco', weapons.bow()),
    'flecha': lambda: blend.make_object('flecha', weapons.arrow()),
    'estrutura': lambda: frame_object(),
    'caixa': lambda: box_object(),
}


def box_object():
    root = blend.empty('caixa')
    blend.make_object('caixa_corpo', box.body(), parent=root)
    lid = blend.make_object('caixa_tampa', box.lid(), parent=root)
    blend.place(lid, M((0, box.H, -box.D / 2)))
    door = blend.make_object('caixa_frente', box.front(), parent=root)
    blend.place(door, M((0, box.BASE, box.D / 2)))
    return root


def frame_object():
    root = blend.empty('estrutura')
    for name, geos in frame.parts().items():
        blend.make_object(f'estrutura_{name}', geos, parent=root)
    return root


# Material slots of a cloth GLB (the marble slot belongs to the plinth).
CLOTH_SLOTS = {'gold', 'trim', 'pale', 'dark', 'gem', 'inner'}

# Rigid assemblies baked as one (their parts never move apart); everything else bakes per object.
TOGETHER = ('estrutura', 'perneira')

REQUIRED = ['elmo', 'peitoral', 'dorsal', 'dorsal_encaixes', 'cinturao', 'saiote', 'ombreira', 'ombreira_lames', 'bracelete', 'manopla', 'coxal',
            'perneira', 'asa', 'asa_braco', 'arco', 'flecha', 'estrutura', 'caixa', 'caixa_corpo', 'caixa_tampa',
            'caixa_frente', 'estrutura_corpo', 'perneira_sapata'] + [f'asa_pena{i}' for i in range(wings.FEATHERS)] + [f'asa_sec{i}' for i in range(wings.SECONDARIES)]


def verify_glb(path):
    """Reads the GLB's JSON chunk and checks that every node the web viewer looks up exists."""
    import json
    import struct
    with open(path, 'rb') as fh:
        data = fh.read()
    magic, _, _ = struct.unpack_from('<III', data, 0)
    assert magic == 0x46546C67, 'not a GLB file'
    length, kind = struct.unpack_from('<II', data, 12)
    assert kind == 0x4E4F534A, 'GLB must start with a JSON chunk'
    doc = json.loads(data[20:20 + length])
    names = {n.get('name') for n in doc.get('nodes', [])}
    missing = [n for n in REQUIRED if n not in names]
    mats = {m.get('name') for m in doc.get('materials', [])}
    assert not missing, f'missing nodes: {missing}'
    assert mats == CLOTH_SLOTS, f'unexpected materials: {mats}'
    nodes = {n['name']: n for n in doc['nodes']}
    for parent, child_names in {
        'asa': [n for n in REQUIRED if n.startswith('asa_')],
        'ombreira': ['ombreira_lames'],
        'dorsal': ['dorsal_encaixes'],
        'perneira': ['perneira_sapata'],
        'caixa': ['caixa_corpo', 'caixa_tampa', 'caixa_frente'],
        'estrutura': ['estrutura_corpo', 'estrutura_pernas'],
    }.items():
        children = {doc['nodes'][i]['name'] for i in nodes[parent]['children']}
        assert set(child_names) <= children, f'{parent} lost children: {set(child_names) - children}'
    primitives = [p for mesh in doc['meshes'] for p in mesh['primitives']]
    assert all('KHR_draco_mesh_compression' in p['extensions'] for p in primitives), 'uncompressed primitive'
    assert all('COLOR_0' in p['attributes'] for p in primitives), 'primitive without baked occlusion'
    triangles = sum(doc['accessors'][p['indices']]['count'] // 3 for p in primitives)
    print(f'[verify] {len(names)} nodes, {triangles:,} triangles, materials {sorted(mats)}: OK', flush=True)


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--out')
    ap.add_argument('--lite', help='also export a decimated copy for phones and modest GPUs')
    ap.add_argument('--ratio', type=float, help='decimation ratio for --lite (default: aim at --lite-tris)')
    ap.add_argument('--lite-tris', type=int, default=850_000, help='triangle budget of the lite model')
    ap.add_argument('--only')
    ap.add_argument('--preview')
    ap.add_argument('--views', default='30:12,0:5,90:5,180:10')
    ap.add_argument('--size', type=int, default=520)
    ap.add_argument('--no-bake', action='store_true', help='skip the Cycles occlusion bake (fast drafts)')
    args = ap.parse_args(argv)
    names = args.only.split(',') if args.only else list(PIECES)
    views = [tuple(float(v) for v in p.split(':')) for p in args.views.split(',')]

    if args.preview:
        os.makedirs(args.preview, exist_ok=True)
        for n in names:
            blend.reset()
            t = time.time()
            root = PIECES[n]()
            objs = [root] + list(root.children_recursive)
            print(f'[piece] {n}: {blend.count_tris(objs)} tris in {time.time() - t:.1f}s', flush=True)
            if not args.no_bake:
                bake.bake_groups(bake.groups_for([root], TOGETHER))
            blend.render_views(objs, os.path.join(args.preview, n), views, args.size)

    if args.out:
        blend.reset()
        total = 0
        roots = []
        for n in names:
            t = time.time()
            root = PIECES[n]()
            roots.append(root)
            objs = [root] + list(root.children_recursive)
            tris = blend.count_tris(objs)
            total += tris
            print(f'[piece] {n}: {tris} tris in {time.time() - t:.1f}s', flush=True)
        print(f'[total] {total} tris', flush=True)
        import bpy
        problems = blend.audit(list(bpy.data.objects))
        assert not problems, 'mesh audit failed:\n' + '\n'.join(problems)
        print('[audit] orientation and normals: OK', flush=True)
        if not args.no_bake:
            bake.bake_groups(bake.groups_for(roots, TOGETHER))
        blend.export_glb(os.path.abspath(args.out))
        print(f'[export] {args.out} {os.path.getsize(args.out) / 1e6:.2f} MB', flush=True)
        if not args.only:
            verify_glb(os.path.abspath(args.out))
        if args.lite:
            import bpy
            ratio = args.ratio or min(1.0, args.lite_tris / max(total, 1))
            for ob in bpy.data.objects:
                if ob.type == 'MESH':
                    mod = ob.modifiers.new('lod', 'DECIMATE')
                    mod.ratio = ratio
                    with bpy.context.temp_override(object=ob, active_object=ob):
                        bpy.ops.object.modifier_apply(modifier=mod.name)
            if not args.no_bake:
                bake.requantize(bpy.data.objects)  # decimation interpolated the baked colours
            blend.export_glb(os.path.abspath(args.lite))
            print(f'[export] {args.lite} {os.path.getsize(args.lite) / 1e6:.2f} MB (decimated x{ratio:.3f})', flush=True)
            if not args.only:
                verify_glb(os.path.abspath(args.lite))


if __name__ == '__main__':
    main()
