"""Checks that the Object form stands and shoots like a real centaur archer would: feet flat on the
ground, the centre of mass over them, hind legs bent under the croup, arms at full draw, and no piece
running through another that it should clear.

    node tools/qa/export-poses.mjs tmp/poses.json
    blender -b --factory-startup --python-exit-code 1 -P tools/blender/stance_check.py -- \\
        public/models/sagittarius-classic-lite.glb tmp/poses.json [--rebuild estrutura] [--detail 2.0]

--rebuild builds those pieces from the current code instead of taking them from the GLB.
"""
import argparse
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import live  # noqa: E402

# pairs that must stay clear of each other in this form
CLEAR = [('elmo', 'manopla-d'), ('elmo', 'bracelete-d'), ('elmo', 'flecha'), ('elmo', 'corda'), ('elmo', 'ombreira-d'),
         ('elmo', 'ombreira-e'), ('elmo', 'asa-e'), ('elmo', 'asa-d'), ('peitoral', 'bracelete-d'), ('peitoral', 'corda'),
         ('peitoral', 'bracelete-e'), ('asa-d', 'bracelete-d'), ('asa-d', 'manopla-d'), ('asa-e', 'bracelete-e'),
         ('asa-e', 'arco'), ('asa-d', 'estrutura'), ('asa-e', 'estrutura'), ('asa-e', 'dorsal'), ('asa-d', 'dorsal'),
         ('saiote', 'coxal-d'), ('saiote', 'coxal-e'), ('saiote', 'cinturao'), ('saiote', 'peitoral'), ('saiote', 'estrutura'),
         ('arco', 'coxal-d'), ('coxal-d', 'cinturao'), ('coxal-e', 'cinturao'), ('peitoral', 'estrutura'), ('cinturao', 'estrutura'),
         ('dorsal', 'estrutura'), ('perneira-e', 'estrutura'), ('perneira-d', 'estrutura'), ('peitoral', 'ombreira-d'),
         ('peitoral', 'ombreira-e'), ('ombreira-d', 'bracelete-d'), ('ombreira-e', 'bracelete-e')]


def hull(points):
    p = sorted(set(map(tuple, np.round(points, 4))))
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def half(ps):
        h = []
        for x in ps:
            while len(h) > 1 and cross(h[-2], h[-1], x) <= 0:
                h.pop()
            h.append(x)
        return h[:-1]
    return np.array(half(p) + half(p[::-1]))


def margin(h, q):
    """Distance from q to the nearest edge of the counter-clockwise hull h, negative outside."""
    e, d = np.roll(h, -1, 0) - h, q - h
    return float(np.min((e[:, 0] * d[:, 1] - e[:, 1] * d[:, 0]) / np.linalg.norm(e, axis=1)))


def angle(a, b):
    return math.degrees(math.acos(np.clip(np.dot(a, b) / np.linalg.norm(a) / np.linalg.norm(b), -1, 1)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('glb')
    ap.add_argument('poses')
    ap.add_argument('--rebuild', default='')
    ap.add_argument('--detail', type=float)
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    if args.detail:
        from armorkit import kit
        kit.DETAIL = args.detail
    scn = bpy.context.scene
    for ob in list(scn.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    scn['live'], live.SCENE['name'] = True, scn.name
    placed = live.assemble(args.poses, os.path.abspath(args.glb), rebuild=[p for p in args.rebuild.split(',') if p])
    with open(args.poses, encoding='utf-8') as f:
        J = {k: np.array(v) for k, v in json.load(f)['archer'].items()}
    from sagittarius.frame import STANCE, archer

    world, soup, trees, area, first = {}, {}, {}, 0.0, np.zeros(3)
    for part, root in placed.items():
        V, T, n = [], [], 0
        for ob in [root] + list(root.children_recursive):
            if ob.type != 'MESH' or ob.hide_render:
                continue
            me = ob.data
            v = np.empty(len(me.vertices) * 3)
            me.vertices.foreach_get('co', v)
            W = np.array(ob.matrix_world)
            v = v.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]
            v = np.stack([v[:, 0], v[:, 2], -v[:, 1]], axis=1)  # back to y up
            me.calc_loop_triangles()
            t = np.empty(len(me.loop_triangles) * 3, int)
            me.loop_triangles.foreach_get('vertices', t)
            t = t.reshape(-1, 3)
            if ob.name.endswith(':corda'):
                trees['corda'] = BVHTree.FromPolygons(v.tolist(), t.tolist())
                continue
            V.append(v), T.append(t + n)
            n += len(v)
        V, T = np.vstack(V), np.vstack(T)
        world[part] = V
        a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
        s = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
        area, first = area + s.sum(), first + ((a + b + c) / 3 * s[:, None]).sum(0)
        if any(part in pair for pair in CLEAR):
            trees[part], soup[part] = BVHTree.FromPolygons(V.tolist(), T.tolist()), (V, T)
    com = first / area  # every piece is a cast shell of about the same thickness

    failed = []

    def check(name, value, lo, hi, unit=''):
        ok = lo <= value <= hi
        failed.extend([] if ok else [name])
        print(f"[stance] {'ok  ' if ok else 'FAIL'} {name}: {value:.3f}{unit}  [{lo:g} .. {hi:g}]", flush=True)

    # --- the ground
    legs = STANCE['legs']
    feet = {'bota dianteira': world['estrutura'], 'bota traseira esq.': world['perneira-e'], 'bota traseira dir.': world['perneira-d']}
    contact = []
    for name, V in feet.items():
        y = float(V[:, 1].min())
        check(f'{name}, altura da sola', y, -0.006, 0.006, ' m')
        contact.append(V[V[:, 1] < y + 0.006][:, [0, 2]])
    h = hull(np.vstack(contact))
    print(f'[stance]      centro de massa {np.round(com, 3).tolist()}')
    check('centro de massa dentro do apoio', margin(h, com[[0, 2]]), 0.03, 9, ' m')

    # --- the hind legs
    for side in ('hindL', 'hindR'):
        hip, stifle, ankle = (np.array(legs[side][k], float) for k in ('hip', 'stifle', 'ankle'))
        check(f'{side}: joelho a frente do quadril', stifle[0] - hip[0], 0.02, 0.3, ' m')
        check(f'{side}: pe atras do joelho', stifle[0] - ankle[0], 0.2, 0.5, ' m')
        check(f'{side}: angulo do joelho', angle(hip - stifle, ankle - stifle), 95, 160, ' graus')

    # --- the archer: the frame's arms and neck follow the joints the site poses its pieces on
    here = archer()
    for joint, p in J.items():
        check(f'estrutura x site, {joint}', float(np.linalg.norm(here[joint] - p)), 0, 0.001, ' m')
    aim = J['aim']
    fore = J['wristR'] - J['elbowR']
    line_y = J['nock'][1] + aim[1] * np.dot(J['elbowR'] - J['nock'], aim)
    check('antebraco da corda x flecha', angle(fore, aim), 0, 25, ' graus')
    check('cotovelo da corda acima da flecha', J['elbowR'][1] - line_y, -0.01, 0.10, ' m')
    check('flexao do braco do arco', 180 - angle(J['shoulderL'] - J['elbowL'], J['wristL'] - J['elbowL']), 5, 25, ' graus')
    check('linha dos ombros x flecha', angle(J['shoulderL'] - J['shoulderR'], aim), 0, 20, ' graus')
    check('giro do quadril', STANCE['hipTwist'], 0, 35, ' graus')
    check('giro do peito sobre o quadril', STANCE['twist'] - STANCE['hipTwist'], 0, 35, ' graus')

    # --- clearances (a wing's root sits on the back plate, so only what lies beyond it counts there)
    for a, b in CLEAR:
        pairs = trees[a].overlap(trees[b])
        if a.startswith('asa-') and b == 'dorsal':
            x, y, z = placed[a].matrix_world.translation
            root, (V, T) = np.array([x, z, -y]), soup[a]
            far = np.linalg.norm(V[T].mean(1) - root, axis=1) > 0.17
            pairs = [p for p in pairs if far[p[0]]]
        hits = len(pairs)
        if hits:
            failed.append(f'{a} x {b}')
        print(f"[stance] {'FAIL' if hits else 'ok  '} {a} x {b}: {hits} pares de faces cruzadas", flush=True)
    print(f"[stance] {'FAIL: ' + '; '.join(failed) if failed else 'PASS'}", flush=True)
    if failed:
        raise RuntimeError(f'{len(failed)} stance checks failed')


main()
