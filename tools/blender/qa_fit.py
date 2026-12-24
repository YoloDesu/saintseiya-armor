"""Fits where our worn pieces sit to the reference game model, by silhouette (docs/pipeline-das-armaduras.md, 8.4).

Background only. Like qa_silhouette.py it assembles our worn form and poses the game character on the
wearer's joints, then moves one group of pieces as the site would place them (the same aimPose and P as
sagittarius.model.ts) and searches, by coordinate descent with combined moves and bounds, the joints and
scales that give the best mean IoU over the group's views. The answer is a starting point: copy it into
the model, then check the crossings (qa_crossings.py) in every form.

    blender -b --factory-startup --python-exit-code 1 -P tools/blender/qa_fit.py -- legs tmp/fit-legs.json \
        --poses tmp/poses.json [--iters 3] [--init '{"tx": 0.92}'] [--fixed elbx,elbz] [--gap 0.004]

Groups: legs (hips, knees, ankles, thigh and greave scales; --gap keeps the two legs that far apart),
arms (elbow, wrist, hand, bracer and glove scales), trunk, shoulders, helmet, wings. With --iters 0 it
only scores --init.
"""
import argparse
import json
import math
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import bpy, numpy as np
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index('--') + 1:]
ap = argparse.ArgumentParser()
ap.add_argument('group'); ap.add_argument('out')
ap.add_argument('--iters', type=int, default=4)
ap.add_argument('--pixels', type=int, default=450)
ap.add_argument('--glb', default=os.path.join(ROOT, 'public/models/sagittarius-classic-lite.glb'))
ap.add_argument('--ref', default=os.path.join(ROOT, 'Armaduras_Classicas/09_Sagitario_Aiolos.glb'))
ap.add_argument('--poses', required=True)
ap.add_argument('--init', default='')
ap.add_argument('--gap', type=float, default=0.004)
ap.add_argument('--fixed', default='')
args = ap.parse_args(argv)

bpy.ops.wm.read_factory_settings(use_empty=True)
import live
from armorkit import blend
scn = bpy.context.scene
scn['live'] = True
live.SCENE['name'] = scn.name
placed = live.assemble(args.poses, args.glb, form='worn', into='ours')

# --- the reference, posed and scaled as in score.py (current B)
from qa_reference import JOINTS
B = dict(JOINTS)
ref = bpy.data.collections.new('ref'); scn.collection.children.link(ref)
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=args.ref)
new = [o for o in bpy.data.objects if o not in before]
for o in new:
    for c in list(o.users_collection): c.objects.unlink(o)
    ref.objects.link(o)
arm = next(o for o in new if o.type == 'ARMATURE')
def site2b(v): return Vector((v[0], -v[2], v[1]))
pb = arm.pose.bones
def head(n): return arm.matrix_world @ pb[n].head
def aim(name, child, target):
    bpy.context.view_layer.update()
    h, c = head(name), head(child)
    R = (c - h).rotation_difference(Vector(target).normalized()).to_matrix().to_4x4()
    mw = arm.matrix_world
    hl = mw.inverted() @ h
    Rl = (mw.inverted().to_3x3() @ R.to_3x3() @ mw.to_3x3()).to_4x4()
    pb[name].matrix = Matrix.Translation(hl) @ Rl @ Matrix.Translation(-hl) @ pb[name].matrix
    bpy.context.view_layer.update()
d = lambda a, b: site2b(np.subtract(B[b], B[a]))
for s, k in (('L', 1), ('R', -1)):
    m = lambda v: Vector((v.x * k, v.y, v.z))
    aim(f'{s}Leg1', f'{s}Leg2', m(d('hip', 'knee'))); aim(f'{s}Leg2', f'{s}Foot', m(d('knee', 'ankle')))
    aim(f'{s}Arm1', f'{s}Arm2', m(d('shoulder', 'elbow'))); aim(f'{s}Arm2', f'{s}handXR', m(d('elbow', 'wrist')))
    aim(f'{s}handXR', f'{s}Middle1', m(d('wrist', 'hand')))
dg = bpy.context.evaluated_depsgraph_get()
lo = 9
for o in new:
    if o.type == 'MESH' and o.name.startswith('Mesh_CLOTH_foots'):
        ev = o.evaluated_get(dg); me = ev.to_mesh()
        lo = min(lo, min((o.matrix_world @ v.co).z for v in me.vertices)); ev.to_mesh_clear()
lm = {n: head(n) for n in ('LArm1', 'LLeg1', 'LLeg2')}
s = np.mean([B['shoulder'][1] / (lm['LArm1'].z - lo), B['hip'][1] / (lm['LLeg1'].z - lo), B['knee'][1] / (lm['LLeg2'].z - lo)])
arm.matrix_world = Matrix.Translation((0, 0, -lo * s)) @ Matrix.Scale(s, 4) @ arm.matrix_world
bpy.context.view_layer.update()

GROUPS = {
    'legs': dict(ours=['coxal-e', 'coxal-d', 'perneira-e', 'perneira-d'], ref=['CLOTH_legs', 'CLOTH_foots', 'CLOTH_footsobj'],
                 views=['front:0:0:0,0.58,0:1.25', 'left:90:0:0,0.58,0:1.25']),
    'trunk': dict(ours=['peitoral', 'dorsal', 'cinturao', 'saiote'], ref=['CLOTH_body2', 'modelOPT_00'],
                  views=['front:0:0:0,1.3,0:0.95', 'left:90:0:0,1.3,0:0.95']),
    'shoulders': dict(ours=['ombreira-e', 'ombreira-d'], ref=['CLOTH_shoulder1'],
                      views=['front:0:0:0,1.5,0:1.0', 'left:90:0:0,1.5,0:1.0', 'top:0:89.9:0,1.5,0:1.0']),
    'helmet': dict(ours=['elmo'], ref=['CLOTH_helmet'],
                   views=['front:0:0:0,1.76,0:0.62', 'left:90:0:0,1.76,0:0.62', 'top:0:89.9:0,1.76,0:0.62']),
    'wings': dict(ours=['asa-e', 'asa-d'], ref=['CLOTH_wing1', 'CLOTH_wing2'],
                  views=['front:0:0:0,1.05,0:2.3']),
    'arms': dict(ours=['bracelete-e', 'manopla-e'], ref=['CLOTH_arms2', 'CLOTH_globe'],
                 views=['front:0:0:0.3,1.03,0:0.5', 'left:90:0:0.3,1.03,0:0.5']),
}
G = GROUPS[args.group]
for part, root in placed.items():
    show = part in G['ours']
    for ob in [root] + list(root.children_recursive): ob.hide_render = not show
for ob in bpy.data.collections['ours'].objects:
    if ob.name.endswith(':corda'): ob.hide_render = True
for o in new:
    if o.type == 'MESH':
        o.hide_render = o.name.removeprefix('Mesh_') not in G['ref']

r = scn.render
r.engine = 'BLENDER_WORKBENCH'
r.resolution_x = r.resolution_y = args.pixels
r.film_transparent = True
r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'
scn.display.shading.light = 'FLAT'
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
scn.collection.objects.link(cam); scn.camera = cam
cam.data.type = 'ORTHO'; cam.data.clip_end = 50
layers = {lc.name: lc for lc in scn.view_layers[0].layer_collection.children}
TMP = args.out + '.tmp.png'

def render(view, which):
    name, az, el, at, size = view.split(':')
    a, e = math.radians(float(az)), math.radians(float(el))
    x, y, z = map(float, at.split(','))
    dd = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.location = Vector((x, -z, y)) + dd * 10
    cam.rotation_euler = (-dd).to_track_quat('-Z', 'Y').to_euler()
    cam.data.ortho_scale = float(size)
    for n, lc in layers.items(): lc.exclude = n != which
    r.filepath = TMP
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(TMP, check_existing=False)
    px = np.array(img.pixels[:], dtype=np.float32).reshape(img.size[1], img.size[0], 4)[..., 3] > 0.5
    bpy.data.images.remove(img)
    return px

refm = {v: render(v, 'ref') for v in G['views']}

# --- the site's aimPose, and the left -> right mirror
def aim_matrix(frm, to, s, front=(0, 0, 1)):
    frm, to, front = map(np.asarray, (frm, to, front))
    Y = -(to - frm); Y = Y / np.linalg.norm(Y)
    Z = front - Y * front.dot(Y); Z = Z / np.linalg.norm(Z)
    X = np.cross(Y, Z)
    M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2] = X * s[0], Y * s[1], Z * s[2]; M[:3, 3] = frm
    return M
MIR = np.diag([-1.0, 1, 1, 1])

if args.group == 'legs':
    # the model's current values (sagittarius.model.ts B and wornL)
    P0 = dict(hipx=B['hip'][0], hipz=B['hip'][2], kneex=B['knee'][0], kneez=B['knee'][2], ankx=B['ankle'][0], ankz=B['ankle'][2],
              tx=0.92, tz=1.1, gx=0.95, gz=1.12)
    STEP = dict(hipx=0.01, hipz=0.01, kneex=0.01, kneez=0.01, ankx=0.01, ankz=0.01, tx=0.05, tz=0.05, gx=0.05, gz=0.05)
    def mats(p):
        hip, knee, ank = (p['hipx'], 1.091, p['hipz']), (p['kneex'], 0.624, p['kneez']), (p['ankx'], 0.0845, p['ankz'])
        th = aim_matrix(hip, knee, (p['tx'], 1.08, p['tz'])); gr = aim_matrix(knee, ank, (p['gx'], 1.28, p['gz']))
        return {'coxal-e': th, 'coxal-d': MIR @ th, 'perneira-e': gr, 'perneira-d': MIR @ gr}
    LEFT = ['coxal-e', 'perneira-e']
    BOUNDS = dict(hipx=(0.07, 0.12), kneex=(0.06, 0.12), ankx=(0.06, 0.12), hipz=(-0.045, 0.0), kneez=(-0.045, 0.01), ankz=(-0.045, 0.01),
                  tx=(0.85, 1.3), tz=(0.85, 1.3), gx=(0.85, 1.3), gz=(0.85, 1.3))
    MOVES = [dict(hipx=0.01, kneex=0.01, ankx=0.01), dict(hipz=0.01, kneez=0.01, ankz=0.01), dict(kneex=0.01, ankx=0.01),
             dict(gx=-0.05, kneex=-0.006, ankx=-0.006), dict(tx=-0.05, hipx=-0.006, kneex=-0.003)]
else:
    P0 = dict(elbx=B['elbow'][0], elbz=B['elbow'][2], wrx=B['wrist'][0], wrz=B['wrist'][2], handx=B['hand'][0], handz=B['hand'][2],
              bx=1.0, bz=1.0, gx=1.0, gz=1.0)
    STEP = dict(elbx=0.01, elbz=0.01, wrx=0.01, wrz=0.01, handx=0.01, handz=0.01, bx=0.05, bz=0.05, gx=0.05, gz=0.05)
    def mats(p):
        elb, wr, hand = (p['elbx'], 1.292, p['elbz']), (p['wrx'], 1.04, p['wrz']), (p['handx'], 0.865, p['handz'])
        return {'bracelete-e': aim_matrix(elb, wr, (p['bx'], 1, p['bz'])), 'manopla-e': aim_matrix(wr, hand, (p['gx'], 1, p['gz']))}
    LEFT = []
    BOUNDS = dict(elbx=(0.22, 0.30), wrx=(0.26, 0.36), handx=(0.28, 0.38), elbz=(-0.05, 0.05), wrz=(-0.03, 0.08), handz=(-0.03, 0.1),
                  bx=(0.8, 1.3), bz=(0.8, 1.3), gx=(0.8, 1.3), gz=(0.8, 1.3))
    MOVES = [dict(elbx=0.01, wrx=0.01, handx=0.01), dict(elbz=0.01, wrz=0.01, handz=0.01), dict(wrx=0.01, handx=0.01)]
def pose(p, r=(0, 0, 0), sc=(1, 1, 1)):
    from mathutils import Euler
    M = np.eye(4); R = np.array(Euler([math.radians(a) for a in r], 'XYZ').to_matrix())
    M[:3, :3] = R @ np.diag(sc); M[:3, 3] = p
    return M
if args.group == 'trunk':
    P0 = dict(ty=0.0, tz=0.0, tsx=0.84, tsy=0.9, tsz=0.84, hy=0.0, hz=0.0, hsx=0.79, hsy=0.83, hsz=0.82)
    STEP = dict(ty=0.01, tz=0.01, tsx=0.03, tsy=0.03, tsz=0.03, hy=0.01, hz=0.01, hsx=0.03, hsy=0.03, hsz=0.03)
    BOUNDS = {}; MOVES = [dict(tsx=0.03, tsz=0.03), dict(hsx=0.03, hsz=0.03), dict(ty=0.01, hy=0.01)]; LEFT = []
    def mats(p):
        t = pose((0, 1.458 + p['ty'], p['tz']), sc=(p['tsx'], p['tsy'], p['tsz'])); h = pose((0, 1.195 + p['hy'], p['hz']), sc=(p['hsx'], p['hsy'], p['hsz']))
        return {'peitoral': t, 'dorsal': t, 'cinturao': h, 'saiote': h}
if args.group == 'shoulders':
    P0 = dict(dx=0.0, dy=0.0, dz=0.0, s=0.84, rx=0.0, rz=0.0)
    STEP = dict(dx=0.01, dy=0.01, dz=0.01, s=0.03, rx=3.0, rz=3.0); BOUNDS = {}; MOVES = []; LEFT = []
    def mats(p):
        m = pose((0.1764 + p['dx'], 1.593 + p['dy'], p['dz']), r=(p['rx'], 0, p['rz']), sc=(p['s'],) * 3)
        return {'ombreira-e': m, 'ombreira-d': MIR @ m}
if args.group == 'helmet':
    P0 = dict(dy=0.0, dz=0.0, s=1.0, rx=0.0)
    STEP = dict(dy=0.01, dz=0.01, s=0.03, rx=3.0); BOUNDS = {}; MOVES = []; LEFT = []
    def mats(p):
        return {'elmo': pose((0, 1.778 + p['dy'], p['dz']), r=(p['rx'], 0, 0), sc=(p['s'],) * 3)}
if args.group == 'wings':
    P0 = dict(dx=0.0, dy=0.0, dz=0.0, s=0.85, rz=0.0)
    STEP = dict(dx=0.01, dy=0.01, dz=0.01, s=0.03, rz=3.0); BOUNDS = {}; MOVES = []; LEFT = []
    base = None
    def mats(p):
        X = np.array([1, 0, -0.08]); X = X / np.linalg.norm(X); Y = np.array([0, 1.0, 0]); Z = np.cross(X, Y)
        R0 = np.c_[X, Y, Z]
        from mathutils import Euler
        Rz = np.array(Euler((0, 0, math.radians(p['rz'])), 'XYZ').to_matrix())
        M = np.eye(4); M[:3, :3] = Rz @ R0 * p['s']; M[:3, 3] = (0.063 + p['dx'], 1.476 + p['dy'], -0.17 + p['dz'])
        return {'asa-e': M, 'asa-d': MIR @ M}
if args.init:
    P0.update(json.loads(args.init))

# local vertices of the left pieces, for the gap between the legs
dg = bpy.context.evaluated_depsgraph_get()
local = {}
for part in LEFT:
    pts = []
    root = placed[part]
    inv = np.array(root.matrix_world.inverted())
    for ob in [root] + list(root.children_recursive):
        if ob.type != 'MESH': continue
        ev = ob.evaluated_get(dg); me = ev.to_mesh()
        co = np.array([v.co[:] for v in me.vertices]); ev.to_mesh_clear()
        if not len(co): continue
        W = np.array(ob.matrix_world)
        h = np.c_[co, np.ones(len(co))] @ (inv @ W).T
        pts.append(h)
    local[part] = np.concatenate(pts)
C = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)

def apply(p):
    for part, M in mats(p).items():
        blend.place(placed[part], M)
    bpy.context.view_layer.update()

def minx(p):
    ms = mats(p); out = 9
    for part in LEFT:
        Bm = C @ ms[part] @ np.linalg.inv(C)
        out = min(out, (local[part] @ Bm.T)[:, 0].min())
    return out

def score(p):
    apply(p)
    ious = []
    for v in G['views']:
        a, b = render(v, 'ours'), refm[v]
        ious.append((a & b).sum() / max(1, (a | b).sum()))
    pen = 0.0
    if LEFT:
        gap = minx(p)
        if gap < args.gap: pen = (args.gap - gap) * 20
    return float(np.mean(ious)) - pen, ious

def clip(p):
    for k, (a, b) in BOUNDS.items():
        if k in p: p[k] = min(b, max(a, p[k]))
    return p
best = clip(dict(P0)); bs, bi = score(best)
print('START', round(bs, 4), [round(x, 4) for x in bi], flush=True)
FIX = set(args.fixed.split(',')) - {''}
moves = [m for m in [{k: v} for k, v in STEP.items()] + MOVES if not (set(m) & FIX)]
scale = 1.0
for it in range(args.iters):
    for mv in moves:
        for sgn in (1, -1):
            while True:
                cand = dict(best)
                for k, v in mv.items(): cand[k] = round(best[k] + sgn * v * scale, 4)
                cand = clip(cand)
                if cand == best: break
                cs, ci = score(cand)
                if cs > bs + 1e-4:
                    best, bs, bi = cand, cs, ci
                    print(' ', mv, sgn, round(bs, 4), [round(x, 4) for x in bi], flush=True)
                else:
                    break
    scale /= 2
    print('ITER', it, round(bs, 4), best, flush=True)
apply(best)
json.dump({'best': best, 'score': bs, 'ious': bi, 'minx': minx(best) if LEFT else None}, open(args.out, 'w'), indent=1)
print('DONE', best, bs, bi)
