"""Regression suite of the geometry auditor (control meshes of the independent review, 727cf71).

    blender -b --factory-startup --python-exit-code 1 -P tools/blender/tests/test_audit.py [-- -k name]

Positive cases (the defect must be caught) and negative cases (valid geometry must pass) for the
three stages: base/evaluated Blender meshes, and exported GLBs with and without Draco. Every GLB
case is written to a temporary folder and audited exactly as the build audits its output.
"""
import json
import math
import os
import struct
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Quaternion, Vector  # noqa: E402

from armorkit import audit, blend, glb_audit, policy, topology  # noqa: E402

TMP = tempfile.mkdtemp(prefix='armor-audit-')
SLOTS = ('gold', 'inner', 'trim', 'pale', 'dark', 'gem')
CUBE_V = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
CUBE_F = [(0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)]


# ---------------------------------------------------------------- builders

def mesh_obj(name, verts, faces, face_mats=None, mats=('gold',)):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    for m in mats:
        me.materials.append(blend.material(m))
    if face_mats is not None:
        me.polygons.foreach_set('material_index', list(face_mats))
        me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def sphere(r=0.3, seg=32, rings=16, center=(0.0, 0.0, 0.0)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    bm.verts.index_update()
    verts = [tuple(v.co + Vector(center)) for v in bm.verts]
    faces = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    return verts, faces


def hemispheres(verts, faces, cz=0.0):
    """Material index per face: 1 above the equator, 0 below."""
    return [1 if np.mean([verts[i][2] for i in f]) > cz else 0 for f in faces]


def rip(verts, faces, delta, cz=0.0):
    """Opens a crack of `delta` (m) along the equator: the upper faces get their own copy of the
    equator ring, raised by delta."""
    verts = [list(v) for v in verts]
    ring = {i for i, v in enumerate(verts) if abs(v[2] - cz) < 1e-9}
    copy = {}
    for i in sorted(ring):
        copy[i] = len(verts)
        verts.append([verts[i][0], verts[i][1], verts[i][2] + delta])
    up = hemispheres(verts, faces, cz)
    out = [tuple(copy.get(i, i) if up[k] else i for i in f) for k, f in enumerate(faces)]
    return verts, out


def flip(faces, mask=None):
    return [tuple(reversed(f)) if (mask is None or mask[k]) else tuple(f) for k, f in enumerate(faces)]


def finding(rep, node, check, stage='evaluated'):
    for f in rep['findings']:
        if f['node'] == node and f['check'] == check and f['stage'] == stage:
            return f
    raise AssertionError(f'no finding {node}/{check}/{stage}')


def export(path, draco):
    blend.export_glb(path, draco=draco)
    return path


def audit_file(path, **kw):
    kw.setdefault('contract', False)
    kw.setdefault('verbose', False)
    return glb_audit.audit_glb(path, **kw)


def write_glb(path, nodes):
    """Minimal uncompressed GLB writer for cases the Blender exporter would clean up.
    nodes: [(name, positions (n, 3), triangles (m, 3), normals (n, 3) or None, material)]."""
    bin_parts, views, accessors, meshes, gltf_nodes, mats = [], [], [], [], [], []
    offset = 0

    def add(data, target):
        nonlocal offset
        raw = data.tobytes()
        pad = (-len(raw)) % 4
        bin_parts.append(raw + b'\0' * pad)
        views.append({'buffer': 0, 'byteOffset': offset, 'byteLength': len(raw), 'target': target})
        offset += len(raw) + pad
        return len(views) - 1

    for name, pos, tri, nrm, mat in nodes:
        pos = np.asarray(pos, np.float32)
        tri = np.asarray(tri, np.uint32).reshape(-1)
        if mat not in mats:
            mats.append(mat)
        attrs = {}
        v = add(pos, 34962)
        accessors.append({'bufferView': v, 'componentType': 5126, 'count': len(pos), 'type': 'VEC3',
                          'min': pos.min(0).tolist(), 'max': pos.max(0).tolist()})
        attrs['POSITION'] = len(accessors) - 1
        if nrm is not None:
            v = add(np.asarray(nrm, np.float32), 34962)
            accessors.append({'bufferView': v, 'componentType': 5126, 'count': len(pos), 'type': 'VEC3'})
            attrs['NORMAL'] = len(accessors) - 1
        v = add(tri, 34963)
        accessors.append({'bufferView': v, 'componentType': 5125, 'count': len(tri), 'type': 'SCALAR'})
        meshes.append({'name': name, 'primitives': [{'attributes': attrs, 'indices': len(accessors) - 1,
                                                     'material': mats.index(mat)}]})
        gltf_nodes.append({'name': name, 'mesh': len(meshes) - 1})
    binary = b''.join(bin_parts)
    doc = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': list(range(len(gltf_nodes)))}],
           'nodes': gltf_nodes, 'meshes': meshes, 'accessors': accessors, 'bufferViews': views,
           'buffers': [{'byteLength': len(binary)}], 'materials': [{'name': m} for m in mats]}
    js = json.dumps(doc).encode()
    js += b' ' * ((-len(js)) % 4)
    with open(path, 'wb') as fh:
        fh.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(binary)))
        fh.write(struct.pack('<II', len(js), 0x4E4F534A) + js)
        fh.write(struct.pack('<II', len(binary), 0x004E4942) + binary)
    return path


# ---------------------------------------------------------------- stages 1 and 2 (Blender)

class BlenderStages(unittest.TestCase):
    def setUp(self):
        blend.reset()

    def scene(self, objs, deep=False, required=None, **kw):
        return audit.audit_scene(objs, policy=audit.AuditPolicy(check_bvh=deep, check_self_isect=deep),
                                 required=required, **kw)

    def test_closed_cube_passes(self):
        ob = mesh_obj('cubo', CUBE_V, CUBE_F)
        rep = self.scene([ob])
        self.assertEqual(rep['status'], policy.PASS, rep['critical'])

    def test_inverted_closed_cube_fails_also_with_materials(self):
        for mats in ((('gold',), None), (SLOTS, list(range(6)))):
            blend.reset()
            ob = mesh_obj('cubo', CUBE_V, flip(CUBE_F), face_mats=mats[1], mats=mats[0])
            rep = self.scene([ob])
            f = finding(rep, 'cubo', 'inverted_components')
            self.assertEqual((f['value'], f['status']), (1, policy.FAIL))

    def test_one_reversed_face_fails(self):
        ob = mesh_obj('cubo', CUBE_V, flip(CUBE_F, [0, 0, 0, 0, 0, 1]), face_mats=list(range(6)), mats=SLOTS)
        f = finding(self.scene([ob]), 'cubo', 'flipped_edges')
        self.assertEqual((f['value'], f['status']), (4, policy.FAIL))

    def test_real_opening_fails_and_marked_open_shell_passes(self):
        ob = mesh_obj('cubo', CUBE_V, CUBE_F[:-1])
        f = finding(self.scene([ob]), 'cubo', 'open_edges')
        self.assertEqual((f['value'], f['status']), (4, policy.FAIL))
        audit.mark_open_shell(ob)
        self.assertEqual(finding(self.scene([ob]), 'cubo', 'open_edges')['status'], policy.PASS)

    def test_empty_required_mesh_fails(self):
        ob = mesh_obj('elmo', [], [])
        rep = self.scene([ob], required=['elmo'])
        f = finding(rep, 'elmo', 'empty_mesh', 'base')
        self.assertEqual(f['status'], policy.FAIL)
        self.assertEqual(rep['status'], policy.FAIL)

    def test_degenerate_face_fails(self):
        v = CUBE_V + [(2, 0, 0), (3, 0, 0), (4, 0, 0)]
        ob = mesh_obj('cubo', v, CUBE_F + [(8, 9, 10)])
        f = finding(self.scene([ob]), 'cubo', 'degenerate_tris')
        self.assertEqual((f['value'], f['status']), (1, policy.FAIL))

    def test_loose_vertex_fails(self):
        ob = mesh_obj('cubo', CUBE_V + [(5, 5, 5)], CUBE_F)
        self.assertEqual(finding(self.scene([ob]), 'cubo', 'loose_geometry')['status'], policy.FAIL)

    def test_unwelded_duplicates_warn_and_still_close(self):
        verts, faces = [], []
        for q in CUBE_F:
            faces.append(tuple(range(len(verts), len(verts) + 4)))
            verts += [CUBE_V[i] for i in q]
        rep = self.scene([mesh_obj('cubo', verts, faces)])
        self.assertEqual(finding(rep, 'cubo', 'duplicate_verts')['status'], policy.WARNING)
        self.assertEqual(finding(rep, 'cubo', 'open_edges')['value'], 0)
        self.assertEqual(finding(rep, 'cubo', 'inverted_components')['value'], 0)

    def test_disconnected_components_with_distinct_orientations(self):
        v = CUBE_V + [(x + 3, y, z) for x, y, z in CUBE_V]
        ob = mesh_obj('par', v, CUBE_F + [tuple(i + 8 for i in f) for f in flip(CUBE_F)])
        f = finding(self.scene([ob]), 'par', 'inverted_components')
        self.assertEqual((f['value'], f['status']), (1, policy.FAIL))
        # an inward-facing surface inside a solid is a cavity, not an inverted solid
        blend.reset()
        v = CUBE_V + [(0.3 + 0.4 * x, 0.3 + 0.4 * y, 0.3 + 0.4 * z) for x, y, z in CUBE_V]
        ob = mesh_obj('oco', v, CUBE_F + [tuple(i + 8 for i in f) for f in flip(CUBE_F)])
        rep = self.scene([ob])
        self.assertEqual(finding(rep, 'oco', 'inverted_components')['status'], policy.PASS)
        self.assertEqual(rep['objects'][0]['evaluated']['cavities'], 1)

    def test_crossing_triangles_in_separate_components(self):
        v = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0.1, 0.1, -1), (0.1, 0.1, 1), (0.1, 0.5, 0)]
        ob = mesh_obj('cruz', v, [(0, 1, 2), (3, 4, 5)])
        rep = self.scene([ob], deep=True)
        f = finding(rep, 'cruz', 'suspicious_intersections')
        self.assertEqual((f['value'], f['status']), (1, policy.WARNING))
        self.assertGreater(rep['objects'][0]['evaluated']['casting_intersections'], 0)
        rep = self.scene([ob], deep=False)
        for check in policy.DEEP_CHECKS:
            self.assertEqual(finding(rep, 'cruz', check)['status'], policy.NOT_CHECKED)
        self.assertIsNone(rep['summary']['self_intersections'])

    def test_self_intersection_inside_one_component(self):
        # a strip folded back through itself: one connected surface, two crossing quads
        v = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0.5, 1.5, -0.5), (0.5, 1.5, 0.5),
             (0.5, 0.5, 0.5), (0.5, 0.5, -0.5)]
        ob = mesh_obj('dobra', v, [(0, 1, 2, 3), (3, 2, 5, 4), (4, 5, 6, 7)])
        f = finding(self.scene([ob], deep=True), 'dobra', 'self_intersections')
        self.assertGreater(f['value'], 0)
        self.assertEqual(f['status'], policy.WARNING)

    def test_valid_multi_material_geometry_passes(self):
        v, fc = sphere()
        ob = mesh_obj('esfera', v, fc, face_mats=hemispheres(v, fc), mats=('gold', 'inner'))
        rep = self.scene([ob], deep=True)
        self.assertEqual(rep['status'], policy.PASS, rep['critical'] + rep['warnings'])


# ---------------------------------------------------------------- stage 3 (GLB)

class GlbStage(unittest.TestCase):
    def setUp(self):
        blend.reset()

    def glb(self, name, verts, faces, face_mats=None, mats=('gold', 'inner'), draco=False):
        blend.reset()
        mesh_obj(name, verts, faces, face_mats=face_mats, mats=mats)
        path = os.path.join(TMP, f'{name}-{"draco" if draco else "raw"}.glb')
        return audit_file(export(path, draco))

    def row(self, rep, name):
        return next(r for r in rep['nodes'] if r['node'] == name)

    def test_multi_material_sphere_passes_without_and_with_draco(self):
        v, fc = sphere()
        for draco in (False, True):
            rep = self.glb('esfera', v, fc, hemispheres(v, fc), draco=draco)
            self.assertEqual(rep['status'], policy.PASS, [policy.format_finding(f) for f in rep['findings']
                                                         if f['status'] != policy.PASS])
            r = self.row(rep, 'esfera')
            self.assertEqual(r['open_edges'], 0)
            if draco:
                self.assertEqual(r['unproven_compression'], 0)
                self.assertTrue(all(e['bits'] == 16 for e in r['evidence']), r['evidence'])
            else:
                self.assertEqual(r['draco_seam_edges'], 0)

    def test_draco_seams_are_proven_not_assumed(self):
        # off-grid sphere: the gold/inner copies of the equator land on two different grids
        v, fc = sphere(r=0.2731, center=(0.0123, -0.0457, 0.0311))
        rep = self.glb('esfera', v, fc, hemispheres(v, fc, 0.0311), draco=True)
        r = self.row(rep, 'esfera')
        self.assertEqual(r['open_edges'], 0)
        self.assertGreater(r['draco_seam_edges'], 0)
        self.assertEqual(r['seam_orientation_mismatches'], 0)

    def test_without_the_decoder_seams_need_the_lattice_and_normals_are_not_checked(self):
        v, fc = sphere(r=0.2731, center=(0.0123, -0.0457, 0.0311))
        saved = glb_audit.run_decoder
        glb_audit.run_decoder = lambda path: (None, 'disabled for the test')
        try:
            rep = self.glb('esfera', v, fc, hemispheres(v, fc, 0.0311), draco=True)
        finally:
            glb_audit.run_decoder = saved
        r = self.row(rep, 'esfera')
        self.assertEqual(r['open_edges'], 0)
        self.assertTrue(all(e['source'] == 'lattice' and e['bits'] == 16 for e in r['evidence']), r['evidence'])
        self.assertEqual(finding(rep, 'esfera', 'null_normals', 'glb')['status'], policy.NOT_CHECKED)

    def test_hairline_crack_in_one_material_is_real_without_and_with_draco(self):
        v, fc = rip(*sphere(), 4e-5)
        for draco in (False, True):
            r = self.row(self.glb('fresta', v, fc, mats=('gold',), draco=draco), 'fresta')
            self.assertEqual(r['open_edges'], 64, f'draco={draco}')
            self.assertEqual(r['draco_seam_edges'], 0)

    def test_hairline_crack_across_materials_with_draco_is_real(self):
        v, fc = rip(*sphere(), 4e-5)
        rep = self.glb('fresta', v, fc, hemispheres(v, fc), draco=True)
        f = finding(rep, 'fresta', 'open_edges', 'glb')
        self.assertEqual((f['value'], f['status']), (64, policy.FAIL))

    def test_two_millimetre_gap_fails(self):
        v, fc = rip(*sphere(), 2e-3)
        for draco in (False, True):
            f = finding(self.glb('vao', v, fc, hemispheres(v, fc), draco=draco), 'vao', 'open_edges', 'glb')
            self.assertEqual((f['value'], f['status']), (64, policy.FAIL))

    def test_inverted_closed_surface_split_by_materials_fails(self):
        v, fc = sphere()
        for draco in (False, True):
            rep = self.glb('invertida', v, flip(fc), hemispheres(v, fc), draco=draco)
            f = finding(rep, 'invertida', 'inverted_components', 'glb')
            self.assertEqual((f['value'], f['status']), (1, policy.FAIL), f'draco={draco}')

    def test_inconsistent_orientation_across_materials_fails(self):
        v, fc = sphere()
        up = hemispheres(v, fc)
        for draco in (False, True):
            rep = self.glb('meia', v, flip(fc, up), up, draco=draco)
            f = finding(rep, 'meia', 'flipped_edges', 'glb')
            self.assertEqual(f['status'], policy.FAIL, f'draco={draco}')
            self.assertEqual(f['value'], 32)

    def test_disconnected_components_with_distinct_orientations(self):
        v1, f1 = sphere()
        v2, f2 = sphere(center=(1.0, 0.0, 0.0))
        v = v1 + v2
        fc = f1 + [tuple(i + len(v1) for i in f) for f in flip(f2)]
        mats = hemispheres(v1, f1) + hemispheres(v2, f2)
        for draco in (False, True):
            rep = self.glb('duas', v, fc, mats, draco=draco)
            self.assertEqual(finding(rep, 'duas', 'inverted_components', 'glb')['value'], 1, f'draco={draco}')

    def test_degenerate_and_zero_normals_in_uncompressed_glb_fail(self):
        pos = np.array(CUBE_V + [(2, 0, 0), (3, 0, 0), (4, 0, 0)], float)
        tri = [t for a, b, c, d in CUBE_F for t in ((a, b, c), (a, c, d))] + [(8, 9, 10)]
        nrm = np.tile([0.0, 0.0, 1.0], (len(pos), 1))
        nrm[0] = 0.0
        rep = audit_file(write_glb(os.path.join(TMP, 'degenerado.glb'), [('cubo', pos, tri, nrm, 'gold')]))
        self.assertEqual(finding(rep, 'cubo', 'degenerate_tris', 'glb')['status'], policy.FAIL)
        self.assertEqual(finding(rep, 'cubo', 'quantization_collapse', 'glb')['value'], 0)
        self.assertEqual(finding(rep, 'cubo', 'null_normals', 'glb')['status'], policy.FAIL)

    def test_deep_checks_are_not_checked_in_the_glb(self):
        v, fc = sphere()
        rep = self.glb('esfera', v, fc, hemispheres(v, fc))
        for check in policy.DEEP_CHECKS:
            self.assertEqual(finding(rep, 'esfera', check, 'glb')['status'], policy.NOT_CHECKED)

    def test_allowed_open_shell_in_glb(self):
        verts, faces = sphere()
        faces = [f for f in faces if np.mean([verts[i][2] for i in f]) > 0]
        blend.reset()
        mesh_obj('casca', verts, faces)
        path = export(os.path.join(TMP, 'casca.glb'), False)
        self.assertEqual(finding(audit_file(path), 'casca', 'open_edges', 'glb')['status'], policy.FAIL)
        self.assertEqual(finding(audit_file(path, allowed_open_nodes={'casca'}), 'casca', 'open_edges', 'glb')['status'],
                         policy.PASS)


# ---------------------------------------------------------------- policy

class Policy(unittest.TestCase):
    TABLE = {'legacy_nodes': ['caixa_frente'], 'exceptions': [
        {'node': 'caixa_frente', 'check': 'flipped_edges', 'reason': 'legacy relief',
         'limits': {'glb': {'lod0': 186}}}]}

    def table(self):
        return policy.ExceptionTable(self.TABLE['legacy_nodes'], self.TABLE['exceptions'])

    def status(self, value, node='caixa_frente', profile='lod0', absolute=False, stage='glb'):
        fs = policy.evaluate_node(node, stage, {'flipped_edges': value}, exceptions=self.table(),
                                  profile=profile, absolute=absolute)
        return [f['status'] for f in fs]

    def test_exact_count_is_a_known_exception(self):
        self.assertEqual(self.status(186), [policy.KNOWN_EXCEPTION])

    def test_one_more_fails(self):
        self.assertEqual(self.status(187), [policy.FAIL])

    def test_fewer_asks_to_lower_the_limit(self):
        self.assertEqual(sorted(self.status(150)), sorted([policy.WARNING, policy.KNOWN_EXCEPTION]))
        self.assertEqual(sorted(self.status(0)), sorted([policy.WARNING, policy.PASS]))

    def test_exception_is_specific(self):
        self.assertEqual(self.status(186, profile='lod1'), [policy.FAIL])
        self.assertEqual(self.status(186, stage='evaluated'), [policy.FAIL])
        self.assertEqual(self.status(186, node='caixa_corpo'), [policy.FAIL])
        self.assertEqual(self.status(186, absolute=True), [policy.FAIL])

    def test_uncompressed_glb_borrows_the_evaluated_counts(self):
        table = policy.ExceptionTable(['caixa_frente'], [{'node': 'caixa_frente', 'check': 'flipped_edges',
                                                          'reason': 'legacy', 'limits': {'evaluated': {'lod0': 186}}}])
        st = lambda v: sorted(f['status'] for f in policy.evaluate_node(
            'caixa_frente', 'glb', {'flipped_edges': v}, exceptions=table, profile='lod0', limit_stage='evaluated'))
        self.assertEqual(st(186), [policy.KNOWN_EXCEPTION])
        self.assertEqual(st(150), [policy.KNOWN_EXCEPTION])  # borrowed: no 'lower it' warning
        self.assertEqual(st(187), [policy.FAIL])

    def test_invalid_tables_are_rejected(self):
        with self.assertRaises(ValueError):
            policy.ExceptionTable(['flecha'], [{'node': 'peitoral', 'check': 'open_edges', 'reason': 'x',
                                                 'limits': {'glb': {'lod0': 1}}}])
        with self.assertRaises(ValueError):
            policy.ExceptionTable(['flecha'], [{'node': 'flecha', 'check': 'normal_vs_winding', 'reason': 'x',
                                                 'limits': {'glb': {'lod0': 1}}}])
        with self.assertRaises(ValueError):
            policy.ExceptionTable(['flecha'], [{'node': 'flecha', 'check': 'open_edges', 'reason': '',
                                                 'limits': {'glb': {'lod0': 1}}}])

    def test_not_checked_is_never_zero(self):
        fs = policy.evaluate_node('x', 'glb', {'self_intersections': None})
        self.assertEqual((fs[0]['status'], fs[0]['value']), (policy.NOT_CHECKED, None))

    def test_project_table_is_valid(self):
        path = os.path.join(os.path.dirname(HERE), 'sagittarius', 'audit_exceptions.json')
        if os.path.exists(path):
            policy.ExceptionTable.load(path)


# ---------------------------------------------------------------- pivots and hierarchy

class Hierarchy(unittest.TestCase):
    def setUp(self):
        blend.reset()
        self.root = blend.empty('perneira')
        self.foot = mesh_obj('perneira_sapata', CUBE_V, CUBE_F)
        self.foot.parent = self.root
        self.foot.location = (0, 0, -0.42)
        self.foot.rotation_mode = 'QUATERNION'
        self.foot.rotation_quaternion = Quaternion((1, 0, 0), math.radians(30))
        bpy.context.view_layer.update()
        self.objs = [self.root, self.foot]
        self.ref = audit.capture_hierarchy(self.objs)

    def errors(self):
        return audit.audit_hierarchy(self.objs, pivot_baseline=self.ref)[0]

    def test_unchanged_passes(self):
        self.assertEqual(self.errors(), [])

    def test_negated_quaternion_is_the_same_rotation(self):
        self.foot.rotation_quaternion = -self.foot.rotation_quaternion
        self.assertEqual(self.errors(), [])

    def test_foot_shift_fails(self):
        self.foot.location.z += 0.10
        self.assertTrue(any('location shifted' in e for e in self.errors()))

    def test_half_turn_fails_in_quaternion_mode(self):
        self.foot.rotation_quaternion = self.foot.rotation_quaternion @ Quaternion((0, 1, 0, 0))
        self.assertTrue(any('rotation shifted' in e for e in self.errors()))

    def test_scale_fails(self):
        self.foot.scale = (1.0, 1.0, 1.01)
        self.assertTrue(any('scale shifted' in e for e in self.errors()))

    def test_renamed_or_reparented_node_fails(self):
        self.foot.name = 'pe'
        self.assertTrue(any('disappeared' in e for e in self.errors()))
        self.foot.name = 'perneira_sapata'
        self.foot.parent = None
        self.assertTrue(any('parent changed' in e for e in self.errors()))

    def test_required_and_children(self):
        errs = audit.audit_hierarchy(self.objs, required=['perneira', 'perneira_sapata', 'asa_raiz'],
                                     expected_children={'perneira': ['perneira_sapata']})[0]
        self.assertTrue(any('asa_raiz' in e for e in errs))
        self.foot.parent = None
        errs = audit.audit_hierarchy(self.objs, expected_children={'perneira': ['perneira_sapata']})[0]
        self.assertTrue(any('lost children' in e for e in errs))


class GlbContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        blend.reset()
        root = blend.empty('perneira')
        foot = mesh_obj('perneira_sapata', CUBE_V, CUBE_F)
        foot.parent = root
        foot.location = (0, 0, -0.42)
        foot.rotation_mode = 'QUATERNION'
        foot.rotation_quaternion = Quaternion((1, 0, 0), math.radians(30))
        cls.path = export(os.path.join(TMP, 'contrato.glb'), False)
        cls.graph = glb_audit.node_graph(glb_audit.read_gltf_json(cls.path))
        cls.contract = {'nodes': json.loads(json.dumps(cls.graph))}

    def changed(self, fn):
        g = json.loads(json.dumps(self.graph))
        fn(g)
        return glb_audit.check_contract(g, self.contract)

    def test_same_graph_passes(self):
        self.assertEqual(glb_audit.check_contract(self.graph, self.contract), [])

    def test_missing_contract_is_an_error(self):
        self.assertTrue(glb_audit.check_contract(self.graph, None))

    def test_foot_shift_fails(self):
        def move(g):
            g['perneira_sapata']['translation'][1] += 0.1
        self.assertTrue(any('moved' in e for e in self.changed(move)))

    def test_negated_quaternion_passes_and_half_turn_fails(self):
        def neg(g):
            g['perneira_sapata']['rotation'] = [-x for x in g['perneira_sapata']['rotation']]
        self.assertEqual(self.changed(neg), [])

        def half(g):
            x, y, z, w = g['perneira_sapata']['rotation']
            g['perneira_sapata']['rotation'] = [w, -z, y, -x]  # composed with 180 deg about x
        self.assertTrue(any('rotated' in e for e in self.changed(half)))

    def test_renamed_node_fails(self):
        def rename(g):
            g['pe'] = g.pop('perneira_sapata')
            g['perneira']['children'] = ['pe']
        errs = self.changed(rename)
        self.assertTrue(any('missing' in e for e in errs))
        self.assertTrue(any('unexpected' in e for e in errs))

    def test_transforms_the_disassembly_cannot_carry_fail_without_a_reference(self):
        self.assertEqual(glb_audit.check_disassembly(self.graph), [])
        g = json.loads(json.dumps(self.graph))
        g['perneira']['translation'] = [0.0, 0.05, 0.0]
        self.assertTrue(any('root perneira' in e for e in glb_audit.check_disassembly(g)))
        g = json.loads(json.dumps(self.graph))
        g['perneira_sapata']['scale'] = [-1.0, 1.0, 1.0]
        self.assertTrue(any('perneira_sapata has scale' in e for e in glb_audit.check_disassembly(g)))

    def test_scale_and_material_changes_fail(self):
        def scale(g):
            g['perneira_sapata']['scale'][2] = 1.01
        self.assertTrue(any('scale' in e for e in self.changed(scale)))

        def mats(g):
            g['perneira_sapata']['materials'] = ['gold', 'inner']
        self.assertTrue(any('materials' in e for e in self.changed(mats)))


# ---------------------------------------------------------------- core (numpy only)

class Core(unittest.TestCase):
    def test_lattice_evidence(self):
        rng = np.random.default_rng(7)
        q = np.round(rng.random((400, 3)) * 65535)
        q[0] = 0
        q[1, 0] = 65535
        pts = (np.array([0.31, -0.2, 0.05]) + q * (0.8 / 65535)).astype(np.float32).astype(np.float64)
        self.assertEqual(topology.lattice_evidence(pts)[0], 16)
        self.assertIsNone(topology.lattice_evidence(rng.random((400, 3)))[0])

    def test_seam_never_inside_one_primitive(self):
        # a 1 um crack is within a 1 mm grid, but one primitive has one grid: never a seam
        v, fc = rip(*sphere(), 1e-6)
        co = np.array(v)
        tri = np.array([t for f in fc for t in ((f[0], f[1], f[2]),) + (((f[0], f[2], f[3]),) if len(f) == 4 else ())])
        up = np.array([1 if co[t, 2].mean() > 0 else 0 for t in tri])
        _, matched, _ = topology.match_draco_seams(co, tri, np.zeros(len(tri), int), {0: 1e-3})
        self.assertEqual(matched, 0)
        _, matched, mismatched = topology.match_draco_seams(co, tri, up, {0: 1e-3, 1: 1e-3})
        self.assertEqual((matched, mismatched), (64, 0))
        _, matched, _ = topology.match_draco_seams(co, tri, up, {0: 1e-3})
        self.assertEqual(matched, 0, 'a primitive without compression evidence never pairs')


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    result = unittest.main(argv=[sys.argv[0], '-v'] + argv, exit=False).result
    if not result.wasSuccessful():
        raise SystemExit(1)
