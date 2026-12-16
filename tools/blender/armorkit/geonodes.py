"""Reusable Geometry Nodes systems for the hybrid ArmorKit pipeline (Blender 5.2+).

Implements 6 parameterized, non-destructive `GeometryNodeTree` systems for recurring
Gold Cloth armor elements where Geometry Nodes offers concrete advantages over static
NumPy generation (live iteration, automatic surface snapping/normal alignment onto
arbitrary meshes, progressive scaling/shingling, and reusable instance libraries):

  1. `gn_rivets`              (`ArmorGN_Rivets`)             — domed rivets & fasteners along curves
  2. `gn_ornamental_trim`     (`ArmorGN_OrnamentalTrim`)     — chamfered/domed trims conforming to surfaces
  3. `gn_arabesque`           (`ArmorGN_Arabesque`)          — tapered calligraphic scrolls & volutes
  4. `gn_distribute_on_curve` (`ArmorGN_DistributeOnCurve`)  — generic ornament distribution on curves
  5. `gn_metal_feather`       (`ArmorGN_MetalFeather`)       — parametric closed-manifold metallic feather
  6. `gn_segmented_plates`    (`ArmorGN_SegmentedPlates`)    — overlapping arched armor lames along a spine

Every group outputs realized, smooth-shaded, material-assigned, watertight manifold
geometry (`RealizeInstances` + `MergeByDistance` where appropriate) so:
  - Phase 3 `armorkit.audit` validates the exact evaluated mesh via Depsgraph,
  - `armorkit.bake` bakes per-vertex Cycles AO (`COLOR_0`) cleanly, and
  - `armorkit.blend.export_glb` exports all instances & materials cleanly to Draco GLB.
"""
import math

import bpy
import numpy as np

from . import blend
from . import native


GROUP_NAMES = {
    'rivets': 'ArmorGN_Rivets',
    'ornamental_trim': 'ArmorGN_OrnamentalTrim',
    'arabesque': 'ArmorGN_Arabesque',
    'distribute_on_curve': 'ArmorGN_DistributeOnCurve',
    'metal_feather': 'ArmorGN_MetalFeather',
    'segmented_plates': 'ArmorGN_SegmentedPlates',
}


# ---------------------------------------------------------------- internal graph builder


class _Graph:
    """Concise builder wrapper around a Blender `GeometryNodeTree`."""

    def __init__(self, name, rebuild=False):
        existing = bpy.data.node_groups.get(name)
        if existing is not None:
            if not rebuild:
                self.tree = existing
                self.reused = True
                return
            bpy.data.node_groups.remove(existing)
        self.tree = bpy.data.node_groups.new(name, 'GeometryNodeTree')
        self.reused = False
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self._x = 0
        self._y = 0
        self.gi = self.node('NodeGroupInput', x=-900, y=0)
        self.go = self.node('NodeGroupOutput', x=1400, y=0)

    def input(self, name, socket_type, default=None, min_val=None, max_val=None, desc=''):
        s = self.tree.interface.new_socket(name=name, in_out='INPUT', socket_type=socket_type)
        if desc:
            s.description = desc
        if default is not None and hasattr(s, 'default_value'):
            s.default_value = default
        if min_val is not None and hasattr(s, 'min_value'):
            s.min_value = min_val
        if max_val is not None and hasattr(s, 'max_value'):
            s.max_value = max_val
        return s

    def output(self, name, socket_type='NodeSocketGeometry'):
        return self.tree.interface.new_socket(name=name, in_out='OUTPUT', socket_type=socket_type)

    def node(self, bl_idname, label=None, x=None, y=None, **props):
        n = self.nodes.new(bl_idname)
        if label:
            n.label = label
        if x is None:
            self._x += 220
            x = self._x
        if y is None:
            y = self._y
        n.location = (x, y)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def link(self, out_sock, in_sock):
        return self.links.new(out_sock, in_sock)

    def math(self, op, a=None, b=None, c=None, clamp=False, label=None):
        n = self.node('ShaderNodeMath', label=label, operation=op, use_clamp=clamp)
        for idx, val in enumerate((a, b, c)):
            if val is None:
                continue
            if isinstance(val, bpy.types.NodeSocket):
                self.link(val, n.inputs[idx])
            else:
                n.inputs[idx].default_value = float(val)
        return n.outputs['Value']

    def vmath(self, op, a=None, b=None, scale=None, label=None):
        n = self.node('ShaderNodeVectorMath', label=label, operation=op)
        if a is not None:
            if isinstance(a, bpy.types.NodeSocket):
                self.link(a, n.inputs[0])
            else:
                n.inputs[0].default_value = a
        if b is not None:
            if isinstance(b, bpy.types.NodeSocket):
                self.link(b, n.inputs[1])
            else:
                n.inputs[1].default_value = b
        if scale is not None:
            if isinstance(scale, bpy.types.NodeSocket):
                self.link(scale, n.inputs['Scale'])
            else:
                n.inputs['Scale'].default_value = float(scale)
        vec_out = n.outputs.get('Vector')
        return vec_out if (vec_out is not None and vec_out.enabled) else n.outputs['Value']

    def sep_xyz(self, vec_sock):
        n = self.node('ShaderNodeSeparateXYZ')
        self.link(vec_sock, n.inputs['Vector'])
        return n.outputs['X'], n.outputs['Y'], n.outputs['Z']

    def comb_xyz(self, x=0.0, y=0.0, z=0.0):
        n = self.node('ShaderNodeCombineXYZ')
        for key, val in (('X', x), ('Y', y), ('Z', z)):
            if isinstance(val, bpy.types.NodeSocket):
                self.link(val, n.inputs[key])
            else:
                n.inputs[key].default_value = float(val)
        return n.outputs['Vector']

    def switch(self, input_type, cond, false_val, true_val):
        n = self.node('GeometryNodeSwitch', input_type=input_type)
        self.link(cond, n.inputs['Switch'])
        if isinstance(false_val, bpy.types.NodeSocket):
            self.link(false_val, n.inputs['False'])
        else:
            n.inputs['False'].default_value = false_val
        if isinstance(true_val, bpy.types.NodeSocket):
            self.link(true_val, n.inputs['True'])
        else:
            n.inputs['True'].default_value = true_val
        return n.outputs['Output']

    def compare(self, data_type, op, a, b):
        n = self.node('FunctionNodeCompare', data_type=data_type, operation=op)
        for key, val in (('A', a), ('B', b)):
            if isinstance(val, bpy.types.NodeSocket):
                self.link(val, n.inputs[key])
            else:
                n.inputs[key].default_value = val
        return n.outputs['Result']

    def map_range(self, val, from_min=0.0, from_max=1.0, to_min=0.0, to_max=1.0, clamp=True):
        n = self.node('ShaderNodeMapRange', clamp=clamp)
        for key, v in (('Value', val), ('From Min', from_min), ('From Max', from_max),
                       ('To Min', to_min), ('To Max', to_max)):
            if isinstance(v, bpy.types.NodeSocket):
                self.link(v, n.inputs[key])
            else:
                n.inputs[key].default_value = float(v)
        return n.outputs['Result']

    def object_has_mesh(self, obj_sock):
        """Returns `(obj_geo_sock, has_mesh_bool_sock)` for an optional Object input."""
        oi = self.node('GeometryNodeObjectInfo', transform_space='RELATIVE')
        self.link(obj_sock, oi.inputs['Object'])
        ds = self.node('GeometryNodeAttributeDomainSize', component='MESH')
        self.link(oi.outputs['Geometry'], ds.inputs['Geometry'])
        has = self.compare('INT', 'GREATER_THAN', ds.outputs['Face Count'], 0)
        return oi.outputs['Geometry'], has

    def sample_surface(self, surf_geo, has_surf, offset_sock=None):
        """Evaluates nearest surface position, outward normal, and displacement offset field."""
        prox = self.node('GeometryNodeProximity')
        prox.target_element = 'FACES'
        self.link(surf_geo, prox.inputs['Geometry'])

        in_n = self.node('GeometryNodeInputNormal')
        sns = self.node('GeometryNodeSampleNearestSurface', data_type='FLOAT_VECTOR')
        self.link(surf_geo, sns.inputs['Mesh'])
        self.link(in_n.outputs['Normal'], sns.inputs['Value'])
        self.link(prox.outputs['Position'], sns.inputs['Sample Position'])

        surf_pos = prox.outputs['Position']
        surf_n = sns.outputs['Value']
        if offset_sock is not None:
            surf_pos = self.vmath('ADD', surf_pos, self.vmath('SCALE', surf_n, scale=offset_sock))

        in_p = self.node('GeometryNodeInputPosition')
        delta = self.vmath('SUBTRACT', surf_pos, in_p.outputs['Position'])
        gated_delta = self.vmath('SCALE', delta, scale=has_surf)
        return surf_pos, surf_n, gated_delta

    def conform_curve(self, curve_sock, surf_obj_sock, offset_sock):
        """Optionally snaps a curve onto `surf_obj_sock` (+ `offset_sock`) and sets Free surface normals."""
        surf_geo, has_surf = self.object_has_mesh(surf_obj_sock)
        _, surf_n, gated_delta = self.sample_surface(surf_geo, has_surf, offset_sock)

        sp = self.node('GeometryNodeSetPosition')
        self.link(curve_sock, sp.inputs['Geometry'])
        self.link(gated_delta, sp.inputs['Offset'])

        scn_min = self.node('GeometryNodeSetCurveNormal')
        scn_min.inputs['Mode'].default_value = 'Minimum Twist'
        self.link(sp.outputs['Geometry'], scn_min.inputs['Curve'])

        scn_free = self.node('GeometryNodeSetCurveNormal')
        scn_free.inputs['Mode'].default_value = 'Free'
        self.link(sp.outputs['Geometry'], scn_free.inputs['Curve'])
        self.link(surf_n, scn_free.inputs['Normal'])

        return self.switch('GEOMETRY', has_surf, scn_min.outputs['Curve'], scn_free.outputs['Curve'])

    def build_sweep_profile(self, width_sock, height_sock, sink_sock, chamfer_sock, res_sock):
        """Constructs a CCW 2D closed profile curve for `CurveToMesh` (+X = outward crown normal,
        +/-Y = lateral half-width). Smoothly interpolates from an elliptical dome (`chamfer=0`)
        to a flat-shouldered chamfered trim bar (`chamfer=0.8`), with a smooth rounded underside
        (`sink`) so swept trims have zero underside pinch seams and strictly positive volume."""
        circ = self.node('GeometryNodeCurvePrimitiveCircle')
        circ.inputs['Radius'].default_value = 1.0
        self.link(res_sock, circ.inputs['Resolution'])

        pos = self.node('GeometryNodeInputPosition')
        x, y, _ = self.sep_xyz(pos.outputs['Position'])

        # Superellipse exponent p = 1 - 0.55 * chamfer (1.0 = circle/ellipse, 0.45 = chamfered bar)
        exp_x = self.math('SUBTRACT', 1.0, self.math('MULTIPLY', chamfer_sock, 0.55))
        exp_y = self.math('SUBTRACT', 1.0, self.math('MULTIPLY', chamfer_sock, 0.35))

        x_pos_clamped = self.math('MAXIMUM', x, 1e-5)
        x_crown = self.math('MULTIPLY', height_sock, self.math('POWER', x_pos_clamped, exp_x))
        x_under = self.math('MULTIPLY', self.math('MULTIPLY', height_sock, sink_sock), x)
        is_top = self.compare('FLOAT', 'GREATER_EQUAL', x, 0.0)
        x_out = self.switch('FLOAT', is_top, x_under, x_crown)

        y_abs = self.math('MAXIMUM', self.math('ABSOLUTE', y), 1e-5)
        y_shaped = self.math('MULTIPLY', width_sock, self.math('POWER', y_abs, exp_y))
        y_neg = self.math('MULTIPLY', y_shaped, -1.0)
        y_pos_cond = self.compare('FLOAT', 'GREATER_EQUAL', y, 0.0)
        y_out = self.switch('FLOAT', y_pos_cond, y_neg, y_shaped)

        set_p = self.node('GeometryNodeSetPosition')
        self.link(circ.outputs['Curve'], set_p.inputs['Geometry'])
        self.link(self.comb_xyz(x_out, y_out, 0.0), set_p.inputs['Position'])
        return set_p.outputs['Geometry']

    def finalize_mesh(self, geo_sock, mat_sock=None, merge_dist=None, smooth=True,
                      realize=True, override_mat_sock=None):
        """Standard ArmorKit tail: realize instances, optional weld, smooth shade, assign material."""
        cur = geo_sock
        if realize:
            rz = self.node('GeometryNodeRealizeInstances')
            rz.inputs['Realize All'].default_value = True
            self.link(cur, rz.inputs['Geometry'])
            cur = rz.outputs['Geometry']
        if merge_dist is not None and merge_dist > 0.0:
            mrg = self.node('GeometryNodeMergeByDistance')
            mrg.inputs['Distance'].default_value = float(merge_dist)
            self.link(cur, mrg.inputs['Geometry'])
            cur = mrg.outputs['Geometry']
        if smooth:
            sh = self.node('GeometryNodeSetShadeSmooth')
            sh.inputs['Shade Smooth'].default_value = True
            self.link(cur, sh.inputs['Mesh'])
            cur = sh.outputs['Mesh']
        if mat_sock is not None:
            sm = self.node('GeometryNodeSetMaterial')
            self.link(cur, sm.inputs['Geometry'])
            self.link(mat_sock, sm.inputs['Material'])
            if override_mat_sock is not None:
                cur = self.switch('GEOMETRY', override_mat_sock, cur, sm.outputs['Geometry'])
            else:
                cur = sm.outputs['Geometry']
        return cur


# ---------------------------------------------------------------- 1. Rivets & Fasteners


def gn_rivets(rebuild=False):
    """Creates/returns `ArmorGN_Rivets`: distributes closed-manifold domed gold rivets along a
    curve with optional surface snapping and exact outward normal alignment."""
    g = _Graph(GROUP_NAMES['rivets'], rebuild=rebuild)
    if g.reused:
        return g.tree

    g.input('Geometry', 'NodeSocketGeometry')
    g.input('Use Count', 'NodeSocketBool', default=False)
    g.input('Count', 'NodeSocketInt', default=9, min_val=1, max_val=256)
    g.input('Spacing', 'NodeSocketFloat', default=0.022, min_val=0.002, max_val=0.5)
    g.input('Trim Ends', 'NodeSocketFloat', default=0.04, min_val=0.0, max_val=0.45)
    g.input('Radius', 'NodeSocketFloat', default=0.0032, min_val=0.0005, max_val=0.05)
    g.input('Height', 'NodeSocketFloat', default=0.0024, min_val=0.0004, max_val=0.05)
    g.input('Collar Flare', 'NodeSocketFloat', default=0.14, min_val=0.0, max_val=0.45)
    g.input('Segments', 'NodeSocketInt', default=16, min_val=6, max_val=48)
    g.input('Rings', 'NodeSocketInt', default=8, min_val=4, max_val=24)
    g.input('Surface Target', 'NodeSocketObject')
    g.input('Surface Offset', 'NodeSocketFloat', default=-0.00025, min_val=-0.02, max_val=0.02)
    g.input('Material', 'NodeSocketMaterial')
    g.output('Geometry')

    gi = g.gi.outputs

    # Trim ends so rivets stay clear of corner junctions
    trim = g.node('GeometryNodeTrimCurve', mode='FACTOR')
    g.link(gi['Geometry'], trim.inputs['Curve'])
    g.link(gi['Trim Ends'], trim.inputs['Start'])
    g.link(g.math('SUBTRACT', 1.0, gi['Trim Ends']), trim.inputs['End'])

    # Two CurveToPoints branches (Length vs Count)
    c2p_len = g.node('GeometryNodeCurveToPoints', mode='LENGTH')
    g.link(trim.outputs['Curve'], c2p_len.inputs['Curve'])
    g.link(gi['Spacing'], c2p_len.inputs['Length'])

    c2p_cnt = g.node('GeometryNodeCurveToPoints', mode='COUNT')
    g.link(trim.outputs['Curve'], c2p_cnt.inputs['Curve'])
    g.link(gi['Count'], c2p_cnt.inputs['Count'])

    pts = g.switch('GEOMETRY', gi['Use Count'], c2p_len.outputs['Points'], c2p_cnt.outputs['Points'])
    tan = g.switch('VECTOR', gi['Use Count'], c2p_len.outputs['Tangent'], c2p_cnt.outputs['Tangent'])
    cnor = g.switch('VECTOR', gi['Use Count'], c2p_len.outputs['Normal'], c2p_cnt.outputs['Normal'])

    # Optional surface conform + exact normal alignment
    surf_geo, has_surf = g.object_has_mesh(gi['Surface Target'])
    _, surf_n, gated_delta = g.sample_surface(surf_geo, has_surf, gi['Surface Offset'])

    set_pt = g.node('GeometryNodeSetPosition')
    g.link(pts, set_pt.inputs['Geometry'])
    g.link(gated_delta, set_pt.inputs['Offset'])

    up_vec = g.switch('VECTOR', has_surf, cnor, surf_n)
    al_y = g.node('FunctionNodeAlignRotationToVector', axis='Y', pivot_axis='AUTO')
    g.link(tan, al_y.inputs['Vector'])
    al_z = g.node('FunctionNodeAlignRotationToVector', axis='Z', pivot_axis='Y')
    g.link(al_y.outputs['Rotation'], al_z.inputs['Rotation'])
    g.link(up_vec, al_z.inputs['Vector'])

    # Procedural closed-manifold domed rivet with subtle flared seat collar
    sph = g.node('GeometryNodeMeshUVSphere')
    sph.inputs['Radius'].default_value = 1.0
    g.link(gi['Segments'], sph.inputs['Segments'])
    g.link(gi['Rings'], sph.inputs['Rings'])

    p = g.node('GeometryNodeInputPosition')
    rx, ry, rz = g.sep_xyz(p.outputs['Position'])
    # Slight collar flare near equator (z ~ 0): radial_mult = Radius * (1 + CollarFlare * (1 - z^2)^2)
    eq_band = g.math('POWER', g.math('MAXIMUM', g.math('SUBTRACT', 1.0, g.math('MULTIPLY', rz, rz)), 0.0), 2.0)
    r_scale = g.math('MULTIPLY', gi['Radius'], g.math('MULTIPLY_ADD', eq_band, gi['Collar Flare'], 1.0))
    # Upper hemisphere = Height * z; lower buried hemisphere = 0.35 * Height * z
    z_top = g.math('MULTIPLY', gi['Height'], rz)
    z_bot = g.math('MULTIPLY', g.math('MULTIPLY', gi['Height'], 0.35), rz)
    z_out = g.switch('FLOAT', g.compare('FLOAT', 'GREATER_EQUAL', rz, 0.0), z_bot, z_top)

    rivet = g.node('GeometryNodeSetPosition')
    g.link(sph.outputs['Mesh'], rivet.inputs['Geometry'])
    g.link(g.comb_xyz(g.math('MULTIPLY', rx, r_scale), g.math('MULTIPLY', ry, r_scale), z_out),
           rivet.inputs['Position'])

    inst = g.node('GeometryNodeInstanceOnPoints')
    g.link(set_pt.outputs['Geometry'], inst.inputs['Points'])
    g.link(rivet.outputs['Geometry'], inst.inputs['Instance'])
    g.link(al_z.outputs['Rotation'], inst.inputs['Rotation'])

    final = g.finalize_mesh(inst.outputs['Instances'], mat_sock=gi['Material'],
                            merge_dist=None, smooth=True, realize=True)
    g.link(final, g.go.inputs['Geometry'])
    return g.tree


# ---------------------------------------------------------------- 2. Ornamental Trim


def gn_ornamental_trim(rebuild=False):
    """Creates/returns `ArmorGN_OrnamentalTrim`: resamples a curve cleanly, optionally conforms
    onto an armor surface with Free normal orientation, and sweeps a watertight dome/chamfer bar."""
    g = _Graph(GROUP_NAMES['ornamental_trim'], rebuild=rebuild)
    if g.reused:
        return g.tree

    g.input('Geometry', 'NodeSocketGeometry')
    g.input('Resample Length', 'NodeSocketFloat', default=0.0035, min_val=0.0005, max_val=0.1)
    g.input('Width', 'NodeSocketFloat', default=0.0032, min_val=0.0004, max_val=0.05)
    g.input('Height', 'NodeSocketFloat', default=0.0028, min_val=0.0004, max_val=0.05)
    g.input('Sink', 'NodeSocketFloat', default=0.35, min_val=0.08, max_val=1.0)
    g.input('Chamfer', 'NodeSocketFloat', default=0.45, min_val=0.0, max_val=0.85)
    g.input('Profile Resolution', 'NodeSocketInt', default=14, min_val=6, max_val=36)
    g.input('Surface Target', 'NodeSocketObject')
    g.input('Surface Offset', 'NodeSocketFloat', default=0.0, min_val=-0.02, max_val=0.02)
    g.input('Material', 'NodeSocketMaterial')
    g.output('Geometry')

    gi = g.gi.outputs

    res = g.node('GeometryNodeResampleCurve')
    res.inputs['Mode'].default_value = 'Length'
    g.link(gi['Geometry'], res.inputs['Curve'])
    g.link(gi['Resample Length'], res.inputs['Length'])

    curve = g.conform_curve(res.outputs['Curve'], gi['Surface Target'], gi['Surface Offset'])
    profile = g.build_sweep_profile(gi['Width'], gi['Height'], gi['Sink'],
                                    gi['Chamfer'], gi['Profile Resolution'])

    c2m = g.node('GeometryNodeCurveToMesh')
    c2m.inputs['Fill Caps'].default_value = True
    g.link(curve, c2m.inputs['Curve'])
    g.link(profile, c2m.inputs['Profile Curve'])

    final = g.finalize_mesh(c2m.outputs['Mesh'], mat_sock=gi['Material'],
                            merge_dist=1e-6, smooth=True, realize=True)
    g.link(final, g.go.inputs['Geometry'])
    return g.tree


# ---------------------------------------------------------------- 3. Arabesques & Volutes


def gn_arabesque(rebuild=False):
    """Creates/returns `ArmorGN_Arabesque`: sweeps a tapered calligraphic gold filigree scroll
    (either from an input Bézier curve or a built-in parametric volute spiral) conforming to an
    optional curved armor surface."""
    g = _Graph(GROUP_NAMES['arabesque'], rebuild=rebuild)
    if g.reused:
        return g.tree

    g.input('Geometry', 'NodeSocketGeometry')
    g.input('Generate Spiral', 'NodeSocketBool', default=False)
    g.input('Spiral Rotations', 'NodeSocketFloat', default=1.35, min_val=0.25, max_val=5.0)
    g.input('Start Radius', 'NodeSocketFloat', default=0.022, min_val=0.002, max_val=0.3)
    g.input('End Radius', 'NodeSocketFloat', default=0.004, min_val=0.001, max_val=0.2)
    g.input('Resample Length', 'NodeSocketFloat', default=0.0025, min_val=0.0005, max_val=0.05)
    g.input('Width', 'NodeSocketFloat', default=0.0032, min_val=0.0004, max_val=0.05)
    g.input('Height', 'NodeSocketFloat', default=0.0030, min_val=0.0004, max_val=0.05)
    g.input('Tip Scale', 'NodeSocketFloat', default=0.18, min_val=0.08, max_val=1.0)
    g.input('Taper Power', 'NodeSocketFloat', default=0.65, min_val=0.1, max_val=2.0)
    g.input('Profile Resolution', 'NodeSocketInt', default=14, min_val=6, max_val=36)
    g.input('Surface Target', 'NodeSocketObject')
    g.input('Surface Offset', 'NodeSocketFloat', default=0.0, min_val=-0.02, max_val=0.02)
    g.input('Material', 'NodeSocketMaterial')
    g.output('Geometry')

    gi = g.gi.outputs

    # Optional parametric volute spiral generator (in XZ plane, +Y outward -> wait: in XY plane)
    spiral = g.node('GeometryNodeCurveSpiral')
    spiral.inputs['Resolution'].default_value = 48
    spiral.inputs['Height'].default_value = 0.0
    g.link(gi['Spiral Rotations'], spiral.inputs['Rotations'])
    g.link(gi['Start Radius'], spiral.inputs['Start Radius'])
    g.link(gi['End Radius'], spiral.inputs['End Radius'])

    src_curve = g.switch('GEOMETRY', gi['Generate Spiral'], gi['Geometry'], spiral.outputs['Curve'])

    res = g.node('GeometryNodeResampleCurve')
    res.inputs['Mode'].default_value = 'Length'
    g.link(src_curve, res.inputs['Curve'])
    g.link(gi['Resample Length'], res.inputs['Length'])

    # Calligraphic taper: TipScale + (1 - TipScale) * sin(pi * Factor)^TaperPower
    sp_param = g.node('GeometryNodeSplineParameter')
    sin_fac = g.math('MAXIMUM', g.math('SINE', g.math('MULTIPLY', sp_param.outputs['Factor'], math.pi)), 0.0)
    bell = g.math('POWER', sin_fac, gi['Taper Power'])
    rad_val = g.math('MULTIPLY_ADD', bell, g.math('SUBTRACT', 1.0, gi['Tip Scale']), gi['Tip Scale'])

    set_r = g.node('GeometryNodeSetCurveRadius')
    g.link(res.outputs['Curve'], set_r.inputs['Curve'])
    g.link(rad_val, set_r.inputs['Radius'])

    curve = g.conform_curve(set_r.outputs['Curve'], gi['Surface Target'], gi['Surface Offset'])

    # Pure domed rib cross-section (chamfer=0, smooth buried underside sink=0.35)
    zero_val = g.node('ShaderNodeValue')
    zero_val.outputs[0].default_value = 0.0
    sink_val = g.node('ShaderNodeValue')
    sink_val.outputs[0].default_value = 0.35
    profile = g.build_sweep_profile(gi['Width'], gi['Height'], sink_val.outputs[0],
                                    zero_val.outputs[0], gi['Profile Resolution'])

    c2m = g.node('GeometryNodeCurveToMesh')
    c2m.inputs['Fill Caps'].default_value = True
    g.link(curve, c2m.inputs['Curve'])
    g.link(profile, c2m.inputs['Profile Curve'])

    final = g.finalize_mesh(c2m.outputs['Mesh'], mat_sock=gi['Material'],
                            merge_dist=1e-6, smooth=True, realize=True)
    g.link(final, g.go.inputs['Geometry'])
    return g.tree


# ---------------------------------------------------------------- 4. Distribute Elements on Curve


def gn_distribute_on_curve(rebuild=False):
    """Creates/returns `ArmorGN_DistributeOnCurve`: generic parametric distributor that places
    any ornament Object along a curve with progressive scaling, curve tangent & surface normal
    alignment, local Euler offset, and realized GLB-ready output."""
    g = _Graph(GROUP_NAMES['distribute_on_curve'], rebuild=rebuild)
    if g.reused:
        return g.tree

    g.input('Geometry', 'NodeSocketGeometry')
    g.input('Element', 'NodeSocketObject')
    g.input('Use Count', 'NodeSocketBool', default=True)
    g.input('Count', 'NodeSocketInt', default=7, min_val=1, max_val=256)
    g.input('Spacing', 'NodeSocketFloat', default=0.025, min_val=0.002, max_val=0.5)
    g.input('Trim Start', 'NodeSocketFloat', default=0.05, min_val=0.0, max_val=0.45)
    g.input('Trim End', 'NodeSocketFloat', default=0.05, min_val=0.0, max_val=0.45)
    g.input('Start Scale', 'NodeSocketFloat', default=1.0, min_val=0.05, max_val=5.0)
    g.input('End Scale', 'NodeSocketFloat', default=1.0, min_val=0.05, max_val=5.0)
    g.input('Local Rotation', 'NodeSocketVector', default=(0.0, 0.0, 0.0))
    g.input('Surface Target', 'NodeSocketObject')
    g.input('Surface Offset', 'NodeSocketFloat', default=0.0, min_val=-0.02, max_val=0.02)
    g.input('Override Material', 'NodeSocketBool', default=False)
    g.input('Material', 'NodeSocketMaterial')
    g.output('Geometry')

    gi = g.gi.outputs

    trim = g.node('GeometryNodeTrimCurve', mode='FACTOR')
    g.link(gi['Geometry'], trim.inputs['Curve'])
    g.link(gi['Trim Start'], trim.inputs['Start'])
    g.link(g.math('SUBTRACT', 1.0, gi['Trim End']), trim.inputs['End'])

    # Capture spline Factor BEFORE CurveToPoints so progressive scale works for Count & Length
    sp_param = g.node('GeometryNodeSplineParameter')
    cap = g.node('GeometryNodeCaptureAttribute', domain='POINT')
    cap.capture_items.new('FLOAT', 'Factor')
    g.link(trim.outputs['Curve'], cap.inputs['Geometry'])
    g.link(sp_param.outputs['Factor'], cap.inputs['Factor'])

    c2p_len = g.node('GeometryNodeCurveToPoints', mode='LENGTH')
    g.link(cap.outputs['Geometry'], c2p_len.inputs['Curve'])
    g.link(gi['Spacing'], c2p_len.inputs['Length'])

    c2p_cnt = g.node('GeometryNodeCurveToPoints', mode='COUNT')
    g.link(cap.outputs['Geometry'], c2p_cnt.inputs['Curve'])
    g.link(gi['Count'], c2p_cnt.inputs['Count'])

    pts = g.switch('GEOMETRY', gi['Use Count'], c2p_len.outputs['Points'], c2p_cnt.outputs['Points'])
    tan = g.switch('VECTOR', gi['Use Count'], c2p_len.outputs['Tangent'], c2p_cnt.outputs['Tangent'])
    cnor = g.switch('VECTOR', gi['Use Count'], c2p_len.outputs['Normal'], c2p_cnt.outputs['Normal'])

    surf_geo, has_surf = g.object_has_mesh(gi['Surface Target'])
    _, surf_n, gated_delta = g.sample_surface(surf_geo, has_surf, gi['Surface Offset'])

    set_pt = g.node('GeometryNodeSetPosition')
    g.link(pts, set_pt.inputs['Geometry'])
    g.link(gated_delta, set_pt.inputs['Offset'])

    # Orthonormal frame: +Y along curve tangent, +Z along surface/curve normal, then local Euler
    up_vec = g.switch('VECTOR', has_surf, cnor, surf_n)
    al_y = g.node('FunctionNodeAlignRotationToVector', axis='Y', pivot_axis='AUTO')
    g.link(tan, al_y.inputs['Vector'])
    al_z = g.node('FunctionNodeAlignRotationToVector', axis='Z', pivot_axis='Y')
    g.link(al_y.outputs['Rotation'], al_z.inputs['Rotation'])
    g.link(up_vec, al_z.inputs['Vector'])

    eul = g.node('FunctionNodeEulerToRotation')
    g.link(gi['Local Rotation'], eul.inputs['Euler'])
    rot = g.node('FunctionNodeRotateRotation', rotation_space='LOCAL')
    g.link(al_z.outputs['Rotation'], rot.inputs['Rotation'])
    g.link(eul.outputs['Rotation'], rot.inputs['Rotate By'])

    # Progressive uniform scale along curve
    sc_val = g.map_range(cap.outputs['Factor'], 0.0, 1.0, gi['Start Scale'], gi['End Scale'])
    sc_vec = g.comb_xyz(sc_val, sc_val, sc_val)

    elem_oi = g.node('GeometryNodeObjectInfo', transform_space='ORIGINAL')
    elem_oi.inputs['As Instance'].default_value = True
    g.link(gi['Element'], elem_oi.inputs['Object'])

    inst = g.node('GeometryNodeInstanceOnPoints')
    g.link(set_pt.outputs['Geometry'], inst.inputs['Points'])
    g.link(elem_oi.outputs['Geometry'], inst.inputs['Instance'])
    g.link(rot.outputs['Rotation'], inst.inputs['Rotation'])
    g.link(sc_vec, inst.inputs['Scale'])

    final = g.finalize_mesh(inst.outputs['Instances'], mat_sock=gi['Material'],
                            merge_dist=None, smooth=True, realize=True,
                            override_mat_sock=gi['Override Material'])
    g.link(final, g.go.inputs['Geometry'])
    return g.tree


# ---------------------------------------------------------------- 5. Metallic Feathers


def gn_metal_feather(rebuild=False):
    """Creates/returns `ArmorGN_MetalFeather`: builds a parametric, 100% closed-manifold
    sculpted Gold Cloth feather with airfoil camber, raised central rachis spine, graceful sweep
    & curl, and smooth Catmull-Clark beveled edges."""
    g = _Graph(GROUP_NAMES['metal_feather'], rebuild=rebuild)
    if g.reused:
        return g.tree

    g.input('Geometry', 'NodeSocketGeometry')
    g.input('Length', 'NodeSocketFloat', default=0.32, min_val=0.02, max_val=1.5)
    g.input('Width', 'NodeSocketFloat', default=0.044, min_val=0.005, max_val=0.3)
    g.input('Thickness', 'NodeSocketFloat', default=0.0042, min_val=0.0008, max_val=0.03)
    g.input('Spine Height', 'NodeSocketFloat', default=0.0032, min_val=0.0, max_val=0.02)
    g.input('Curl', 'NodeSocketFloat', default=-0.032, min_val=-0.25, max_val=0.25)
    g.input('Sweep', 'NodeSocketFloat', default=0.024, min_val=-0.25, max_val=0.25)
    g.input('Camber', 'NodeSocketFloat', default=0.0045, min_val=-0.03, max_val=0.03)
    g.input('Res Width', 'NodeSocketInt', default=13, min_val=5, max_val=33)
    g.input('Res Length', 'NodeSocketInt', default=24, min_val=8, max_val=64)
    g.input('Subdiv Level', 'NodeSocketInt', default=1, min_val=0, max_val=2)
    g.input('Material', 'NodeSocketMaterial')
    g.output('Geometry')

    gi = g.gi.outputs

    grid = g.node('GeometryNodeMeshGrid')
    grid.inputs['Size X'].default_value = 1.0
    grid.inputs['Size Y'].default_value = 1.0
    g.link(gi['Res Width'], grid.inputs['Vertices X'])
    g.link(gi['Res Length'], grid.inputs['Vertices Y'])

    pos = g.node('GeometryNodeInputPosition')
    gx, gy, _ = g.sep_xyz(pos.outputs['Position'])

    # v in [-1, 1] across width, u in [0, 1] root -> tip
    v = g.math('MULTIPLY', gx, 2.0)
    u = g.math('ADD', gy, 0.5)
    v2 = g.math('MULTIPLY', v, v)
    v_abs = g.math('ABSOLUTE', v)
    one_m_v2 = g.math('MAXIMUM', g.math('SUBTRACT', 1.0, v2), 0.0)

    # Planform width envelope: W(u) = Width * (0.035 + 0.965 * sin(pi * u^0.72)^0.78)
    u_safe = g.math('MAXIMUM', u, 1e-4)
    sin_u = g.math('MAXIMUM', g.math('SINE', g.math('MULTIPLY', g.math('POWER', u_safe, 0.72), math.pi)), 0.0)
    env_u = g.math('POWER', sin_u, 0.78)
    w_u = g.math('MULTIPLY', gi['Width'], g.math('MULTIPLY_ADD', env_u, 0.965, 0.035))

    x_out = g.math('ADD',
                   g.math('MULTIPLY', g.math('MULTIPLY', v, 0.5), w_u),
                   g.math('MULTIPLY', gi['Sweep'], g.math('POWER', u_safe, 1.8)))
    y_out = g.math('MULTIPLY', u, gi['Length'])

    z_base = g.math('ADD',
                    g.math('MULTIPLY', gi['Curl'], g.math('MULTIPLY', u, u)),
                    g.math('MULTIPLY', gi['Camber'], one_m_v2))

    # Thickness envelope + central rachis ridge (strictly positive everywhere -> watertight!)
    edge_t = g.math('MULTIPLY_ADD', one_m_v2, 0.78, 0.22)
    sin_len = g.math('MAXIMUM', g.math('SINE', g.math('MULTIPLY', u_safe, math.pi)), 0.0)
    len_t = g.math('MULTIPLY_ADD', g.math('POWER', sin_len, 0.5), 0.65, 0.35)
    local_t = g.math('MULTIPLY', gi['Thickness'], g.math('MULTIPLY', edge_t, len_t))
    half_t = g.math('MULTIPLY', local_t, 0.5)

    # Crisp central metallic rachis ridge: SpineHeight * max(0, 1 - 3.6*|v|)^2 * (1 - 0.55*u)
    r_prof = g.math('MAXIMUM', g.math('SUBTRACT', 1.0, g.math('MULTIPLY', v_abs, 3.6)), 0.0)
    rachis = g.math('MULTIPLY',
                    g.math('MULTIPLY', gi['Spine Height'], g.math('MULTIPLY', r_prof, r_prof)),
                    g.math('SUBTRACT', 1.0, g.math('MULTIPLY', u, 0.55)))

    z_bot = g.math('SUBTRACT', z_base, half_t)
    dz = g.math('ADD', local_t, rachis)

    # Capture dz BEFORE SetPosition alters grid coordinates so ExtrudeMesh uses exact (u, v) field!
    cap_dz = g.node('GeometryNodeCaptureAttribute', domain='POINT')
    cap_dz.capture_items.new('FLOAT', 'DZ')
    g.link(grid.outputs['Mesh'], cap_dz.inputs['Geometry'])
    g.link(dz, cap_dz.inputs['DZ'])

    bot_mesh = g.node('GeometryNodeSetPosition')
    g.link(cap_dz.outputs['Geometry'], bot_mesh.inputs['Geometry'])
    g.link(g.comb_xyz(x_out, y_out, z_bot), bot_mesh.inputs['Position'])

    ext = g.node('GeometryNodeExtrudeMesh', mode='FACES')
    ext.inputs['Individual'].default_value = False
    ext.inputs['Offset Scale'].default_value = 1.0
    g.link(bot_mesh.outputs['Geometry'], ext.inputs['Mesh'])
    g.link(g.comb_xyz(0.0, 0.0, cap_dz.outputs['DZ']), ext.inputs['Offset'])

    flip = g.node('GeometryNodeFlipFaces')
    g.link(bot_mesh.outputs['Geometry'], flip.inputs['Mesh'])

    join = g.node('GeometryNodeJoinGeometry')
    g.link(ext.outputs['Mesh'], join.inputs['Geometry'])
    g.link(flip.outputs['Mesh'], join.inputs['Geometry'])

    mrg = g.node('GeometryNodeMergeByDistance')
    mrg.inputs['Distance'].default_value = 1e-6
    g.link(join.outputs['Geometry'], mrg.inputs['Geometry'])

    subd = g.node('GeometryNodeSubdivisionSurface')
    g.link(mrg.outputs['Geometry'], subd.inputs['Mesh'])
    g.link(gi['Subdiv Level'], subd.inputs['Level'])

    final = g.finalize_mesh(subd.outputs['Mesh'], mat_sock=gi['Material'],
                            merge_dist=None, smooth=True, realize=False)
    g.link(final, g.go.inputs['Geometry'])
    return g.tree


# ---------------------------------------------------------------- 6. Segmented Armor Plates


def gn_segmented_plates(rebuild=False):
    """Creates/returns `ArmorGN_SegmentedPlates`: distributes overlapping arched Gold Cloth lames
    (or an optional Custom Plate object) along a spine curve with progressive taper and shingle
    overlap pitch."""
    g = _Graph(GROUP_NAMES['segmented_plates'], rebuild=rebuild)
    if g.reused:
        return g.tree

    g.input('Geometry', 'NodeSocketGeometry')
    g.input('Count', 'NodeSocketInt', default=5, min_val=2, max_val=32)
    g.input('Plate Width', 'NodeSocketFloat', default=0.095, min_val=0.008, max_val=0.6)
    g.input('Plate Length', 'NodeSocketFloat', default=0.042, min_val=0.005, max_val=0.4)
    g.input('Plate Thickness', 'NodeSocketFloat', default=0.0048, min_val=0.001, max_val=0.04)
    g.input('Arch Curvature', 'NodeSocketFloat', default=0.018, min_val=-0.1, max_val=0.15)
    g.input('Chevron Point', 'NodeSocketFloat', default=0.18, min_val=0.0, max_val=0.6)
    g.input('Overlap Pitch', 'NodeSocketFloat', default=0.14, min_val=-0.8, max_val=0.8)
    g.input('Start Scale', 'NodeSocketFloat', default=1.0, min_val=0.1, max_val=3.0)
    g.input('End Scale', 'NodeSocketFloat', default=0.68, min_val=0.1, max_val=3.0)
    g.input('Subdiv Level', 'NodeSocketInt', default=1, min_val=0, max_val=2)
    g.input('Custom Plate', 'NodeSocketObject')
    g.input('Surface Target', 'NodeSocketObject')
    g.input('Surface Offset', 'NodeSocketFloat', default=0.0, min_val=-0.03, max_val=0.03)
    g.input('Fallback Normal', 'NodeSocketVector', default=(0.0, -1.0, 0.0))
    g.input('Material', 'NodeSocketMaterial')
    g.output('Geometry')

    gi = g.gi.outputs

    # Capture curve factor BEFORE CurveToPoints for exact 0..1 progressive scale
    sp_param = g.node('GeometryNodeSplineParameter')
    cap = g.node('GeometryNodeCaptureAttribute', domain='POINT')
    cap.capture_items.new('FLOAT', 'Factor')
    g.link(gi['Geometry'], cap.inputs['Geometry'])
    g.link(sp_param.outputs['Factor'], cap.inputs['Factor'])

    c2p = g.node('GeometryNodeCurveToPoints', mode='COUNT')
    g.link(cap.outputs['Geometry'], c2p.inputs['Curve'])
    g.link(gi['Count'], c2p.inputs['Count'])

    surf_geo, has_surf = g.object_has_mesh(gi['Surface Target'])
    _, surf_n, gated_delta = g.sample_surface(surf_geo, has_surf, gi['Surface Offset'])

    set_pt = g.node('GeometryNodeSetPosition')
    g.link(c2p.outputs['Points'], set_pt.inputs['Geometry'])
    g.link(gated_delta, set_pt.inputs['Offset'])

    # Orthonormal lame frame: +Y along spine tangent, +Z outward normal, then shingle pitch around local +X
    fn_len = g.vmath('LENGTH', gi['Fallback Normal'])
    has_fb = g.compare('FLOAT', 'GREATER_THAN', fn_len, 1e-4)
    default_up = g.switch('VECTOR', has_fb, c2p.outputs['Normal'], gi['Fallback Normal'])
    up_vec = g.switch('VECTOR', has_surf, default_up, surf_n)
    al_y = g.node('FunctionNodeAlignRotationToVector', axis='Y', pivot_axis='AUTO')
    g.link(c2p.outputs['Tangent'], al_y.inputs['Vector'])
    al_z = g.node('FunctionNodeAlignRotationToVector', axis='Z', pivot_axis='Y')
    g.link(al_y.outputs['Rotation'], al_z.inputs['Rotation'])
    g.link(up_vec, al_z.inputs['Vector'])

    pitch_eul = g.node('FunctionNodeEulerToRotation')
    g.link(g.comb_xyz(gi['Overlap Pitch'], 0.0, 0.0), pitch_eul.inputs['Euler'])
    rot = g.node('FunctionNodeRotateRotation', rotation_space='LOCAL')
    g.link(al_z.outputs['Rotation'], rot.inputs['Rotation'])
    g.link(pitch_eul.outputs['Rotation'], rot.inputs['Rotate By'])

    # Build procedural sculpted arched & beveled Gold Cloth lame (100% closed quad manifold)
    grid = g.node('GeometryNodeMeshGrid')
    grid.inputs['Size X'].default_value = 1.0
    grid.inputs['Size Y'].default_value = 1.0
    grid.inputs['Vertices X'].default_value = 13
    grid.inputs['Vertices Y'].default_value = 7

    pos = g.node('GeometryNodeInputPosition')
    gx, gy, _ = g.sep_xyz(pos.outputs['Position'])
    v = g.math('MULTIPLY', gx, 2.0)  # [-1, 1] width
    u = g.math('MULTIPLY', gy, 2.0)  # [-1, 1] length
    v2 = g.math('MULTIPLY', v, v)
    u2 = g.math('MULTIPLY', u, u)
    v_abs = g.math('ABSOLUTE', v)

    corner = g.math('SUBTRACT', 1.0, g.math('MULTIPLY', 0.12, g.math('MULTIPLY', u2, v2)))
    chevron = g.math('MULTIPLY',
                     g.math('MULTIPLY', gi['Plate Length'], gi['Chevron Point']),
                     g.math('SUBTRACT', 1.0, v_abs))

    px = g.math('MULTIPLY', g.math('MULTIPLY', v, 0.5), g.math('MULTIPLY', gi['Plate Width'], corner))
    py = g.math('ADD',
                g.math('MULTIPLY', g.math('MULTIPLY', u, 0.5), g.math('MULTIPLY', gi['Plate Length'], corner)),
                chevron)

    # Cross arch + raised central heraldic keel + soft beveled border thickness
    z_arch = g.math('MULTIPLY', g.math('MULTIPLY', gi['Arch Curvature'], -1.0), v2)
    bevel_env = g.math('MULTIPLY_ADD',
                       g.math('MULTIPLY',
                              g.math('SUBTRACT', 1.0, g.math('MULTIPLY', 0.45, v2)),
                              g.math('SUBTRACT', 1.0, g.math('MULTIPLY', 0.45, u2))),
                       0.55, 0.45)
    local_t = g.math('MULTIPLY', gi['Plate Thickness'], bevel_env)
    keel_p = g.math('MAXIMUM', g.math('SUBTRACT', 1.0, g.math('MULTIPLY', v_abs, 2.4)), 0.0)
    keel = g.math('MULTIPLY', g.math('MULTIPLY', gi['Plate Thickness'], 0.35), g.math('MULTIPLY', keel_p, keel_p))

    z_bot = g.math('SUBTRACT', z_arch, g.math('MULTIPLY', local_t, 0.5))
    dz = g.math('ADD', local_t, keel)

    cap_dz = g.node('GeometryNodeCaptureAttribute', domain='POINT')
    cap_dz.capture_items.new('FLOAT', 'DZ')
    g.link(grid.outputs['Mesh'], cap_dz.inputs['Geometry'])
    g.link(dz, cap_dz.inputs['DZ'])

    bot = g.node('GeometryNodeSetPosition')
    g.link(cap_dz.outputs['Geometry'], bot.inputs['Geometry'])
    g.link(g.comb_xyz(px, py, z_bot), bot.inputs['Position'])

    ext = g.node('GeometryNodeExtrudeMesh', mode='FACES')
    ext.inputs['Individual'].default_value = False
    ext.inputs['Offset Scale'].default_value = 1.0
    g.link(bot.outputs['Geometry'], ext.inputs['Mesh'])
    g.link(g.comb_xyz(0.0, 0.0, cap_dz.outputs['DZ']), ext.inputs['Offset'])

    flip = g.node('GeometryNodeFlipFaces')
    g.link(bot.outputs['Geometry'], flip.inputs['Mesh'])

    join = g.node('GeometryNodeJoinGeometry')
    g.link(ext.outputs['Mesh'], join.inputs['Geometry'])
    g.link(flip.outputs['Mesh'], join.inputs['Geometry'])

    mrg = g.node('GeometryNodeMergeByDistance')
    mrg.inputs['Distance'].default_value = 1e-6
    g.link(join.outputs['Geometry'], mrg.inputs['Geometry'])

    subd = g.node('GeometryNodeSubdivisionSurface')
    g.link(mrg.outputs['Geometry'], subd.inputs['Mesh'])
    g.link(gi['Subdiv Level'], subd.inputs['Level'])

    # Optional custom sculpted plate swap
    custom_geo, has_custom = g.object_has_mesh(gi['Custom Plate'])
    plate_geo = g.switch('GEOMETRY', has_custom, subd.outputs['Mesh'], custom_geo)

    sc_val = g.map_range(cap.outputs['Factor'], 0.0, 1.0, gi['Start Scale'], gi['End Scale'])
    sc_vec = g.comb_xyz(sc_val, sc_val, sc_val)

    inst = g.node('GeometryNodeInstanceOnPoints')
    g.link(set_pt.outputs['Geometry'], inst.inputs['Points'])
    g.link(plate_geo, inst.inputs['Instance'])
    g.link(rot.outputs['Rotation'], inst.inputs['Rotation'])
    g.link(sc_vec, inst.inputs['Scale'])

    final = g.finalize_mesh(inst.outputs['Instances'], mat_sock=gi['Material'],
                            merge_dist=None, smooth=True, realize=True)
    g.link(final, g.go.inputs['Geometry'])
    return g.tree


# ---------------------------------------------------------------- public API helpers


BUILDERS = {
    'rivets': gn_rivets,
    'ornamental_trim': gn_ornamental_trim,
    'arabesque': gn_arabesque,
    'distribute_on_curve': gn_distribute_on_curve,
    'metal_feather': gn_metal_feather,
    'segmented_plates': gn_segmented_plates,
}


def ensure_all_groups(rebuild=False):
    """Creates (or refreshes) all 6 reusable ArmorKit Geometry Nodes groups."""
    return {key: fn(rebuild=rebuild) for key, fn in BUILDERS.items()}


def apply_geonodes(ob, group, inputs=None, mod_name=None, rebuild=False):
    """Attaches a Geometry Nodes modifier to `ob` and sets named inputs cleanly.

    `group`: a `bpy.types.NodeTree`, a short registry key (`'rivets'`, `'arabesque'`, ...),
    or a full `ArmorGN_*` datablock name.
    `inputs`: dict mapping friendly socket names (e.g. `'Radius'`, `'Material'`) to values.
    Strings passed to `NodeSocketMaterial` inputs are resolved via `blend.material(slot)`.
    """
    if isinstance(group, str):
        if group in BUILDERS:
            tree = BUILDERS[group](rebuild=rebuild)
        else:
            tree = bpy.data.node_groups.get(group)
            if tree is None:
                raise KeyError(f'Unknown Geometry Nodes group: {group!r}')
    else:
        tree = group

    name = mod_name or tree.name
    mod = ob.modifiers.get(name) or ob.modifiers.new(name=name, type='NODES')
    mod.node_group = tree

    if inputs:
        by_name = {
            item.name: item
            for item in tree.interface.items_tree
            if getattr(item, 'in_out', None) == 'INPUT'
        }
        for key, val in inputs.items():
            if key not in by_name:
                raise KeyError(f'Socket {key!r} not found in {tree.name} (available: {list(by_name)})')
            sock = by_name[key]
            if sock.socket_type == 'NodeSocketMaterial' and isinstance(val, str):
                val = blend.material(val)
            if hasattr(mod, 'properties') and hasattr(mod.properties, 'inputs'):
                getattr(mod.properties.inputs, sock.identifier).value = val
            else:
                mod[sock.identifier] = val
            # Sync materials onto CURVE datablocks so direct unbaked glTF export (export_apply=True)
            # preserves GN-assigned and instanced element materials cleanly.
            if ob.type == 'CURVE' and hasattr(ob.data, 'materials'):
                mats_to_add = []
                if sock.socket_type == 'NodeSocketMaterial' and val is not None:
                    mats_to_add.append(val)
                elif sock.socket_type == 'NodeSocketObject' and val is not None and getattr(val, 'data', None):
                    if hasattr(val.data, 'materials') and key in ('Element', 'Custom Plate'):
                        mats_to_add.extend(m for m in val.data.materials if m is not None)
                for m in mats_to_add:
                    if m.name not in [em.name for em in ob.data.materials if em is not None]:
                        ob.data.materials.append(m)
    return mod


def curve_input_object(name, points, closed=False, handle_type='AUTO', space='three', parent=None):
    """Creates a clean 3D Bézier driver curve object (no bevel) to drive curve-based GN modifiers."""
    pts = native.to_blender_pts(points) if space == 'three' else np.asarray(points, float).reshape(-1, 3)
    cu = bpy.data.curves.new(name=name, type='CURVE')
    cu.dimensions = '3D'
    cu.resolution_u = 16
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(len(pts) - 1)
    for i, bp in enumerate(sp.bezier_points):
        bp.co = tuple(float(v) for v in pts[i])
        bp.handle_left_type = handle_type
        bp.handle_right_type = handle_type
    sp.use_cyclic_u = bool(closed)
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def empty_mesh_host(name, parent=None):
    """Creates a minimal empty MESH host object for generative GN systems (e.g. `gn_metal_feather`,
    or `gn_arabesque` with `Generate Spiral=True`)."""
    me = bpy.data.meshes.new(name)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob
