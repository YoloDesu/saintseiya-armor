"""Builds the classic Virgo Gold Cloth and exports it as a Draco-compressed GLB.

    blender -b --factory-startup -P tools/blender/build_virgo.py -- \\
        --out public/models/virgo-classic.glb --medium public/models/virgo-classic-medium.glb \\
        --lite public/models/virgo-classic-lite.glb [--only peitoral,elmo] [--preview DIR] [--write-contract]

The shapes come from virgo/shapes.json (virgo/measure.py, on the game model in Armaduras_Classicas/, kept
out of git) and the helmet and the object frame are drawn (docs/pipeline-das-armaduras.md, 4.12). As in
build_sagittarius.py, each piece is a root node named after it (left-side pieces only: the viewer mirrors
them), materials are the cloth slots, and every export goes through the three audit stages under one
policy before it replaces its destination. --write-contract records the node graph of this build as
virgo/glb_contract.json (only when the pieces' hierarchy or pivots change on purpose).
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from armorkit import audit as ak_audit, bake, blend, glb_audit, kit, lod as ak_lod, policy as ak_policy  # noqa: E402
from virgo import frame, pieces, surfaces as sf  # noqa: E402


def child(name, geos, parent, at=None):
    ob = blend.make_object(name, geos, parent=parent)
    if at is not None:
        blend.place(ob, at)
    return ob


def shoulder():
    root = blend.make_object('ombreira', pieces.shoulder())
    child('ombreira_calota', pieces.shoulder_cap(), root)
    return root


def greave():
    root = blend.make_object('perneira', pieces.greave())
    # the boot turns at the ankle: its node sits there, square to the world as it was built
    fr = sf.FRAMES['perneira']
    M4 = sf.np.eye(4)
    M4[:3, :3] = fr.R.T
    M4[:3, 3] = fr.local(sf.J['ankle'])
    child('perneira_sapata', pieces.boot(), root, M4)
    return root


def frame_object():
    root = blend.empty('estrutura')
    for name, geos in frame.parts().items():
        blend.make_object(f'estrutura_{name}', geos, parent=root)
    return root


_BUILDERS = {
    'elmo': lambda: blend.make_object('elmo', pieces.helmet()),
    'peitoral': lambda: blend.make_object('peitoral', pieces.chest()),
    'dorsal': lambda: blend.make_object('dorsal', pieces.back()),
    'cinturao': lambda: blend.make_object('cinturao', pieces.belt()),
    'saiote': lambda: blend.make_object('saiote', pieces.skirt()),
    'ombreira': shoulder,
    'bracal': lambda: blend.make_object('bracal', pieces.upper_arm()),
    'bracelete': lambda: blend.make_object('bracelete', pieces.forearm()),
    'manopla': lambda: blend.make_object('manopla', pieces.gauntlet()),
    'coxal': lambda: blend.make_object('coxal', pieces.thigh()),
    'perneira': greave,
    'estrutura': frame_object,
}


def _premium(build):
    """The whole cloth is tessellated with the close-up finish (kit.premium, docs 4.9): without it, at the
    full model's density the caps of the measured outlines keep slivers in their dents and the bevels
    cross themselves at sharp corners, which leaves holes and non-manifold edges."""
    def run():
        with kit.premium():
            return build()
    return run


PIECES = {name: _premium(build) for name, build in _BUILDERS.items()}

CLOTH_SLOTS = {'gold', 'trim', 'pale', 'dark', 'gem', 'inner'}
TOGETHER = ('estrutura', 'perneira', 'ombreira')
REQUIRED_CHILDREN = {
    'ombreira': ['ombreira_calota'],
    'perneira': ['perneira_sapata'],
    'estrutura': [f'estrutura_{n}' for n in frame.PARTS],
}
REQUIRED = list(PIECES) + [c for cs in REQUIRED_CHILDREN.values() for c in cs]
AUDIT_EXCEPTIONS = os.path.join(HERE, 'virgo', 'audit_exceptions.json')
GLB_CONTRACT = os.path.join(HERE, 'virgo', 'glb_contract.json')


def verify_glb(path, expect_draco=True, expect_bake=True):
    """The GLB's JSON chunk: every node the viewer looks up, the cloth's material slots, Draco and the bake."""
    doc = glb_audit.read_gltf_json(path)
    names = {n.get('name') for n in doc.get('nodes', [])}
    missing = [n for n in REQUIRED if n not in names]
    assert not missing, f'missing nodes: {missing}'
    mats = {m.get('name') for m in doc.get('materials', [])}
    assert mats <= CLOTH_SLOTS, f'unexpected materials: {mats - CLOTH_SLOTS}'
    nodes = {n['name']: n for n in doc['nodes']}
    for parent, kids in REQUIRED_CHILDREN.items():
        got = {doc['nodes'][i]['name'] for i in nodes[parent].get('children', [])}
        assert set(kids) <= got, f'{parent} lost children: {set(kids) - got}'
    prims = [p for mesh in doc['meshes'] for p in mesh['primitives']]
    if expect_draco:
        assert all('KHR_draco_mesh_compression' in p.get('extensions', {}) for p in prims), 'uncompressed primitive'
    if expect_bake:
        assert all('COLOR_0' in p['attributes'] for p in prims), 'primitive without baked occlusion'
    tris = sum(doc['accessors'][p['indices']]['count'] // 3 for p in prims)
    print(f'[verify] {len(names)} nodes, {tris:,} triangles, materials {sorted(mats)}: OK', flush=True)


def build_and_export(names, out, args, lod_id=None):
    import bpy
    blend.reset()
    roots, total = [], 0
    for n in names:
        t = time.time()
        root = PIECES[n]()
        roots.append(root)
        tris = blend.count_tris([root] + list(root.children_recursive))
        total += tris
        print(f'[piece] {n}: {tris} tris in {time.time() - t:.1f}s', flush=True)
    print(f'[total] DETAIL {kit.DETAIL}: {total} tris', flush=True)
    exceptions = ak_policy.ExceptionTable.load(AUDIT_EXCEPTIONS)
    profile = lod_id if lod_id in ak_lod.LOD_BY_ID and abs(kit.DETAIL - ak_lod.LOD_BY_ID[lod_id].detail) < 1e-9 else None
    rep = ak_audit.audit_scene(
        list(bpy.data.objects), policy=ak_audit.AuditPolicy(check_bvh=args.deep_audit, check_self_isect=args.deep_audit),
        required=None if args.only else REQUIRED, expected_children=None if args.only else REQUIRED_CHILDREN,
        exceptions=exceptions, profile=profile, absolute=args.absolute_audit,
    )
    ak_audit.print_audit_report(rep, prefix='[audit:stage1-2]')
    assert rep['status'] != ak_policy.FAIL, 'stage 1-2 audit failed:\n' + '\n'.join(rep['critical'])
    if not args.no_bake:
        bake.bake_groups(bake.groups_for(roots, TOGETHER))
    final = os.path.abspath(out)
    staged = final[:-4] + '.staged.glb'
    draco = not args.no_draco
    blend.export_glb(staged, draco=draco, pos_bits=args.draco_pos, normal_bits=args.draco_normal, color_bits=args.draco_color)
    size = os.path.getsize(staged)
    print(f'[export] {staged} {size / 1e6:.2f} MB', flush=True)
    if not args.only:
        verify_glb(staged, expect_draco=draco, expect_bake=not args.no_bake)
    contract = False
    if not args.only and not args.write_contract:
        with open(GLB_CONTRACT, encoding='utf-8') as fh:
            contract = json.load(fh)
    grep = glb_audit.audit_glb(staged, contract=contract, exceptions=exceptions, profile=profile,
                               absolute=args.absolute_audit)
    if args.write_contract and not args.only and lod_id == 'lod0':
        glb_audit.write_contract(grep['graph'], GLB_CONTRACT, note='Node graph of the Virgo GLB (build_virgo.py '
                                 '--write-contract). Pivots, parents and materials the viewer relies on.')
        print(f'[contract] -> {GLB_CONTRACT}', flush=True)
    status = glb_audit.print_glb_report(grep, prefix='[audit:stage3]')
    if status == ak_policy.FAIL:
        raise AssertionError(f'stage 3 audit failed; the rejected GLB stays at {staged}:\n' + '\n'.join(
            grep['contract_errors'] + [ak_policy.format_finding(f) for f in grep['findings'] if f['status'] == ak_policy.FAIL]))
    os.replace(staged, final)
    print(f'[export] {final} {size / 1e6:.2f} MB (audit {status})', flush=True)
    if not args.only and lod_id and draco:
        ak_lod.check_lod_budget(lod_id, total, size, enforce=args.enforce_budget)


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ak_lod.add_lod_arguments(ap)
    ap.add_argument('--only')
    ap.add_argument('--preview')
    ap.add_argument('--views', default='30:12,0:5,90:5,180:10')
    ap.add_argument('--size', type=int, default=520)
    ap.add_argument('--no-bake', action='store_true')
    ap.add_argument('--deep-audit', action='store_true')
    ap.add_argument('--absolute-audit', action='store_true')
    ap.add_argument('--write-contract', action='store_true')
    args = ap.parse_args(argv)
    if args.detail is not None:
        kit.DETAIL = args.detail
    names = args.only.split(',') if args.only else list(PIECES)
    if args.preview:
        os.makedirs(args.preview, exist_ok=True)
        views = [tuple(float(v) for v in p.split(':')) for p in args.views.split(',')]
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
        build_and_export(names, args.out, args, 'lod0')
    if args.medium:
        kit.DETAIL = args.medium_detail
        build_and_export(names, args.medium, args, 'lod1')
    if args.lite:
        kit.DETAIL = args.lite_detail
        build_and_export(names, args.lite, args, 'lod2')


if __name__ == '__main__':
    main()
