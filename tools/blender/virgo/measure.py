"""Measures the shapes of the classic Virgo cloth on the game model (docs/pipeline-das-armaduras.md, 4.12).

    blender -b --factory-startup -P tools/blender/qa_reference.py -- bake \\
        Armaduras_Classicas/06_Virgem_Shaka.glb tmp/ref/virgem.blend
    blender -b --factory-startup -P tools/blender/virgo/measure.py -- \\
        tmp/ref/virgem.blend tools/blender/virgo/shapes.json

The reference, posed on its own wearer by qa_reference.py (the game model's proportions, our stance), is
read along rays: each surface below has a frame (an origin, an axis and a front), stations along the
axis and angles around it. A ray comes in from outside toward the axis; the first face it meets, if that
face looks back at the ray, is the outside of the plate there. A ray that first meets the inside of a
face has come in through an opening, and the cell stays empty.

Two things are kept, both smoothed so that what is kept is the shape and not the game's mesh (neither its
vertices nor its faces reach shapes.json, the build or the site):

- per surface, the radius over the cells that were hit: a normalised Gaussian (8 deg around, 1.5 cm
  along), stored every 7.5 deg and 1.5 cm (mm). The empty cells take their neighbours' value, so a plate
  can run a little past the reference's edge;
- per piece, its outline on its surface: the cells it covers (inside the piece's window of angles and
  stations, and made symmetric when the piece is) are blurred and cut at one half by marching squares,
  then resampled and smoothed. Outlines are lists of [theta deg, h m]: theta 0 is the frame's front and 90
  its +x (the frame's X = Y x Z), h runs along the axis Y. Outer loops turn counter-clockwise (theta to
  the right, h up), holes clockwise.

The builders (virgo/surfaces.py) wrap plates on these surfaces inside these outlines.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

FINE_H, FINE_A = 0.0075, 3.75  # sampling
STEP_H, STEP_A = 0.015, 7.5  # stored radii
SIGMA_A, SIGMA_H = 8.0, 0.015  # radius smoothing (deg, m)
EDGE_SIGMA = 1.2  # outline blur, in fine cells


def aim(frm, to, front=(0, 0, 1)):
    """The frame of three/pose.ts aimPose: +y from `to` back to `frm`, z the front made square to it."""
    Y = -(np.subtract(to, frm))
    Y = Y / np.linalg.norm(Y)
    Z = np.asarray(front, float) - Y * np.dot(front, Y)
    Z = Z / np.linalg.norm(Z)
    return Y, Z


def surfaces(J):
    """The surfaces measured, from the posed joints J (qa_reference's <bake>.joints.json).
    sym: the surface is made mirror-symmetric about theta 0 (the wearer's midline)."""
    up, front = (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
    chest, waist = np.array(J['chest']), np.array(J['waist'])
    S = {}
    # the cuirass and its collar, around a vertical axis a little behind the chest joint
    S['tronco'] = dict(meshes=['CLOTH_body'], origin=chest + (0, 0, -0.008), Y=up, Z=front, h=(-0.25, 0.26),
                       R=0.32, sym=True)
    # the pauldron and its half of the V, around the line of the shoulders (axis toward -x, so theta 90 is up)
    S['ombreira'] = dict(meshes=['CLOTH_pad'], origin=(0.0, 1.43, 0.0), Y=(-1.0, 0.0, 0.0), Z=front,
                         h=(-0.37, 0.0), R=0.36)
    # the caps under the pauldrons
    S['calota'] = dict(meshes=['CLOTH_shoulders2'], origin=(0.0, 1.43, 0.0), Y=(-1.0, 0.0, 0.0), Z=front,
                       h=(-0.27, -0.10), R=0.30)
    # the skirt's four flaps, and the belt over the top of them, around the waist
    hips = dict(origin=waist, Y=up, Z=front, h=(-0.19, 0.22), R=0.34, sym=True)
    S['saiote_frente'] = dict(hips, meshes=['CLOTH_west_F'])
    S['saiote_lado'] = dict(hips, meshes=['CLOTH_west_S'])
    S['saiote_tras'] = dict(hips, meshes=['CLOTH_west_B'])
    S['cinto'] = dict(hips, meshes=['CLOTH_body', 'CLOTH_west_S', 'CLOTH_west_F', 'CLOTH_west_B'], h=(0.06, 0.24))
    # the limbs, each along its bone (origin at the upper joint, -y down the bone); a single game mesh
    # holds both arms or both legs, so only the faces on the left are read
    for name, a, b, mesh, h in (
        ('bracal', 'shoulder', 'elbow', 'CLOTH_arms', (-0.26, 0.07)),
        ('bracelete', 'elbow', 'wrist', 'CLOTH_arms', (-0.29, 0.05)),
        ('manopla', 'wrist', 'hand', 'CLOTH_globe', (-0.21, 0.04)),
        ('coxal', 'hip', 'knee', 'CLOTH_legs', (-0.46, -0.05)),
        ('perneira', 'knee', 'ankle', 'CLOTH_legs', (-0.62, 0.07)),
    ):
        Y, Z = aim(J[a], J[b])
        S[name] = dict(meshes=[mesh], origin=J[a], Y=tuple(Y), Z=tuple(Z), h=h, R=0.16, left=True)
    # the boot, along the foot from behind the heel to past the toe (theta 0 is up)
    ankle = np.array(J['ankle'])
    heel = (ankle[0], 0.06, ankle[2] - 0.11)
    toe = (ankle[0], 0.06, ankle[2] + 0.25)
    Y, Z = aim(heel, toe, up)
    S['bota'] = dict(meshes=['CLOTH_legs'], origin=heel, Y=tuple(Y), Z=tuple(Z), h=(-0.36, 0.02), R=0.16, left=True)
    # the head under the helmet the game model leaves out: face and hair, on a sphere whose poles are the
    # ears (Y toward -x, so theta 0 is the face, 90 the crown, 180 the nape), rows from +x (psi -90) to -x
    face = np.array(J['head']) + (0, 0.065, 0.0)
    S['cabeca'] = dict(meshes=['FACE_normal', 'PARTS_hair'], origin=face, Y=(-1.0, 0.0, 0.0), Z=front,
                       R=0.30, kind='sphere', sym=True)
    return S


# Each piece's outline: its surface, its window of angles (unwrapped, deg) and of stations (m), and the
# angle it is mirrored about when it is symmetric. Limb guards open on a seam at the inner back (225 deg on
# the left limbs) so that they can be cast as one plate; their rows are filled between the first and the last
# angle covered (`fill`), because the reference's inner side, between the legs, reads with holes.
PIECES = {
    'peitoral': dict(surface='tronco', a=(-88, 88), sym=0),
    'dorsal': dict(surface='tronco', a=(92, 268), sym=180),
    'ombreira': dict(surface='ombreira', a=(-110, 250)),
    'calota': dict(surface='calota', a=(-60, 240)),
    'saiote_frente': dict(surface='saiote_frente', a=(-70, 70), sym=0),
    'saiote_lado': dict(surface='saiote_lado', a=(12, 178)),
    'saiote_tras': dict(surface='saiote_tras', a=(110, 250), sym=180),
    'bracal': dict(surface='bracal', a=(-133, 223), h=(-0.212, 0.07), fill=True),
    'bracelete': dict(surface='bracelete', a=(-133, 223), h=(-0.252, 0.004), fill=True),
    'coxal': dict(surface='coxal', a=(-133, 223), h=(-0.372, -0.05), fill=True),
    'perneira': dict(surface='perneira', a=(-133, 223), h=(-0.555, 0.07), fill=True),
}


def site_bvh(names, left=False):
    """One BVH of the named baked meshes, in site axes; `left` keeps only the faces on the wearer's left."""
    V, F = [], []
    for name in names:
        ob = bpy.data.objects.get(name)
        if ob is None:
            raise KeyError(f'{name} not in the baked reference')
        me = ob.data
        off = len(V)
        for v in me.vertices:
            w = ob.matrix_world @ v.co
            V.append(Vector((w.x, w.z, -w.y)))
        F += [tuple(off + i for i in p.vertices) for p in me.polygons
              if not left or (ob.matrix_world @ p.center).x > -0.004]
    return BVHTree.FromPolygons(V, F)


def sample(bvh, s):
    """Radii on the cells of a surface: rows along the axis (a cylinder) or by latitude (a sphere)."""
    O, Y, Z = (np.asarray(s[k], float) for k in ('origin', 'Y', 'Z'))
    X = np.cross(Y, Z)
    sphere = s.get('kind') == 'sphere'
    hs = np.radians(np.arange(-90, 90 + 1e-9, FINE_A)) if sphere else np.arange(s['h'][0], s['h'][1] + 1e-9, FINE_H)
    th = np.radians(np.arange(0, 360, FINE_A))
    R = s['R']
    r = np.full((len(hs), len(th)), np.nan)
    for i, h in enumerate(hs):
        for j, t in enumerate(th):
            d = math.sin(t) * X + math.cos(t) * Z
            if sphere:
                d, at = math.cos(h) * d + math.sin(h) * Y, O
            else:
                at = O + Y * h
            hit, n, _, dist = bvh.ray_cast(Vector(at + d * R), Vector(-d), R)
            if hit is None or dist >= R - 1e-4 or np.dot(np.asarray(n), d) <= 0:
                continue
            r[i, j] = R - dist
    return hs, th, r


def mirrored(a):
    """theta -> -theta on a periodic grid whose column 0 is theta 0."""
    return np.roll(a[:, ::-1], 1, axis=1)


def blur(a, sa, sh, periodic=True):
    """Separable Gaussian: sa cells around (periodic), sh cells along (clamped)."""
    out = np.zeros_like(a)
    n = max(1, int(math.ceil(3 * sa)))
    for o in range(-n, n + 1):
        w = math.exp(-0.5 * (o / sa) ** 2)
        out += w * (np.roll(a, o, axis=1) if periodic else np.pad(a, ((0, 0), (n, n)))[:, n - o:n - o + a.shape[1]])
    res = np.zeros_like(out)
    m = max(1, int(math.ceil(3 * sh)))
    for o in range(-m, m + 1):
        w = math.exp(-0.5 * (o / sh) ** 2)
        res += w * out[np.clip(np.arange(a.shape[0]) - o, 0, a.shape[0] - 1)]
    return res


def smooth_radii(r):
    mask = np.isfinite(r).astype(float)
    sa, sh = SIGMA_A / FINE_A, SIGMA_H / FINE_H
    num, den = blur(np.where(mask > 0, r, 0.0), sa, sh), blur(mask, sa, sh)
    sm = np.where(den > 1e-3, num / np.maximum(den, 1e-9), np.nan)
    for axis in (1, 0):  # what is still empty takes the nearest filled cell, around first, then along
        for _ in range(sm.shape[axis]):
            holes = ~np.isfinite(sm)
            if not holes.any():
                break
            if axis == 1:
                a, b = np.roll(sm, 1, axis=1), np.roll(sm, -1, axis=1)
            else:
                a, b = np.vstack([sm[1:], sm[-1:]]), np.vstack([sm[:1], sm[:-1]])
            sm = np.where(holes, np.where(np.isfinite(a), a, b), sm)
    return sm


# ---------------------------------------------------------------- outlines

def marching_squares(F, iso=0.5):
    """Closed contours of F at iso, as lists of (row, col) points (F is padded with zeros first)."""
    F = np.pad(F, 1)
    ny, nx = F.shape
    def edge_pt(i0, j0, i1, j1):
        a, b = F[i0, j0], F[i1, j1]
        t = (iso - a) / (b - a)
        return (i0 + (i1 - i0) * t - 1, j0 + (j1 - j0) * t - 1)
    segs = []
    for i in range(ny - 1):
        for j in range(nx - 1):
            v = [F[i, j], F[i, j + 1], F[i + 1, j + 1], F[i + 1, j]]
            c = sum(1 << k for k, x in enumerate(v) if x > iso)
            if c in (0, 15):
                continue
            E = {  # edges: bottom (i, j)-(i, j+1), right, top, left
                'b': ((i, j), (i, j + 1)), 'r': ((i, j + 1), (i + 1, j + 1)),
                't': ((i + 1, j + 1), (i + 1, j)), 'l': ((i + 1, j), (i, j)),
            }
            key = lambda e: (min(E[e]), max(E[e]))
            pairs = {
                1: [('l', 'b')], 2: [('b', 'r')], 3: [('l', 'r')], 4: [('r', 't')], 6: [('b', 't')],
                7: [('l', 't')], 8: [('t', 'l')], 9: [('t', 'b')], 11: [('t', 'r')], 12: [('r', 'l')],
                13: [('r', 'b')], 14: [('b', 'l')],
            }
            if c in (5, 10):
                centre = sum(v) / 4 > iso
                if c == 5:
                    pairs[5] = [('l', 't'), ('r', 'b')] if centre else [('l', 'b'), ('r', 't')]
                else:
                    pairs[10] = [('b', 'l'), ('t', 'r')] if centre else [('b', 'r'), ('t', 'l')]
            for e0, e1 in pairs[c]:
                segs.append((key(e0), key(e1), edge_pt(*E[e0][0], *E[e0][1]), edge_pt(*E[e1][0], *E[e1][1])))
    # chain the segments by their shared edges
    by = {}
    for k, s in enumerate(segs):
        by.setdefault(s[0], []).append(k)
        by.setdefault(s[1], []).append(k)
    used, loops = set(), []
    for k0 in range(len(segs)):
        if k0 in used:
            continue
        loop, k, at = [], k0, segs[k0][0]
        while k not in used:
            used.add(k)
            a, b, pa, pb = segs[k]
            nxt, pt = (b, pb) if at == a else (a, pa)
            loop.append(pt)
            at = nxt
            k = next((m for m in by[at] if m not in used), k)
        if len(loop) > 4:
            loops.append(np.array(loop))
    return loops


def area(P):
    x, y = P[:, 0], P[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def inside(p, P):
    x, y = p
    c = False
    for (x0, y0), (x1, y1) in zip(P, np.roll(P, -1, axis=0)):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            c = not c
    return c


def resample(P, step):
    seg = np.linalg.norm(np.roll(P, -1, axis=0) - P, axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    n = max(12, int(s[-1] / step))
    t = np.linspace(0, s[-1], n, endpoint=False)
    Q = np.vstack([P, P[:1]])
    return np.stack([np.interp(t, s, Q[:, 0]), np.interp(t, s, Q[:, 1])], axis=1)


def relax(P, passes=3):
    for _ in range(passes):
        P = 0.25 * np.roll(P, 1, axis=0) + 0.5 * P + 0.25 * np.roll(P, -1, axis=0)
    return P


def outlines(cover, spec, surf, R0):
    """The piece's loops in (theta deg, h) from the fine coverage of its surface."""
    n_h, n_a = cover.shape
    a0, a1 = spec['a']
    cols = np.arange(int(round(a0 / FINE_A)), int(round(a1 / FINE_A)) + 1)
    C = cover[:, cols % n_a].astype(float)
    hs = surf['h'][0] + np.arange(n_h) * FINE_H
    if spec.get('fill'):
        for row in C:
            on = np.flatnonzero(row > 0)
            if len(on):
                row[on[0]:on[-1] + 1] = 1.0
    if 'h' in spec:
        C[(hs < spec['h'][0] - 1e-9) | (hs > spec['h'][1] + 1e-9)] = 0.0
    if 'sym' in spec:  # mirror about the given angle: column of theta -> column of 2 sym - theta
        th = cols * FINE_A
        partner = np.array([np.argmin(np.abs(th - (2 * spec['sym'] - t))) for t in th])
        C = 0.5 * (C + C[:, partner])
    C = blur(C, EDGE_SIGMA, EDGE_SIGMA, periodic=False)
    loops = []
    for L in marching_squares(C):
        theta = (cols[0] + L[:, 1]) * FINE_A
        h = surf['h'][0] + L[:, 0] * FINE_H
        P = np.stack([np.radians(theta) * R0, h], axis=1)  # sheet metres, to resample evenly
        if abs(area(P)) < 4e-4:  # crumbs under 2 x 2 cm
            continue
        P = relax(resample(P, 0.006), 3)
        loops.append(P)
    out = {'outer': [], 'holes': []}
    for k, P in enumerate(loops):
        depth = sum(inside(P[0], Q) for m, Q in enumerate(loops) if m != k)
        hole = depth % 2 == 1
        if (area(P) > 0) == hole:
            P = P[::-1]
        pts = [[round(math.degrees(x / R0), 2), round(float(y), 4)] for x, y in P]
        out['holes' if hole else 'outer'].append(pts)
    out['outer'].sort(key=len, reverse=True)
    return out


def main():
    argv = sys.argv[sys.argv.index('--') + 1:]
    src, out = argv[0], argv[1]
    joints = json.load(open(src[:-6] + '.joints.json', encoding='utf-8'))
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(src))
    doc = {'note': 'Smoothed section radii and piece outlines of the classic Virgo cloth, measured by '
                   'tools/blender/virgo/measure.py on the game model posed on its own wearer. No game mesh '
                   'data: see the module docstring.',
           'joints': joints, 'step_h': STEP_H, 'step_a': STEP_A, 'surfaces': {}, 'pieces': {}}
    S = surfaces(joints)
    covers = {}
    for name, s in S.items():
        hs, th, r = sample(site_bvh(s['meshes'], s.get('left', False)), s)
        hit = np.isfinite(r)
        if s.get('sym'):  # the midline: theta 0 on a cylinder, psi 0 (the middle row) on a sphere
            m = r[::-1] if s.get('kind') == 'sphere' else mirrored(r)
            r = np.where(hit & np.isfinite(m), 0.5 * (r + m), np.where(hit, r, m))
        sm = smooth_radii(r)
        covers[name] = np.isfinite(r)
        R0 = float(np.nanmedian(r))
        sphere = s.get('kind') == 'sphere'
        k_h, k_a = (2 if sphere else int(round(STEP_H / FINE_H))), int(round(STEP_A / FINE_A))
        coarse = sm[::k_h, ::k_a]
        doc['surfaces'][name] = {
            'kind': s.get('kind', 'cylinder'), 'meshes': s['meshes'], 'origin': [round(float(v), 4) for v in s['origin']],
            'Y': [round(float(v), 6) for v in s['Y']], 'Z': [round(float(v), 6) for v in s['Z']],
            # rows: stations from h0 every step_h (m), or on a sphere latitudes from -90 every step_a (deg)
            'h0': -90.0 if sphere else round(float(hs[0]), 4), 'n_h': coarse.shape[0], 'n_a': coarse.shape[1],
            'R0': round(R0, 4), 'r_mm': [[round(float(v) * 1000, 1) for v in row] for row in coarse],
        }
        print(f'[measure] {name}: {hit.mean():.0%} of {r.size} rays hit, r {np.nanmin(r):.3f}..{np.nanmax(r):.3f}, '
              f'R0 {R0:.3f}', flush=True)
    for name, spec in PIECES.items():
        surf = doc['surfaces'][spec['surface']]
        o = outlines(covers[spec['surface']], spec, S[spec['surface']], surf['R0'])
        doc['pieces'][name] = {'surface': spec['surface'], **o}
        print(f'[measure] {name}: {len(o["outer"])} outer ({", ".join(str(len(p)) for p in o["outer"])} pts), '
              f'{len(o["holes"])} holes', flush=True)
    with open(out, 'w', encoding='utf-8') as fh:
        json.dump(doc, fh, separators=(',', ':'))
    print(f'[measure] -> {out} ({os.path.getsize(out) / 1024:.0f} KiB)')


if __name__ == '__main__':
    main()
