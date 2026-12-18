"""Stage 3 of the audit: the exported GLB, decoded (Draco included) and read back.

Nothing is modified. Per mesh node it measures, on the glTF data itself:
  - the topology core (topology.analyze): coincident vertices welded first, then open edges,
    non-manifold and flipped edges, closed components turned inside out (cavities excluded);
  - Draco seams with evidence (topology.match_draco_seams): only between two different
    primitives that are both declared KHR_draco_mesh_compression in the JSON AND whose decoded
    positions sit on their quantization lattice, edge against edge within (step_A + step_B) / 2
    per axis. A gap inside one primitive, or in an uncompressed GLB, is always a real opening;
  - zero-area triangles: in a primitive proven compressed they are a quantization collapse (a
    sub-step edge snapped onto one grid point, or a sliver whose sub-step height snapped flat),
    reported as a WARNING with its count. The source stages fail any degenerate triangle, so
    in a build that passed them this is the only possible origin. In an uncompressed primitive
    every zero-area triangle fails;
  - stored normals: zero length or not finite (FAIL), read from the file with the site's own
    Draco decoder (tools/qa/glb_decode_check.cjs, which also reports the quantization bits,
    origin and range of every compressed primitive: the direct proof of compression and the
    exact grid step). Blender's importer replaces zero normals, so without Node the check is
    NOT_CHECKED and compression falls back to the lattice found in the decoded positions;
  - normals against the winding (WARNING), on the imported corner normals.
Deep BVH checks do not run on the GLB and are reported as NOT_CHECKED.

It also compares the node graph with the armor's contract (glb_contract.json): node names,
parents, children, translation, rotation (quaternions, q == -q), scale and materials per node;
and, independently of the contract, checks that the transforms survive the viewer's assembly
and disassembly (identity piece roots, unit scale everywhere).
"""
import json
import math
import os
import shutil
import struct
import subprocess

import bpy
import numpy as np

from . import policy as ak_policy
from . import topology

DRACO = 'KHR_draco_mesh_compression'
DECODER = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'qa', 'glb_decode_check.cjs'))


def run_decoder(path):
    """Decoded facts of every primitive (see tools/qa/glb_decode_check.cjs), or (None, reason)."""
    node = shutil.which('node')
    if node is None:
        return None, 'node not found on PATH'
    try:
        out = subprocess.run([node, DECODER, os.path.abspath(path)], capture_output=True, text=True,
                             timeout=600, check=True)
        return json.loads(out.stdout), None
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, json.JSONDecodeError) as e:
        return None, f'decoder failed: {getattr(e, "stderr", "") or e}'


def read_gltf_json(path):
    with open(path, 'rb') as fh:
        data = fh.read(20)
        magic, _, _ = struct.unpack_from('<III', data, 0)
        if magic != 0x46546C67:
            raise ValueError(f'{path}: not a GLB file')
        length, kind = struct.unpack_from('<II', data, 12)
        if kind != 0x4E4F534A:
            raise ValueError(f'{path}: GLB must start with a JSON chunk')
        return json.loads(fh.read(length))


def node_graph(doc):
    """{name: {parent, children, translation, rotation(xyzw), scale, mesh, materials}} of a glTF."""
    nodes = doc.get('nodes', [])
    parent = {}
    for i, n in enumerate(nodes):
        for c in n.get('children', []):
            parent[c] = i
    out = {}
    for i, n in enumerate(nodes):
        name = n.get('name', f'#{i}')
        if 'matrix' in n:
            m = np.asarray(n['matrix'], dtype=np.float64).reshape(4, 4).T
            t = m[:3, 3]
            sx, sy, sz = (np.linalg.norm(m[:3, k]) for k in range(3))
            r = m[:3, :3] / np.array([sx, sy, sz])
            q = _mat_to_quat(r)
            trs = (t.tolist(), q, [sx, sy, sz])
        else:
            trs = (n.get('translation', [0, 0, 0]), n.get('rotation', [0, 0, 0, 1]), n.get('scale', [1, 1, 1]))
        mats = []
        if 'mesh' in n:
            for p in doc['meshes'][n['mesh']]['primitives']:
                mats.append(doc['materials'][p['material']]['name'] if 'material' in p else None)
        out[name] = {
            'parent': nodes[parent[i]].get('name') if i in parent else None,
            'children': sorted(nodes[c].get('name', f'#{c}') for c in n.get('children', [])),
            'translation': [float(x) for x in trs[0]],
            'rotation': [float(x) for x in trs[1]],
            'scale': [float(x) for x in trs[2]],
            'mesh': 'mesh' in n,
            'materials': sorted(m for m in mats if m is not None),
        }
    return out


def _mat_to_quat(r):
    w = math.sqrt(max(0.0, 1 + r[0, 0] + r[1, 1] + r[2, 2])) / 2
    x = math.copysign(math.sqrt(max(0.0, 1 + r[0, 0] - r[1, 1] - r[2, 2])) / 2, r[2, 1] - r[1, 2])
    y = math.copysign(math.sqrt(max(0.0, 1 - r[0, 0] + r[1, 1] - r[2, 2])) / 2, r[0, 2] - r[2, 0])
    z = math.copysign(math.sqrt(max(0.0, 1 - r[0, 0] - r[1, 1] + r[2, 2])) / 2, r[1, 0] - r[0, 1])
    return [x, y, z, w]


def quat_angle_xyzw(a, b):
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    a = a / max(np.linalg.norm(a), 1e-300)
    b = b / max(np.linalg.norm(b), 1e-300)
    return 2.0 * math.acos(min(1.0, abs(float(np.dot(a, b)))))


def check_contract(graph, contract, *, pos_tol=1e-5, angle_tol=math.radians(0.01), scale_tol=1e-5):
    """Errors (blocking) where the node graph departs from the contract. A missing contract is an
    error, never a silent pass."""
    if contract is None:
        return ['contract: no contract given (glb_contract.json); pivots and hierarchy were not verified']
    errors = []
    for name, ref in contract['nodes'].items():
        n = graph.get(name)
        if n is None:
            errors.append(f'contract: node {name} missing')
            continue
        if n['parent'] != ref['parent']:
            errors.append(f'contract: {name} parent {ref["parent"]} -> {n["parent"]}')
        if n['children'] != ref['children']:
            errors.append(f'contract: {name} children changed: -{sorted(set(ref["children"]) - set(n["children"]))} '
                          f'+{sorted(set(n["children"]) - set(ref["children"]))}')
        d = max(abs(a - b) for a, b in zip(n['translation'], ref['translation']))
        if d > pos_tol:
            errors.append(f'contract: {name} moved {d * 1000:.3f} mm')
        ang = quat_angle_xyzw(n['rotation'], ref['rotation'])
        if ang > angle_tol:
            errors.append(f'contract: {name} rotated {math.degrees(ang):.3f} deg')
        ds = max(abs(a - b) for a, b in zip(n['scale'], ref['scale']))
        if ds > scale_tol:
            errors.append(f'contract: {name} scale changed by {ds:.6f}')
        if n['mesh'] != ref['mesh']:
            errors.append(f'contract: {name} mesh {"gained" if n["mesh"] else "lost"}')
        if n['materials'] != ref['materials']:
            errors.append(f'contract: {name} materials {ref["materials"]} -> {n["materials"]}')
    extra = sorted(set(graph) - set(contract['nodes']))
    if extra:
        errors.append(f'contract: unexpected nodes {extra}')
    return errors


def check_disassembly(graph, *, pos_tol=1e-6, angle_tol=math.radians(0.01), scale_tol=1e-6):
    """Errors where a node's transform cannot survive the viewer's assembly and disassembly,
    whatever the reference says: the viewer resets every piece root to the identity when it clones
    it (detailed.ts cloneNode), so a root transform would be silently lost, and it mirrors the
    right side and animates the articulated children assuming unit scale everywhere."""
    errors = []
    for name, n in sorted(graph.items()):
        if n['parent'] is None:
            moved = max(abs(x) for x in n['translation']) > pos_tol
            turned = quat_angle_xyzw(n['rotation'], [0, 0, 0, 1]) > angle_tol
            if moved or turned:
                errors.append(f'disassembly: root {name} carries a transform the viewer discards '
                              f'(translation {n["translation"]}, rotation {n["rotation"]})')
        if any(abs(x - 1.0) > scale_tol for x in n['scale']):
            errors.append(f'disassembly: {name} has scale {n["scale"]}; the viewer mirrors and animates with unit scale')
    return errors


def write_contract(graph, path, note=''):
    doc = {'note': note, 'nodes': graph}
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(doc, fh, indent=1, sort_keys=True)
        fh.write('\n')


def _mesh_arrays(ob):
    me = ob.data
    me.calc_loop_triangles()
    nv, nt = len(me.vertices), len(me.loop_triangles)
    co = np.empty(nv * 3)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    tri = np.empty(nt * 3, dtype=np.int64)
    me.loop_triangles.foreach_get('vertices', tri)
    tri = tri.reshape(-1, 3)
    loops = np.empty(nt * 3, dtype=np.int64)
    me.loop_triangles.foreach_get('loops', loops)
    loops = loops.reshape(-1, 3)
    tpoly = np.empty(nt, dtype=np.int64)
    me.loop_triangles.foreach_get('polygon_index', tpoly)
    pmat = np.empty(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get('material_index', pmat)
    ln = np.empty(len(me.loops) * 3)
    if hasattr(me, 'corner_normals'):
        me.corner_normals.foreach_get('vector', ln)
    else:
        me.loops.foreach_get('normal', ln)
    return co, tri, loops, pmat[tpoly] if nt else np.zeros(0, np.int64), ln.reshape(-1, 3)


def inspect_node(ob, primitives, *, allow_open=False, decoded=None):
    """Measures one imported mesh node. primitives: [{'material': name, 'draco': bool}] in glTF order;
    decoded: this node's records from glb_decode_check.cjs (same order), or None."""
    co, tri, loops, tslot, ln = _mesh_arrays(ob)
    row = {'node': ob.name, 'tris': len(tri), 'verts': len(co)}
    if not len(tri):
        row.update(empty=True)
        return row
    slot_names = [m.name if m else None for m in ob.data.materials]
    prim_of_slot = {}
    for si, sname in enumerate(slot_names):
        for pi, p in enumerate(primitives):
            if p['material'] == sname or (sname and p['material'] and sname.split('.')[0] == p['material']):
                prim_of_slot[si] = pi
    tprim = np.array([prim_of_slot.get(int(s), -1) for s in tslot], np.int64)

    # compression evidence per primitive
    group_step = {}
    evidence = []
    unproven = 0
    for pi, p in enumerate(primitives):
        sel = np.unique(tri[tprim == pi])
        ev = {'primitive': pi, 'material': p['material'], 'draco': p['draco'], 'bits': None, 'step_mm': None}
        dec = decoded[pi] if decoded is not None and pi < len(decoded) else None
        q = (dec or {}).get('quant', {}).get('POSITION') if p['draco'] else None
        if q and q.get('bits'):
            # proof from the Draco stream itself: bits and range give the exact grid step
            step = float(q['range']) / (2 ** int(q['bits']) - 1)
            ev.update(bits=int(q['bits']), step_mm=round(step * 1000, 6), source='draco-stream')
            group_step[pi] = step
        elif p['draco'] and len(sel):
            bits, step, frac, resolvable = topology.lattice_evidence(co[sel])
            ev.update(bits=bits, step_mm=round(step * 1000, 6), on_lattice=round(frac, 4),
                      resolvable=resolvable, source='lattice')
            if bits is not None or not resolvable:
                # not resolvable: the step is under float32 noise, so the copies cannot drift apart
                group_step[pi] = step
            else:
                unproven += 1
        evidence.append(ev)

    weld = topology.exact_weld(co)
    pairs, seam_edges, seam_flips = topology.match_draco_seams(co, tri, tprim, group_step, weld=weld)
    topo, detail = topology.analyze(co, tri, seam_pairs=pairs, weld=weld)

    # zero-area triangles: a quantization collapse only inside a primitive proven compressed
    area2 = topology.triangle_areas(co, tri)[0]
    degen = np.flatnonzero(area2 < 2e-12)
    proven = np.fromiter(group_step, np.int64) if group_step else np.zeros(0, np.int64)
    collapse = int(np.isin(tprim[degen], proven).sum())

    corner_n = ln[loops]
    if decoded is not None:
        zero_normals = sum((d.get('normals') or {}).get('zero', 0) + (d.get('normals') or {}).get('nonfinite', 0)
                           for d in decoded)
        short_normals = sum((d.get('normals') or {}).get('short', 0) for d in decoded)
    else:
        zero_normals = short_normals = None
    fn = topology.triangle_areas(co, tri)[1]
    dots = np.einsum('tcj,tj->tc', corner_n, fn)
    against = int(((dots < -0.2) & (area2 >= 2e-12)[:, None]).sum())
    ext = float((co.max(0) - co.min(0)).max())

    row.update(
        empty=False,
        materials=sorted(p['material'] for p in primitives if p['material']),
        draco_primitives=sum(1 for p in primitives if p['draco']),
        unproven_compression=unproven,
        split_open_edges=None,
        open_edges=0 if allow_open else topo['open_edges'],
        draco_seam_edges=int(seam_edges),
        seam_orientation_mismatches=int(seam_flips),
        nonmanifold_edges=topo['nonmanifold_edges'],
        flipped_edges=topo['flipped_edges'],
        inverted_components=topo['inverted_components'],
        cavities=topo['cavities'],
        loose_verts=topo['loose_verts'],
        degenerate_tris=int(len(degen) - collapse),
        quantization_collapse=int(collapse),
        zero_normals=zero_normals,
        short_normals=short_normals,
        normal_vs_winding=against,
        extent_m=round(ext, 4),
        evidence=evidence,
    )
    # boundary edges before any weld, as the importer sees the split vertices (reference only)
    elo_raw = topology.edge_table(tri)[2]
    row['split_open_edges'] = int((elo_raw == 1).sum())
    return row


def glb_metrics(row):
    if row.get('empty'):
        return {'empty_mesh': 1}
    return {
        'empty_mesh': 0,
        'open_edges': row['open_edges'],
        'nonmanifold_edges': row['nonmanifold_edges'],
        'flipped_edges': row['flipped_edges'],
        'inverted_components': row['inverted_components'],
        'loose_geometry': row['loose_verts'],
        'degenerate_tris': row['degenerate_tris'],
        'null_normals': row['zero_normals'],
        'quantization_collapse': row['quantization_collapse'],
        'unproven_compression': row['unproven_compression'],
        'normal_vs_winding': row['normal_vs_winding'],
        'self_intersections': None,
        'suspicious_intersections': None,
        'coplanar_mm2': None,
    }


def audit_glb(path, *, contract=None, exceptions=None, profile=None, absolute=False,
              allowed_open_nodes=(), reset=True, verbose=True):
    """Imports `path` into an empty scene and audits it. Returns the report dict.

    contract: dict loaded from glb_contract.json (None reports a blocking contract error unless
    contract is False, which skips the contract on purpose, e.g. for synthetic test meshes)."""
    doc = read_gltf_json(path)
    graph = node_graph(doc)
    prims_by_node = {}
    for n in doc.get('nodes', []):
        if 'mesh' in n:
            prims_by_node[n.get('name')] = [
                {'material': doc['materials'][p['material']]['name'] if 'material' in p else None,
                 'draco': DRACO in p.get('extensions', {})}
                for p in doc['meshes'][n['mesh']]['primitives']]
    decoded, decoder_note = run_decoder(path)
    if reset:
        bpy.ops.wm.read_factory_settings(use_empty=True)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(path))
    objs = [o for o in bpy.data.objects if o not in before]

    # without any compression the GLB must match the evaluated source exactly: borrow its counts
    compressed = any(p['draco'] for prims in prims_by_node.values() for p in prims)
    limit_stage = None if compressed else 'evaluated'
    rows = []
    findings = []
    for ob in sorted(objs, key=lambda o: o.name):
        if ob.type != 'MESH':
            continue
        prims = prims_by_node.get(ob.name)
        if prims is None:
            prims = prims_by_node.get(ob.name.rsplit('.', 1)[0], [])
        dec = None
        if decoded is not None:
            dec = decoded['nodes'].get(ob.name) or decoded['nodes'].get(ob.name.rsplit('.', 1)[0])
        row = inspect_node(ob, prims, allow_open=ob.name in allowed_open_nodes, decoded=dec)
        rows.append(row)
        findings += ak_policy.evaluate_node(ob.name, 'glb', glb_metrics(row), exceptions=exceptions,
                                            profile=profile, absolute=absolute, limit_stage=limit_stage)
        if verbose and not row.get('empty'):
            print(f"{row['node']:28s} {row['tris']:>9,} tris  open {row['open_edges']:>4,}  "
                  f"seam {row['draco_seam_edges']:>5,}  nonman {row['nonmanifold_edges']:>4,}  "
                  f"flip {row['flipped_edges']:>4,}  inv {row['inverted_components']:>2}  "
                  f"degen {row['degenerate_tris']:>3}  collapse {row['quantization_collapse']:>3}  "
                  f"zeroN {'n/c' if row['zero_normals'] is None else row['zero_normals']:>3}  "
                  f"N-vs-wind {row['normal_vs_winding']:>5}", flush=True)
        elif verbose:
            print(f"{row['node']:28s} EMPTY MESH", flush=True)

    contract_errors = [] if contract is False else check_contract(graph, contract) + check_disassembly(graph)
    status, counts = ak_policy.summarize(findings)
    if contract_errors:
        status = ak_policy.FAIL
    keys = ('tris', 'open_edges', 'draco_seam_edges', 'nonmanifold_edges', 'flipped_edges',
            'inverted_components', 'loose_verts', 'degenerate_tris', 'quantization_collapse',
            'zero_normals', 'normal_vs_winding', 'unproven_compression')
    totals = {k: sum(r.get(k, 0) or 0 for r in rows) for k in keys}
    return {
        'file': os.path.basename(path),
        'profile': profile,
        'limits_from': limit_stage or 'glb',
        'absolute': absolute,
        'status': status,
        'status_counts': counts,
        'totals': totals,
        'contract_errors': contract_errors,
        'contract_skipped': contract is False,
        'decoder': decoder_note or 'ok',
        'findings': findings,
        'nodes': rows,
        'graph': graph,
    }


def print_glb_report(rep, prefix='[glb-audit]'):
    print(f'{prefix} {rep["file"]} profile={rep["profile"]} decoder={rep["decoder"]} totals {rep["totals"]}', flush=True)
    for e in rep['contract_errors']:
        print(f'{prefix} FAIL {e}', flush=True)
    ak_policy.print_findings(rep['findings'], prefix=prefix + '[geometry]')
    contract = 'FAIL' if rep['contract_errors'] else ('NOT_CHECKED' if rep.get('contract_skipped') else 'PASS')
    print(f'{prefix} overall {rep["status"]} (geometry + contract {contract})', flush=True)
    return rep['status']
