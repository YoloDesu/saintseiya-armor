"""Builds the detailed Sagittarius Gold Cloth and exports it as a Draco-compressed GLB.

    blender -b --factory-startup -P tools/blender/build_sagittarius.py -- \
        --variant ex --out public/models/sagittarius-ex.glb [--only peitoral,asa] [--preview DIR]

--variant picks the version of the cloth: ex (Myth Cloth EX, the default) or classic (the original
anime design); see sagittarius/variant.py.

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

from armorkit import audit as ak_audit, bake, blend, kit  # noqa: E402
from armorkit.kit import M  # noqa: E402
from sagittarius import box, classic, frame, head, limbs, perneira_hybrid, torso, variant, weapons, wings  # noqa: E402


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
    if kit.PREMIUM and variant.classic():
        # Preview pose matching the classic angel-wing worn stance (detailed.ts wingPose)
        worn_phi = (-87.5, -83.5, -79.5, -75.0, -70.5, -66.0, -65.0, -64.5, -64.5, -65.0)
        worn_sec = (-88.5, -85.5, -82.0, -77.5, -72.0, -62.5, -53.0)
        blend.place(arm, M())
        for i, f in enumerate(feathers):
            t = i / (wings.FEATHERS - 1)
            px, py, pz = wings.classic_arch(0.06 + 0.90 * t)
            blend.place(f, M((px, py - 0.008, pz - 0.004 - 0.0020 * i), (0, (i - 4.5) * 1.2, worn_phi[i] - 90)))
        for i in range(wings.SECONDARIES):
            f = next(c for c in root.children if c.name == f'{name}_sec{i}')
            t = i / (wings.SECONDARIES - 1)
            px, py, pz = wings.classic_arch(0.12 + 0.82 * t)
            blend.place(f, M((px, py - 0.006, pz - 0.018 - 0.0020 * i), (0, (i - 3) * 1.2, worn_sec[i] - 90)))
        return root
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
    src = classic if variant.classic() else wings
    root = blend.make_object('ombreira', src.shoulder())
    blend.make_object('ombreira_lames', src.shoulder_lames(), parent=root)
    return root


def greave():
    if variant.classic() and kit.PREMIUM:
        return perneira_hybrid.build_greave_object('perneira')
    root = blend.make_object('perneira', limbs.greave())
    foot = blend.make_object('perneira_sapata', limbs.boot(), parent=root)
    blend.place(foot, M(limbs.ANKLE))
    return root


def closeup(builder):
    """Scope the finish to one whole assembly, including its articulated children."""
    def build():
        with kit.premium(variant.classic()):
            return builder()
    return build


PIECES = {
    'elmo': closeup(lambda: blend.make_object('elmo', (classic if variant.classic() else head).helmet())),
    'peitoral': closeup(lambda: blend.make_object('peitoral', torso.chest())),
    'dorsal': closeup(lambda: back_plate()),
    'cinturao': closeup(lambda: blend.make_object('cinturao', torso.belt())),
    'saiote': closeup(lambda: blend.make_object('saiote', torso.skirt())),
    'ombreira': closeup(shoulder),
    'bracelete': closeup(lambda: blend.make_object('bracelete', limbs.bracer())),
    'manopla': closeup(lambda: blend.make_object('manopla', limbs.gauntlet())),
    'coxal': closeup(lambda: blend.make_object('coxal', limbs.thigh())),
    'perneira': closeup(greave),
    'asa': closeup(wing),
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


REQUIRED_CHILDREN = {
    'asa': [n for n in REQUIRED if n.startswith('asa_')],
    'ombreira': ['ombreira_lames'],
    'dorsal': ['dorsal_encaixes'],
    'perneira': ['perneira_sapata'],
    'caixa': ['caixa_corpo', 'caixa_tampa', 'caixa_frente'],
    'estrutura': ['estrutura_corpo', 'estrutura_pernas'],
}

# Pre-existing legacy ceilings for non-premium prop pieces from main (never for migrated/armor pieces).
# Any armor piece has a strict zero-defect ceiling, and any regression on legacy props fails the build.
LEGACY_AUDIT_CEILINGS = {
    'nonmanifold': {'flecha': 40, 'caixa_corpo': 170, 'caixa_frente': 422, 'caixa_tampa': 150,
                    'estrutura_corpo': 2751, 'estrutura_pernas': 2757},
    'open': {'flecha': 100, 'caixa_corpo': 382, 'caixa_frente': 402, 'caixa_tampa': 204,
             'estrutura_corpo': 1828, 'estrutura_pernas': 1326},
    'flipped': {'caixa_corpo': 1762, 'caixa_frente': 648},
    'degenerate': {'caixa_frente': 1, 'estrutura_pernas': 2},
}


def verify_glb(path, expect_draco=True):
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
    for parent, child_names in REQUIRED_CHILDREN.items():
        children = {doc['nodes'][i]['name'] for i in nodes[parent]['children']}
        assert set(child_names) <= children, f'{parent} lost children: {set(child_names) - children}'
    primitives = [p for mesh in doc['meshes'] for p in mesh['primitives']]
    if expect_draco:
        assert all('KHR_draco_mesh_compression' in p.get('extensions', {}) for p in primitives), 'uncompressed primitive'
    assert all('COLOR_0' in p['attributes'] for p in primitives), 'primitive without baked occlusion'
    triangles = sum(doc['accessors'][p['indices']]['count'] // 3 for p in primitives)
    print(f'[verify] {len(names)} nodes, {triangles:,} triangles, materials {sorted(mats)}: OK', flush=True)


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--out')
    ap.add_argument('--medium', help='optional mid-tier LOD (LOD1) for integrated GPUs / balanced desktop')
    ap.add_argument('--medium-detail', type=float, default=1.35, help='kit DETAIL of the medium LOD1 copy')
    ap.add_argument('--lite', help='also export a coarser copy for phones and modest GPUs')
    ap.add_argument('--lite-detail', type=float, default=2.8,
                    help='kit DETAIL of the lite copy. It is rebuilt at this tessellation, not decimated: '
                         'Decimate bent the normals 30-45 degrees off the faces and the gold showed it as '
                         'melted reflections (see docs/auditoria-renderizacao-sagitario.md, G2)')
    ap.add_argument('--variant', choices=variant.NAMES, default='ex',
                    help='version of the cloth: Myth Cloth EX (default) or the classic anime design')
    ap.add_argument('--only')
    ap.add_argument('--preview')
    ap.add_argument('--views', default='30:12,0:5,90:5,180:10')
    ap.add_argument('--size', type=int, default=520)
    ap.add_argument('--no-bake', action='store_true', help='skip the Cycles occlusion bake (fast drafts)')
    ap.add_argument('--deep-audit', action='store_true', help='run full BVH self/coplanar/casting audit during build')
    ap.add_argument('--strict-audit', action='store_true', help='disable legacy prop ceilings (all defects fail build)')
    ap.add_argument('--no-draco', action='store_true', help='export uncompressed GLB (for comparison/debug)')
    ap.add_argument('--draco-pos', type=int, default=16, help='Draco position quantization bits (default 16)')
    ap.add_argument('--draco-normal', type=int, default=12, help='Draco normal quantization bits (default 12)')
    ap.add_argument('--draco-color', type=int, default=8, help='Draco color quantization bits (default 8)')
    args = ap.parse_args(argv)
    variant.NAME = args.variant
    print(f'[variant] {variant.NAME}', flush=True)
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
        build_and_export(names, args.out, args)
    if args.medium:
        kit.DETAIL = args.medium_detail
        build_and_export(names, args.medium, args)
    if args.lite:
        kit.DETAIL = args.lite_detail
        build_and_export(names, args.lite, args)


def build_and_export(names, out, args):
    """Builds the pieces at the kit's current DETAIL, audits, bakes, exports and verifies."""
    import bpy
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
    print(f'[total] DETAIL {kit.DETAIL}: {total} tris', flush=True)
    # Two-stage (base + Depsgraph evaluated) geometry & hierarchy audit: critical defects fail build.
    strict = getattr(args, 'strict_audit', False)
    deep = getattr(args, 'deep_audit', False)
    policy = ak_audit.AuditPolicy(
        legacy_nonmanifold_ceiling={} if strict else dict(LEGACY_AUDIT_CEILINGS['nonmanifold']),
        legacy_open_ceiling={} if strict else dict(LEGACY_AUDIT_CEILINGS['open']),
        legacy_flipped_ceiling={} if strict else dict(LEGACY_AUDIT_CEILINGS['flipped']),
        legacy_degenerate_ceiling={} if strict else dict(LEGACY_AUDIT_CEILINGS['degenerate']),
        check_bvh=deep,
        check_self_isect=deep,
    )
    req = None if args.only else REQUIRED
    exp_ch = None if args.only else REQUIRED_CHILDREN
    rep = ak_audit.audit_scene(list(bpy.data.objects), policy=policy, required=req, expected_children=exp_ch)
    ak_audit.print_audit_report(rep)
    assert not rep['critical'], 'mesh/hierarchy audit failed:\n' + '\n'.join(rep['critical'])
    if not args.no_bake:
        bake.bake_groups(bake.groups_for(roots, TOGETHER))
    use_draco = not getattr(args, 'no_draco', False)
    blend.export_glb(
        os.path.abspath(out),
        draco=use_draco,
        pos_bits=getattr(args, 'draco_pos', 16),
        normal_bits=getattr(args, 'draco_normal', 12),
        color_bits=getattr(args, 'draco_color', 8),
    )
    print(f'[export] {out} {os.path.getsize(out) / 1e6:.2f} MB', flush=True)
    if not args.only:
        verify_glb(os.path.abspath(out), expect_draco=use_draco)


if __name__ == '__main__':
    main()
