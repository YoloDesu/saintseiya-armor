"""Native Blender modeling utilities for the hybrid ArmorKit pipeline.

Complements (never replaces) the NumPy sheet-space primitives in kit.py:
- Use NumPy (kit.py) where it already excels: analytic Surface mapping, 2D CDT plates with
  engraving guides, parametric feather vanes, and clean lathes.
- Use native.py where Blender's native geometry engine gives cleaner topology, smoother
  curvature, non-destructive bevel/thickness iteration, or surface conformance:
  * Selective Bevel (angle or per-edge weight, overlap clamping, arc miters)
  * Solidify (for genuinely thin/open shells, auto-assigning the dark `inner` lining slot)
  * Smooth shading + opt-in Weighted Normals (ONLY for flat-chamfered plates, never global)
  * Shrinkwrap with controlled millimeter offset onto curved armor guide shells
  * Smooth 3D Bézier curves with parametric bevel profiles and surface-normal tilt alignment
  * Localized BMesh construction and targeted mesh repair (no global remeshing)
  * Exact/Manifold Boolean operations when genuinely needed (cutters tagged as helpers)

Helper objects (bevel profiles, boolean cutters, shrinkwrap guide targets) are marked with
`ob['_armor_helper'] = True` so blend.export_glb(), bake.py, and QA audits automatically
ignore them instead of leaking extra nodes into the GLB or frontend viewer.
"""
from contextlib import contextmanager
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector

from . import blend
from . import kit


HELPER_PROP = '_armor_helper'


# ---------------------------------------------------------------- helpers & space conversion


def mark_helper(ob, hide=True):
    """Marks an object as a non-exported modeling helper (profile curve, cutter, guide surface)."""
    ob[HELPER_PROP] = True
    if hide:
        ob.hide_viewport = True
        ob.hide_render = True
    return ob


def is_helper(ob):
    """True if `ob` is a modeling helper that must not be exported or audited as an armor node."""
    return bool(ob.get(HELPER_PROP))


def to_blender_pts(pts):
    """Converts (n, 3) points from three.js space (x, y-up, z-front) to Blender (x, -z, y)."""
    arr = np.asarray(pts, dtype=float).reshape(-1, 3)
    return blend.to_blender(arr)


def to_blender_vec(v):
    """Converts a single 3D point or direction from three.js space to Blender space."""
    return Vector((float(v[0]), -float(v[2]), float(v[1])))


def ensure_slot(ob, slot):
    """Ensures material `slot` exists on `ob.data.materials` and returns its slot index."""
    mats = ob.data.materials
    target = blend.material(slot)
    for i, m in enumerate(mats):
        if m == target or (m is not None and m.name.split('.')[0] == slot):
            return i
    mats.append(target)
    return len(mats) - 1


def _link_object(ob, parent=None, collection=None):
    col = collection or bpy.context.scene.collection
    if ob.name not in col.objects:
        col.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


@contextmanager
def evaluated_mesh(ob, depsgraph=None, preserve_all_data_layers=False):
    """Yields `(eval_ob, eval_me)` from the Blender Depsgraph and always cleans up `to_mesh()`."""
    dg = depsgraph or bpy.context.evaluated_depsgraph_get()
    eval_ob = ob.evaluated_get(dg)
    eval_me = eval_ob.to_mesh(preserve_all_data_layers=preserve_all_data_layers, depsgraph=dg)
    try:
        yield eval_ob, eval_me
    finally:
        eval_ob.to_mesh_clear()


def realize_to_mesh(ob, depsgraph=None, sharp_deg=None, clear_modifiers=True):
    """Evaluates modifiers / Curve / GN on `ob` via Depsgraph and replaces `ob.data` with the
    resulting Mesh. Used selectively right before Cycles vertex-color baking (which requires
    realized vertices on a MESH) or when freezing a parametric curve into a part mesh.

    Does NOT touch objects that are already plain MESH objects with no modifiers.
    """
    if ob.type == 'MESH' and not len(ob.modifiers):
        return ob
    dg = depsgraph or bpy.context.evaluated_depsgraph_get()
    eval_ob = ob.evaluated_get(dg)
    new_me = bpy.data.meshes.new_from_object(eval_ob, preserve_all_data_layers=True, depsgraph=dg)
    old_data = ob.data
    new_me.name = f'{ob.name}_eval'
    if ob.type != 'MESH':
        name = ob.name
        parent = ob.parent
        mat_local = ob.matrix_local.copy()
        cols = list(ob.users_collection)
        children = list(ob.children)
        custom_props = {k: ob[k] for k in ob.keys()}
        ob.name = f'{name}__old_curve'
        new_ob = bpy.data.objects.new(name, new_me)
        for c in cols:
            c.objects.link(new_ob)
        new_ob.parent = parent
        new_ob.matrix_local = mat_local
        for ch in children:
            ch.parent = new_ob
        for k, v in custom_props.items():
            new_ob[k] = v
        bpy.data.objects.remove(ob, do_unlink=True)
        if old_data is not None and old_data.users == 0:
            if isinstance(old_data, bpy.types.Curve):
                bpy.data.curves.remove(old_data)
        ob = new_ob
    else:
        if clear_modifiers:
            ob.modifiers.clear()
        ob.data = new_me
        if old_data is not None and old_data.users == 0:
            bpy.data.meshes.remove(old_data)
    if sharp_deg is not None and hasattr(ob.data, 'set_sharp_from_angle'):
        ob.data.shade_smooth()
        ob.data.set_sharp_from_angle(angle=math.radians(sharp_deg))
    return ob


# ---------------------------------------------------------------- 1. Selective Bevel


def mark_bevel_weight(me, edge_pred=None, weight=1.0, angle_deg=None, boundary_only=False,
                      attr_name='bevel_weight_edge'):
    """Writes per-edge bevel weights into Blender 4+/5.x's float edge attribute.

    Select edges by:
      - `edge_pred(bm_edge) -> bool` (arbitrary BMesh predicate),
      - `angle_deg` (manifold edges with dihedral angle >= angle_deg), or
      - `boundary_only=True` (open shell border edges).
    Returns the number of weighted edges.
    """
    bm = bmesh.new()
    bm.from_mesh(me)
    layer = bm.edges.layers.float.get(attr_name) or bm.edges.layers.float.new(attr_name)
    rad = math.radians(angle_deg) if angle_deg is not None else None
    count = 0
    for e in bm.edges:
        hit = False
        if edge_pred is not None:
            hit = bool(edge_pred(e))
        elif boundary_only:
            hit = len(e.link_faces) == 1
        elif rad is not None:
            hit = len(e.link_faces) == 2 and e.calc_face_angle(0.0) >= rad
        else:
            hit = True
        if hit:
            e[layer] = float(weight)
            count += 1
        else:
            e[layer] = 0.0
    bm.to_mesh(me)
    bm.free()
    return count


def add_bevel(ob, width=0.0018, segments=3, limit_method='ANGLE', angle_deg=30.0,
              weight_attr='bevel_weight_edge', offset_type='OFFSET', profile=0.5,
              clamp_overlap=True, miter_outer='MITER_ARC', miter_inner='MITER_SHARP',
              harden_normals=False, loop_slide=True, face_strength_mode='FSTR_NONE',
              name='ArmorBevel'):
    """Adds a non-destructive selective BEVEL modifier with overlap protection.

    Use `limit_method='WEIGHT'` after `mark_bevel_weight()` to bevel only designated ridges
    or plate borders while leaving curved caps and chased grooves completely untouched.
    """
    mod = ob.modifiers.new(name=name, type='BEVEL')
    mod.affect = 'EDGES'
    mod.offset_type = offset_type
    mod.width = float(width)
    mod.segments = int(segments)
    mod.profile = float(profile)
    mod.limit_method = limit_method
    if limit_method == 'ANGLE':
        mod.angle_limit = math.radians(angle_deg)
    elif limit_method == 'WEIGHT':
        mod.edge_weight = weight_attr
    mod.use_clamp_overlap = bool(clamp_overlap)
    mod.miter_outer = miter_outer
    mod.miter_inner = miter_inner
    mod.harden_normals = bool(harden_normals)
    mod.loop_slide = bool(loop_slide)
    mod.face_strength_mode = face_strength_mode
    return mod


# ---------------------------------------------------------------- 2. Solidify


def add_solidify(ob, thickness=0.006, offset=-1.0, even_thickness=True, use_rim=True,
                 only_rim=False, inner_slot='inner', rim_slot=None, mode='EXTRUDE',
                 nonmanifold_thickness_mode='EVEN', nonmanifold_boundary_mode='FLAT',
                 name='ArmorSolidify'):
    """Adds a non-destructive SOLIDIFY modifier for open plates that genuinely need shell thickness.

    When `inner_slot` is set (default `'inner'`), automatically maps the solidified inside face
    to the dark inner lining material so empty-armor openings keep dark interiors.
    """
    mod = ob.modifiers.new(name=name, type='SOLIDIFY')
    mod.solidify_mode = mode
    mod.thickness = float(thickness)
    mod.offset = float(offset)
    mod.use_rim = bool(use_rim)
    mod.use_rim_only = bool(only_rim)
    if mode == 'EXTRUDE':
        mod.use_even_offset = bool(even_thickness)
    else:
        mod.nonmanifold_thickness_mode = nonmanifold_thickness_mode
        mod.nonmanifold_boundary_mode = nonmanifold_boundary_mode
    if inner_slot is not None:
        inner_idx = ensure_slot(ob, inner_slot)
        mod.material_offset = inner_idx
    if rim_slot is not None:
        rim_idx = ensure_slot(ob, rim_slot)
        mod.material_offset_rim = rim_idx
    return mod


# ---------------------------------------------------------------- 3. Shading & Weighted Normals


def setup_shading(ob, sharp_deg=38.0, smooth=True, weighted_normals=False,
                  wn_mode='FACE_AREA', wn_weight=50, keep_sharp=True,
                  face_influence=False, thresh=0.01):
    """Configures smooth/flat shading, sharp angle edges, and opt-in Weighted Normals.

    IMPORTANT (docs/pipeline-das-armaduras.md 4.9):
    Keep `weighted_normals=False` on curved caps with irregular CDT triangulations, where face-area
    weighting distorts glossy metallic reflections. Enable `weighted_normals=True` ONLY on
    flat-faced chamfered/beveled plates or clean quad-beveled geometry.
    """
    me = ob.data
    if smooth:
        me.shade_smooth()
        if sharp_deg is not None and hasattr(me, 'set_sharp_from_angle'):
            me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    else:
        me.shade_flat()
    if weighted_normals:
        mod = ob.modifiers.get('ArmorWeightedNormal') or ob.modifiers.new(
            name='ArmorWeightedNormal', type='WEIGHTED_NORMAL'
        )
        mod.mode = wn_mode
        mod.weight = int(wn_weight)
        mod.keep_sharp = bool(keep_sharp)
        mod.use_face_influence = bool(face_influence)
        mod.thresh = float(thresh)
        return mod
    return None


# ---------------------------------------------------------------- 4. Shrinkwrap


def add_shrinkwrap(ob, target, offset=0.0, wrap_method='NEAREST_SURFACEPOINT',
                   wrap_mode='ON_SURFACE', vertex_group=None, project_axis=None,
                   use_positive_direction=True, use_negative_direction=True,
                   cull_face='OFF', name='ArmorShrinkwrap'):
    """Adds a non-destructive SHRINKWRAP modifier with controlled millimeter offset.

    Ideal for seating decorative borders, trim strips, or recessed overlays cleanly onto a
    curved armor guide shell with a guaranteed positive clearance (eliminating coplanar Z-fighting).
    """
    mod = ob.modifiers.new(name=name, type='SHRINKWRAP')
    mod.target = target
    mod.offset = float(offset)
    mod.wrap_method = wrap_method
    mod.wrap_mode = wrap_mode
    mod.cull_face = cull_face
    if vertex_group:
        mod.vertex_group = vertex_group
    if wrap_method == 'PROJECT' and project_axis:
        mod.use_project_x = 'X' in project_axis
        mod.use_project_y = 'Y' in project_axis
        mod.use_project_z = 'Z' in project_axis
        mod.use_positive_direction = bool(use_positive_direction)
        mod.use_negative_direction = bool(use_negative_direction)
    return mod


# ---------------------------------------------------------------- 5. Parametric Bézier Curves


def profile_dome(width, height, seg=14, sink=0.35):
    """2D cross-section `(x, y)` of a smooth domed ornamental rib whose crown points along +Y,
    with a gently rounded buried underside so smooth shading has zero sharp underside folds."""
    pts = [(width * math.cos(math.pi * j / seg), height * math.sin(math.pi * j / seg))
           for j in range(seg + 1)]
    # Smooth 5-point rounded underside arc instead of 2 sharp 70-deg corners
    for k in range(1, 5):
        ang = math.pi + math.pi * k / 5.0
        pts.append((width * 0.92 * math.cos(ang), sink * height * math.sin(ang)))
    return pts


def profile_leaf(width, height, sink=0.72):
    """2D cross-section `(x, y)` of a die-struck hollow-ground crest (matches chasing.leaf)."""
    half = [(0.0, 1.0), (0.07, 0.995), (0.15, 0.974), (0.33, 0.885), (0.58, 0.78),
            (0.83, 0.71), (0.938, 0.66), (0.989, 0.56), (1.0, 0.42), (0.985, 0.13), (0.91, 0.0)]
    sec = [(-x, z) for x, z in half[:0:-1]] + half
    return [(x * width, (height + sink) * z - sink) for x, z in sec]


def profile_chamfer_bar(width, height, chamfer=0.28, sink=0.25):
    """2D cross-section `(x, y)` of an architectural chamfered trim bar."""
    c = min(0.45, max(0.05, chamfer))
    return [
        (width * (1.0 - c), height),
        (-width * (1.0 - c), height),
        (-width, height * (1.0 - c)),
        (-width, 0.0),
        (-width * 0.75, -sink * height),
        (width * 0.75, -sink * height),
        (width, 0.0),
        (width, height * (1.0 - c)),
    ]


def make_profile_curve(name, profile_2d, closed=True, resolution_u=1, handle_type='POLY',
                       flip_winding=True):
    """Builds a hidden 2D Curve helper object usable as a Bézier `bevel_object`.

    Dense parametric profiles (`profile_dome`, `profile_leaf`) default to `handle_type='POLY'`
    so they keep exact cross-section vertex counts without 4x Bézier oversampling.
    `flip_winding=True` ensures CW winding in XY so Blender's bevel sweep emits outward normals.
    """
    cu = bpy.data.curves.new(name=name, type='CURVE')
    cu.dimensions = '2D'
    cu.resolution_u = int(resolution_u)
    pts = list(profile_2d)
    if flip_winding and len(pts) >= 3:
        arr = np.asarray(pts, dtype=float)
        signed_area = 0.5 * float(np.sum(arr[:, 0] * np.roll(arr[:, 1], -1) - np.roll(arr[:, 0], -1) * arr[:, 1]))
        if signed_area > 0.0:
            pts = list(reversed(pts))
    if handle_type == 'POLY':
        sp = cu.splines.new('POLY')
        sp.points.add(len(pts) - 1)
        for p, (x, y) in zip(sp.points, pts):
            p.co = (float(x), float(y), 0.0, 1.0)
    else:
        sp = cu.splines.new('BEZIER')
        sp.bezier_points.add(len(pts) - 1)
        for bp, (x, y) in zip(sp.bezier_points, pts):
            bp.co = (float(x), float(y), 0.0)
            bp.handle_left_type = handle_type
            bp.handle_right_type = handle_type
    sp.use_cyclic_u = bool(closed)
    ob = bpy.data.objects.new(name, cu)
    _link_object(ob)
    return mark_helper(ob, hide=True)


def _z_up_ref_y(T):
    """Exact Blender `Z_UP` local +Y axis for unit tangent `T` (verified against Blender 5.2)."""
    z = Vector((0.0, 0.0, 1.0))
    proj = z - T * z.dot(T)
    if proj.length < 1e-6:
        return Vector((0.0, -1.0 if T.z >= 0.0 else 1.0, 0.0))
    return proj.normalized()


def _compute_curve_tilts(pts_bl, desired_normals_bl, closed=False, twist_mode='MINIMUM'):
    """Computes per-control-point Bézier tilt (radians) so the bevel profile's local +Y crown
    aligns accurately with `desired_normals_bl` along the curve.

    Using `twist_mode='MINIMUM'` tracks Blender's parallel-transport frame from control point 0
    (whose initial +Y is `_z_up_ref_y(T[0])`), completely avoiding the vertical +/-Z pole
    singularity that `Z_UP` hits on upright armor S-scrolls.
    """
    n = len(pts_bl)
    pts = [Vector(p) for p in pts_bl]
    tangents = []
    for i in range(n):
        if closed:
            t = pts[(i + 1) % n] - pts[(i - 1) % n]
        elif i == 0:
            t = pts[1] - pts[0]
        elif i == n - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        if t.length < 1e-12:
            tangents.append(tangents[-1] if tangents else Vector((0.0, 0.0, 1.0)))
        else:
            tangents.append(t.normalized())

    tilts = []
    ref_y = _z_up_ref_y(tangents[0])
    for i in range(n):
        T = tangents[i]
        if twist_mode == 'Z_UP':
            ref_y = _z_up_ref_y(T)
        elif i > 0:
            q = tangents[i - 1].rotation_difference(T)
            ref_y = q @ ref_y
            ref_y = ref_y - T * ref_y.dot(T)
            ref_y = ref_y.normalized() if ref_y.length > 1e-8 else _z_up_ref_y(T)
        N_des = Vector(desired_normals_bl[i])
        N_proj = N_des - T * N_des.dot(T)
        if N_proj.length < 1e-8:
            tilts.append(tilts[-1] if tilts else 0.0)
            continue
        N_proj.normalize()
        # Verified in Blender 5.2: positive tilt rotates profile +Y from ref_y toward (T x ref_y)
        axis_90 = T.cross(ref_y).normalized()
        cos_a = max(-1.0, min(1.0, ref_y.dot(N_proj)))
        sin_a = max(-1.0, min(1.0, axis_90.dot(N_proj)))
        tilts.append(math.atan2(sin_a, cos_a))

    for i in range(1, len(tilts)):
        diff = tilts[i] - tilts[i - 1]
        while diff > math.pi:
            tilts[i] -= math.tau
            diff -= math.tau
        while diff < -math.pi:
            tilts[i] += math.tau
            diff += math.tau
    return tilts


def bezier_curve_object(name, points, handles=None, radii=None, tilts=None, closed=False,
                        resolution_u=16, bevel_depth=0.0, bevel_resolution=6,
                        bevel_object=None, fill_caps=True, twist_mode='MINIMUM',
                        slot='trim', space='three', parent=None):
    """Creates a native Blender 3D Bézier Curve object with parametric profile, radii, and tilts."""
    pts = to_blender_pts(points) if space == 'three' else np.asarray(points, float).reshape(-1, 3)
    cu = bpy.data.curves.new(name=name, type='CURVE')
    cu.dimensions = '3D'
    cu.resolution_u = int(resolution_u)
    cu.twist_mode = twist_mode
    cu.use_fill_caps = bool(fill_caps)
    if bevel_object is not None:
        cu.bevel_mode = 'OBJECT'
        cu.bevel_object = bevel_object
    else:
        cu.bevel_mode = 'ROUND'
        cu.bevel_depth = float(bevel_depth)
        cu.bevel_resolution = int(bevel_resolution)

    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(len(pts) - 1)
    for i, bp in enumerate(sp.bezier_points):
        bp.co = tuple(float(v) for v in pts[i])
        if handles is not None and handles[i] is not None:
            hl, hr = handles[i]
            bp.handle_left_type = 'FREE'
            bp.handle_right_type = 'FREE'
            bp.handle_left = tuple(to_blender_vec(hl)) if space == 'three' else tuple(float(v) for v in hl)
            bp.handle_right = tuple(to_blender_vec(hr)) if space == 'three' else tuple(float(v) for v in hr)
        else:
            bp.handle_left_type = 'AUTO'
            bp.handle_right_type = 'AUTO'
        if radii is not None:
            bp.radius = float(radii[i])
        if tilts is not None:
            bp.tilt = float(tilts[i])
    sp.use_cyclic_u = bool(closed)
    cu.materials.append(blend.material(slot))
    ob = bpy.data.objects.new(name, cu)
    _link_object(ob, parent=parent)
    if fill_caps and not closed:
        # Blender's Curve `use_fill_caps` creates end caps as separate disconnected faces;
        # a tiny WELD modifier seals the rim vertices into a watertight manifold solid.
        weld = ob.modifiers.new(name='SealCaps', type='WELD')
        weld.merge_threshold = 1e-6
    return ob


def surface_bezier_curve(name, surf, ctrl_2d, z0=0.0, width=0.0036, height=0.0036,
                         radii=None, handles_2d=None, profile='dome', closed=False,
                         resolution_u=18, taper=0.12, slot='trim', parent=None,
                         to_mesh=False, sharp_deg=38.0):
    """Maps a 2D sheet-space Bézier curve onto `surf` (`kit.Surface`), aligning cross-section
    orientation (`tilt`) to the exact analytical surface normal at every control point."""
    xy = np.asarray(ctrl_2d, dtype=float).reshape(-1, 2)
    n = len(xy)
    pts_3d = surf.map(np.column_stack([xy[:, 0], xy[:, 1], np.full(n, z0)]))
    normals_3d = np.array([surf.frame(float(x), float(y), z0)[:3, 2] for x, y in xy])
    pts_bl = blend.to_blender(pts_3d)
    normals_bl = blend.to_blender(normals_3d)

    handles_3d = None
    if handles_2d is not None:
        handles_3d = []
        for h in handles_2d:
            if h is None:
                handles_3d.append(None)
            else:
                hl2, hr2 = h
                p_pair = surf.map(np.array([[hl2[0], hl2[1], z0], [hr2[0], hr2[1], z0]]))
                handles_3d.append((p_pair[0], p_pair[1]))

    if radii is None:
        if closed or taper <= 0.0 or n < 3:
            radii_arr = np.ones(n)
        else:
            ds = np.linalg.norm(np.diff(xy, axis=0), axis=1)
            s = np.concatenate([[0.0], np.cumsum(ds)])
            total = max(float(s[-1]), 1e-9)
            u = s / total
            ease = np.clip(np.minimum(u, 1.0 - u) / max(taper, 1e-6), 0.0, 1.0)
            radii_arr = 0.08 + 0.92 * (np.sin(ease * math.pi * 0.5) ** 0.7)
    else:
        radii_arr = np.asarray(radii, dtype=float)

    if isinstance(profile, str):
        if profile == 'dome':
            prof_pts = profile_dome(width, height, seg=kit.dense(10 if width <= 0.0036 else 12, 6))
        elif profile == 'leaf':
            prof_pts = profile_leaf(width, height, sink=height * 0.22)
        elif profile == 'chamfer_bar':
            prof_pts = profile_chamfer_bar(width, height)
        else:
            raise ValueError(f'Unknown profile preset: {profile}')
    else:
        prof_pts = list(profile)

    prof_ob = make_profile_curve(f'{name}_profile', prof_pts, closed=True)
    tilts = _compute_curve_tilts(pts_bl, normals_bl, closed=closed, twist_mode='MINIMUM')
    ob = bezier_curve_object(
        name, pts_3d, handles=handles_3d, radii=radii_arr, tilts=tilts,
        closed=closed, resolution_u=kit.dense(resolution_u, max(6, resolution_u // 3)),
        bevel_object=prof_ob, fill_caps=True, twist_mode='MINIMUM', slot=slot,
        space='three', parent=parent,
    )
    if to_mesh:
        ob = realize_to_mesh(ob, sharp_deg=sharp_deg)
        bmesh_repair(ob.data, recalc_normals=True, fix_non_contiguous=True)
        prof_cu = prof_ob.data
        bpy.data.objects.remove(prof_ob, do_unlink=True)
        if prof_cu.users == 0:
            bpy.data.curves.remove(prof_cu)
    return ob


# ---------------------------------------------------------------- 6. Localized BMesh Build & Repair


def bmesh_repair(me, weld_dist=1e-6, degen_dist=1e-7, remove_loose=True,
                 recalc_normals=True, fix_non_contiguous=True, dissolve_zero_area=True):
    """Targeted, non-destructive-topology BMesh repair (never remeshes or subdivides)."""
    stats = {'welded': 0, 'loose_verts': 0, 'loose_edges': 0, 'degen_faces': 0, 'flipped_fixed': 0}
    bm = bmesh.new()
    bm.from_mesh(me)
    n0 = len(bm.verts)
    if weld_dist > 0:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld_dist)
        stats['welded'] = max(0, n0 - len(bm.verts))
    if degen_dist > 0:
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=degen_dist)
    if dissolve_zero_area:
        zero_f = [f for f in bm.faces if f.calc_area() < 1e-12]
        if zero_f:
            stats['degen_faces'] = len(zero_f)
            bmesh.ops.delete(bm, geom=zero_f, context='FACES')
    if remove_loose:
        loose_e = [e for e in bm.edges if not e.link_faces]
        if loose_e:
            stats['loose_edges'] = len(loose_e)
            bmesh.ops.delete(bm, geom=loose_e, context='EDGES')
        loose_v = [v for v in bm.verts if not v.link_edges]
        if loose_v:
            stats['loose_verts'] = len(loose_v)
            bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
    if recalc_normals and len(bm.faces):
        flipped_before = sum(1 for e in bm.edges if len(e.link_faces) == 2 and not e.is_contiguous)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        flipped_after = sum(1 for e in bm.edges if len(e.link_faces) == 2 and not e.is_contiguous)
        if fix_non_contiguous:
            stats['flipped_fixed'] = max(0, flipped_before - flipped_after)
    bm.to_mesh(me)
    bm.free()
    me.update()
    return stats


def bmesh_bevel_edges(me, edge_pred, offset=0.0015, segments=3, profile=0.5,
                      clamp_overlap=True, miter_outer='ARC'):
    """Applies a localized BMesh bevel ONLY to edges matching `edge_pred(bm_edge)`."""
    bm = bmesh.new()
    bm.from_mesh(me)
    targets = [e for e in bm.edges if edge_pred(e)]
    if not targets:
        bm.free()
        return 0
    if miter_outer.startswith('MITER_'):
        miter_outer = miter_outer[6:]
    bmesh.ops.bevel(
        bm,
        geom=targets,
        offset=float(offset),
        offset_type='OFFSET',
        segments=int(segments),
        profile=float(profile),
        affect='EDGES',
        clamp_overlap=bool(clamp_overlap),
        miter_outer=miter_outer,
    )
    bm.to_mesh(me)
    bm.free()
    me.update()
    return len(targets)


def bmesh_inset_faces(me, face_pred, thickness=0.003, depth=0.0,
                      use_even_offset=True, use_boundary=True, use_outset=False):
    """Insets selected faces locally (e.g., recessed panel borders or raised bezels)."""
    bm = bmesh.new()
    bm.from_mesh(me)
    targets = [f for f in bm.faces if face_pred(f)]
    if not targets:
        bm.free()
        return 0
    bmesh.ops.inset_region(
        bm,
        faces=targets,
        thickness=float(thickness),
        depth=float(depth),
        use_even_offset=bool(use_even_offset),
        use_boundary=bool(use_boundary),
        use_outset=bool(use_outset),
    )
    bm.to_mesh(me)
    bm.free()
    me.update()
    return len(targets)


def bmesh_bridge_loops(bm, edges_a, edges_b, cuts=0, profile_shape_factor=0.0, twist=0):
    """Bridges two BMesh edge loops smoothly (for localized cuffs, collars, and transitions)."""
    return bmesh.ops.bridge_loops(
        bm,
        edges=list(edges_a) + list(edges_b),
        use_pairs=False,
        use_cyclic=False,
        use_merge=False,
        twist_offset=int(twist),
    )


def bmesh_clean_slivers(me, aspect_limit=60.0, max_edge_len=0.0012, passes=2,
                        protect_boundary=True, protect_sharp=True, sharp_angle_deg=25.0):
    """Localized sliver cleanup: collapses the shortest interior edge of extreme sliver triangles
    (`longest^2 / (2*area) > aspect_limit`) ONLY when shorter than `max_edge_len` and off
    boundaries, material seams, and sharp creases."""
    total_collapsed = 0
    sharp_rad = math.radians(sharp_angle_deg)
    for _ in range(passes):
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        to_collapse = set()
        for f in bm.faces:
            if len(f.verts) != 3:
                continue
            area2 = 2.0 * f.calc_area()
            lens = [e.calc_length() for e in f.edges]
            longest = max(lens)
            if area2 < 1e-20 or (longest * longest) / area2 <= aspect_limit:
                continue
            for e in sorted(f.edges, key=lambda ed: ed.calc_length()):
                if e.calc_length() > max_edge_len:
                    break
                if len(e.link_faces) != 2:
                    if protect_boundary:
                        continue
                else:
                    f0, f1 = e.link_faces[0], e.link_faces[1]
                    if f0.material_index != f1.material_index:
                        continue
                    if protect_sharp and e.calc_face_angle(0.0) >= sharp_rad:
                        continue
                v_safe = True
                for v in e.verts:
                    if protect_boundary and any(len(ve.link_faces) != 2 for ve in v.link_edges):
                        v_safe = False
                        break
                    mats = {vf.material_index for vf in v.link_faces}
                    if len(mats) > 1:
                        v_safe = False
                        break
                if v_safe:
                    to_collapse.add(e)
                    break
        if not to_collapse:
            bm.free()
            break
        bmesh.ops.collapse(bm, edges=list(to_collapse), uvs=False)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-7)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        total_collapsed += len(to_collapse)
        bm.to_mesh(me)
        bm.free()
    if total_collapsed:
        me.update()
    return total_collapsed


def make_open_surface_object(name, surf, loop_2d, z0=0.0, step=0.003, grid=None, guides=None,
                             border_ring=0.0, slot='gold', parent=None, sharp_deg=38.0):
    """Builds a clean single-sided curved sheet mesh on `surf` (verifying outward analytical
    winding in Blender space so Solidify always extrudes inward cleanly).

    When `border_ring > 0`, builds a pure quad perimeter support loop (using kit's safe inset
    and uncross logic so acute tips never fold) around the triangulated interior. Adding this
    quad support ring before `SOLIDIFY` + `BEVEL` eliminates diagonal-triangle sawtooth ripples
    along curved beveled borders in Zebra shading!
    """
    step_s = step * kit.DETAIL
    # Keep uniform perimeter spacing matching the CDT cap grid so SOLIDIFY + BEVEL modifiers
    # never encounter acute sliver triangles along long straight segments.
    outer = kit.orient(kit.resample(loop_2d, step_s, closed=True), True)
    faces = []
    if border_ring > 0.0 and len(outer) >= 6:
        n_, _ = kit.normals_in(outer)
        d_prev = outer - np.roll(outer, 1, axis=0)
        n_prev = np.stack([-d_prev[:, 1], d_prev[:, 0]], axis=1)
        n_prev /= np.maximum(np.linalg.norm(n_prev, axis=1, keepdims=True), 1e-12)
        m_ = 1.0 / np.maximum(0.15, np.sum(n_ * n_prev, axis=1))
        m_ = m_ * kit._safe_inset(outer, n_, m_, border_ring)
        m_ = kit._uncross(outer, n_, m_, border_ring)
        inner_loop = outer + n_ * (border_ring * m_)[:, None]
        lo, hi = inner_loop.min(axis=0), inner_loop.max(axis=0)
        g = grid * kit.DETAIL if grid else step_s * 1.15
        pts = kit._hex(lo, hi, g)
        if guides is not None and len(guides):
            pts = pts[kit.min_dist(pts, guides) > g * 0.7]
            pts = np.vstack([pts, guides])
        clear = g * 0.55 if guides is None else min(g * 0.55, 0.0012)
        cap_xy, cap_tris, cap_idx = kit._cap(inner_loop, [inner_loop], pts, clear)
        n_out = len(outer)
        # Vertices: [0..n_out-1] = outer border, [n_out..2*n_out-1] = inner border, [2*n_out..] = interior
        vid = np.where(cap_idx >= 0, n_out + np.maximum(cap_idx, 0), -1)
        fresh = np.flatnonzero(vid < 0)
        vid[fresh] = 2 * n_out + np.arange(len(fresh))
        xy = np.vstack([outer, inner_loop, cap_xy[fresh]])
        for i in range(n_out):
            j = (i + 1) % n_out
            faces.append((i, j, n_out + j, n_out + i))
        faces.extend(tuple(int(v) for v in t) for t in vid[cap_tris].tolist())
    else:
        lo, hi = outer.min(axis=0), outer.max(axis=0)
        g = grid * kit.DETAIL if grid else step_s * 1.15
        pts = kit._hex(lo, hi, g)
        if guides is not None and len(guides):
            pts = pts[kit.min_dist(pts, guides) > g * 0.7]
            pts = np.vstack([pts, guides])
        clear = g * 0.55 if guides is None else min(g * 0.55, 0.0012)
        xy, tris, _ = kit._cap(outer, [outer], pts, clear)
        faces = [tuple(int(v) for v in t) for t in tris.tolist()]

    V3 = surf.map(np.column_stack([xy[:, 0], xy[:, 1], np.full(len(xy), z0)]))
    V_bl = blend.to_blender(V3)
    if faces:
        cx, cy = float(xy[:, 0].mean()), float(xy[:, 1].mean())
        n_surf = blend.to_blender(surf.frame(cx, cy, z0)[:3, 2].reshape(1, 3))[0]
        # Sample triangle normals to confirm analytical outward orientation
        sample_f = faces[::max(1, len(faces) // 64)]
        fn = np.array([np.cross(V_bl[f[1]] - V_bl[f[0]], V_bl[f[2]] - V_bl[f[0]]) for f in sample_f])
        if float(np.dot(fn.mean(axis=0), n_surf)) < 0.0:
            faces = [tuple(reversed(f)) for f in faces]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V_bl.tolist(), [], faces)
    me.materials.append(blend.material(slot))
    me.polygons.foreach_set('material_index', [0] * len(me.polygons))
    bmesh_repair(me, weld_dist=1e-6, degen_dist=1e-7, recalc_normals=False)
    me.shade_smooth()
    if sharp_deg is not None and hasattr(me, 'set_sharp_from_angle'):
        me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    ob = bpy.data.objects.new(name, me)
    _link_object(ob, parent=parent)
    return ob


def make_guide_surface(name, surf, x_range, y_range, z0=0.0, nx=48, ny=48, parent=None):
    """Builds a lightweight hidden quad grid mesh sampled from `surf`, used as a smooth target
    for `add_shrinkwrap()` or Geometry Nodes `SampleNearestSurface`."""
    xs = np.linspace(x_range[0], x_range[1], nx)
    ys = np.linspace(y_range[0], y_range[1], ny)
    XX, YY = np.meshgrid(xs, ys, indexing='ij')
    pts = surf.map(np.column_stack([XX.ravel(), YY.ravel(), np.full(XX.size, z0)]))
    faces = []
    for i in range(nx - 1):
        for j in range(ny - 1):
            a = i * ny + j
            faces.append((a, a + ny, a + ny + 1, a + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(blend.to_blender(pts).tolist(), [], faces)
    me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    _link_object(ob, parent=parent)
    return mark_helper(ob, hide=True)


# ---------------------------------------------------------------- 7. Boolean Operations


def add_boolean(ob, cutter, operation='UNION', solver='MANIFOLD', use_self=False,
                use_hole_tolerant=True, material_mode='TRANSFER', hide_cutter=True,
                name='ArmorBoolean'):
    """Adds a non-destructive BOOLEAN modifier when genuinely needed (e.g., fusing overlapping
    castings to eliminate internal coplanar faces or cutting crisp architectural windows)."""
    if hide_cutter:
        mark_helper(cutter, hide=True)
    if material_mode == 'TRANSFER' and cutter.type == 'MESH':
        for m in cutter.data.materials:
            if m is not None and m.name not in [om.name for om in ob.data.materials if om]:
                ob.data.materials.append(m)
    mod = ob.modifiers.new(name=name, type='BOOLEAN')
    mod.operation = operation
    mod.operand_type = 'OBJECT'
    mod.object = cutter
    mod.solver = solver
    mod.material_mode = material_mode
    if solver == 'EXACT':
        mod.use_self = bool(use_self)
        mod.use_hole_tolerant = bool(use_hole_tolerant)
    return mod
