"""Builds the detailed classic Sagittarius Gold Cloth and exports it as a Draco-compressed GLB.

    blender -b --factory-startup -P tools/blender/build_sagittarius.py -- \
        --out public/models/sagittarius-classic.glb [--only peitoral,asa] [--preview DIR]

The classic (the original anime design) is the only version; the Myth Cloth EX was removed on
2026-12-17 (its last build is in git history, commit 727cf71).

Each piece is exported as a root node named after the piece (left-side pieces only: the web
viewer mirrors them for the right side). Wing feathers are separate child nodes so the viewer
can fan them open. Materials are named gold / trim / pale / dark and mapped to finishes in code.

Every export goes through the three audit stages under one policy (armorkit/policy.py,
docs/pipeline-das-armaduras.md 8.3): base and evaluated geometry before the bake, then the
exported GLB (decoded, with the node contract in sagittarius/glb_contract.json). The GLB is
written next to its destination and only replaces it when the policy result is not FAIL.
Known defects of legacy props are registered, per stage and LOD, in
sagittarius/audit_exceptions.json; --absolute-audit ignores them.
"""
import argparse
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from armorkit import audit as ak_audit, bake, blend, glb_audit, kit, lod as ak_lod, policy as ak_policy  # noqa: E402
from armorkit.kit import M  # noqa: E402
from sagittarius import box, classic, frame, limbs, perneira_hybrid, torso, weapons, wings  # noqa: E402


def wing(name='asa'):
    root = blend.empty(name)
    blend.make_object(f'{name}_raiz', wings.wing_root(), parent=root)
    arm = blend.make_object(f'{name}_braco', wings.wing_arm(), parent=root)
    feathers, secondaries = [], []
    for i in range(wings.FEATHERS):
        f = blend.make_object(f'{name}_pena{i}', wings.primary(i), parent=root)
        feathers.append(f)
    for i in range(wings.SECONDARIES):
        f = blend.make_object(f'{name}_sec{i}', wings.secondary(i), parent=root)
        secondaries.append(f)
        t = i / (wings.SECONDARIES - 1)
        blend.place(f, M((0.04 + 0.36 * t, -0.03, 0.012 + 0.004 * i), (0, 0, -100 + 60 * t - 90)))
    if kit.PREMIUM:
        # the worn pose of detailed.ts wingPose, where the occlusion is baked
        blend.place(arm, M())
        for blades, row in ((feathers, 'primaries'), (secondaries, 'secondaries')):
            for f, to in zip(blades, wings.LAYOUT[row]):
                blend.place(f, M(tuple(to['at']), (0, 0, to['worn'] - 90)))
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


def skirt():
    root = blend.make_object('saiote', torso.skirt())
    for name, geos in (torso.skirt_flaps() if kit.PREMIUM else {}).items():
        blend.place(blend.make_object(name, geos, parent=root), torso.SKIRT_HINGES[name])
    return root


def shoulder():
    root = blend.make_object('ombreira', classic.shoulder())
    if kit.PREMIUM:
        blend.make_object('ombreira_calota', classic.shoulder_cap(), parent=root)
    blend.make_object('ombreira_lames', classic.shoulder_lames(), parent=root)
    return root


def thigh():
    root = blend.make_object('coxal', limbs.thigh())
    if kit.PREMIUM:
        blend.place(blend.make_object('coxal_joelho', limbs.knee(), parent=root), M(limbs.KNEE))
    return root


def greave():
    if kit.PREMIUM:
        return perneira_hybrid.build_greave_object('perneira')
    root = blend.make_object('perneira', limbs.greave())
    foot = blend.make_object('perneira_sapata', limbs.boot(), parent=root)
    blend.place(foot, M(limbs.ANKLE))
    return root


def closeup(builder):
    """Scope the finish to one whole assembly, including its articulated children."""
    def build():
        with kit.premium(True):
            return builder()
    return build


PIECES = {
    'elmo': closeup(lambda: blend.make_object('elmo', classic.helmet())),
    'peitoral': closeup(lambda: blend.make_object('peitoral', torso.chest())),
    'dorsal': closeup(lambda: back_plate()),
    'cinturao': closeup(lambda: blend.make_object('cinturao', torso.belt())),
    'saiote': closeup(skirt),
    'ombreira': closeup(shoulder),
    'bracelete': closeup(lambda: blend.make_object('bracelete', limbs.bracer())),
    'manopla': closeup(lambda: blend.make_object('manopla', limbs.gauntlet())),
    'coxal': closeup(thigh),
    'perneira': closeup(greave),
    'asa': closeup(wing),
    'arco': closeup(lambda: blend.make_object('arco', weapons.bow(), sharp_deg=60)),
    'flecha': closeup(lambda: blend.make_object('flecha', weapons.arrow())),
    'estrutura': closeup(lambda: frame_object()),
    'caixa': closeup(lambda: box_object()),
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

# Assemblies baked as one: their parts stay in touch, even when a knee or an ankle turns a little.
# Everything else bakes per object (the feathers and the pauldron's cap travel too far).
TOGETHER = ('estrutura', 'perneira', 'coxal', 'saiote')

REQUIRED = ['elmo', 'peitoral', 'dorsal', 'dorsal_encaixes', 'cinturao', 'saiote', 'saiote_aba', 'saiote_placas', 'ombreira',
            'ombreira_calota', 'ombreira_lames', 'bracelete', 'manopla', 'coxal', 'coxal_joelho', 'perneira', 'asa', 'asa_raiz', 'asa_braco', 'arco', 'flecha', 'estrutura', 'caixa', 'caixa_corpo', 'caixa_tampa',
            'caixa_frente', 'estrutura_corpo', 'estrutura_pernas', 'estrutura_cauda', 'perneira_sapata',
            'perneira_tornozeleira'] + \
    [f'asa_pena{i}' for i in range(wings.FEATHERS)] + [f'asa_sec{i}' for i in range(wings.SECONDARIES)]


REQUIRED_CHILDREN = {
    'asa': [n for n in REQUIRED if n.startswith('asa_')],
    'ombreira': ['ombreira_calota', 'ombreira_lames'],
    'dorsal': ['dorsal_encaixes'],
    'saiote': ['saiote_aba', 'saiote_placas'],
    'coxal': ['coxal_joelho'],
    'perneira': ['perneira_sapata', 'perneira_tornozeleira'],
    'caixa': ['caixa_corpo', 'caixa_tampa', 'caixa_frente'],
    'estrutura': ['estrutura_corpo', 'estrutura_pernas', 'estrutura_cauda'],
}

# Registered defects of the legacy props (exact counts per stage and LOD) and the GLB node contract.
AUDIT_EXCEPTIONS = os.path.join(HERE, 'sagittarius', 'audit_exceptions.json')
GLB_CONTRACT = os.path.join(HERE, 'sagittarius', 'glb_contract.json')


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
    ak_lod.add_lod_arguments(ap)
    ap.add_argument('--only')
    ap.add_argument('--preview')
    ap.add_argument('--views', default='30:12,0:5,90:5,180:10')
    ap.add_argument('--size', type=int, default=520)
    ap.add_argument('--no-bake', action='store_true', help='skip the Cycles occlusion bake (fast drafts)')
    ap.add_argument('--deep-audit', action='store_true', help='also run the BVH checks (self-intersections, '
                    'casting intersections, coplanar overlap); without it they are reported as NOT_CHECKED')
    ap.add_argument('--absolute-audit', action='store_true', help='ignore the registered legacy exceptions '
                    '(every known defect fails: a measurement, never a publishing build)')
    ap.add_argument('--audit-dir', help='also write the audit reports (JSON) of each export into this folder')
    args = ap.parse_args(argv)
    if args.detail is not None:
        kit.DETAIL = args.detail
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
        build_and_export(names, args.out, args, lod_id='lod0')
    if args.medium:
        kit.DETAIL = args.medium_detail
        build_and_export(names, args.medium, args, lod_id='lod1')
    if args.lite:
        kit.DETAIL = args.lite_detail
        build_and_export(names, args.lite, args, lod_id='lod2')


def audit_profile(lod_id):
    """The LOD profile whose registered exceptions apply, or None for a build at another DETAIL,
    where no exception applies. (An uncompressed GLB uses the evaluated stage's counts.)"""
    prof = ak_lod.LOD_BY_ID.get(lod_id)
    if prof is None or abs(kit.DETAIL - prof.detail) > 1e-9:
        return None
    return lod_id


def _write_report(args, out, stage, rep):
    if not getattr(args, 'audit_dir', None):
        return
    os.makedirs(args.audit_dir, exist_ok=True)
    rep = {k: v for k, v in rep.items() if k not in ('objects', 'graph')}
    path = os.path.join(args.audit_dir, f'{os.path.splitext(os.path.basename(out))[0]}.{stage}.json')
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(rep, fh, indent=1, default=str)


def build_and_export(names, out, args, *, lod_id=None):
    """Builds the pieces at the kit's current DETAIL, audits (base and evaluated), bakes, exports to
    a temporary file, verifies and audits the GLB, and only then replaces `out`."""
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

    use_draco = not getattr(args, 'no_draco', False)
    deep = getattr(args, 'deep_audit', False)
    absolute = getattr(args, 'absolute_audit', False)
    exceptions = ak_policy.ExceptionTable.load(AUDIT_EXCEPTIONS)
    profile = audit_profile(lod_id)
    print(f'[audit] profile {profile or "custom (no exceptions apply)"}{" absolute" if absolute else ""}', flush=True)

    # stages 1 and 2: base and Depsgraph-evaluated geometry, hierarchy
    rep = ak_audit.audit_scene(
        list(bpy.data.objects), policy=ak_audit.AuditPolicy(check_bvh=deep, check_self_isect=deep),
        required=None if args.only else REQUIRED, expected_children=None if args.only else REQUIRED_CHILDREN,
        exceptions=exceptions, profile=profile, absolute=absolute,
    )
    rigs = perneira_hybrid.pop_rig_audits()
    for rig in rigs:
        rep['findings'] += rig['findings']
        rep['critical'] += rig['critical']
        if rig['status'] == ak_policy.FAIL:
            rep['status'] = ak_policy.FAIL
    ak_audit.print_audit_report(rep, prefix='[audit:stage1-2]')
    _write_report(args, out, 'stage12', rep)
    assert rep['status'] != ak_policy.FAIL, 'stage 1-2 audit failed:\n' + '\n'.join(rep['critical'])

    if not args.no_bake:
        bake.bake_groups(bake.groups_for(roots, TOGETHER))
    final = os.path.abspath(out)
    staged = final[:-4] + '.staged.glb' if final.lower().endswith('.glb') else final + '.staged'
    blend.export_glb(
        staged,
        draco=use_draco,
        pos_bits=getattr(args, 'draco_pos', 16),
        normal_bits=getattr(args, 'draco_normal', 12),
        color_bits=getattr(args, 'draco_color', 8),
    )
    out_size = os.path.getsize(staged)
    print(f'[export] {staged} {out_size / 1e6:.2f} MB', flush=True)
    if not args.only:
        verify_glb(staged, expect_draco=use_draco)

    # stage 3: the GLB as the site reads it, plus the node contract (pivots, parents, materials)
    contract = False
    if not args.only:
        with open(GLB_CONTRACT, encoding='utf-8') as fh:
            contract = json.load(fh)
    grep = glb_audit.audit_glb(staged, contract=contract, exceptions=exceptions,
                               profile=profile, absolute=absolute)
    if contract is False:
        print('[audit:stage3] contract NOT_CHECKED (--only build)', flush=True)
    status = glb_audit.print_glb_report(grep, prefix='[audit:stage3]')
    _write_report(args, out, 'stage3', grep)
    if status == ak_policy.FAIL:
        raise AssertionError(f'stage 3 audit failed; the rejected GLB stays at {staged}:\n' + '\n'.join(
            grep['contract_errors'] + [ak_policy.format_finding(f) for f in grep['findings'] if f['status'] == ak_policy.FAIL]))
    os.replace(staged, final)
    print(f'[export] {final} {out_size / 1e6:.2f} MB (audit {status})', flush=True)
    if not args.only and lod_id and use_draco:
        ak_lod.check_lod_budget(lod_id, total, out_size, enforce=getattr(args, 'enforce_budget', False))


if __name__ == '__main__':
    main()
