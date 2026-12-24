"""Writes the wearer of the classic Virgo cloth, src/app/cloths/virgo/model/body.json, from the joints the
pieces were measured on (shapes.json). Plain Python, no Blender:

    python tools/blender/virgo/body.py

worn: the game model's joints posed on our stance by qa_reference.py, with each leg turned out SPREAD
degrees about its hip. The game model stands with its knees together, and our greaves, coxals and boots,
separate pieces with a real thickness, would run into each other in the middle.

object: the maiden of the object form (the 2024 Gold Cloth Object miniature, referencias/virgem/). She
kneels upright, her thighs leaning back THIGH_BACK degrees with her shins flat on the ground behind her,
and her hands are joined in prayer before her chin, upright as on the miniature, the elbows low so the
forearms rise in front of the pauldrons (of the poses tried with qa_crossings.py, the one that reads as
prayer with the fewest crossings: the creases of the elbows and the wrists still touch). Her head is bowed BOW degrees and tilted TILT degrees
to her right about the top of her neck. The bones keep their worn lengths. The trunk stands straight over
the hips (lean 0): leaning it on its own would push the bottom of the cuirass through the belt.
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', '..', '..', 'src', 'app', 'cloths', 'virgo', 'model', 'body.json')

SPREAD = 2.5
THIGH_BACK = 8.0
KNEE_HEIGHT = 0.10  # the knee joint over the ground, the kneecap resting on it
LEAN, BOW, TILT = 0.0, 12.0, 5.0
PRAYER = (0.085, 0.17, 0.25)  # the left wrist: from the middle, over the chest joint, in front of it
HAND = (-0.25, 0.95, 0.2)  # the left hand's direction: up, forward and in, the fingertips meeting in the middle
HAND_FOLLOW = 0.3  # how much the hand turns toward its forearm's line (a straighter wrist)
ELBOW_POLE = (0.5, -1.0, 0.1)  # the elbows low and a little out: the forearms rise in front of the pauldrons


def add(a, b):
    return [x + y for x, y in zip(a, b)]


def sub(a, b):
    return [x - y for x, y in zip(a, b)]


def mul(a, k):
    return [x * k for x in a]


def norm(a):
    return math.sqrt(sum(x * x for x in a))


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def matvec(m, v):
    return [dot(row, v) for row in m]


def matmul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def rot_x(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [[1, 0, 0], [0, c, -s], [0, s, c]]


def rot_z(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [[c, -s, 0], [s, c, 0], [0, 0, 1]]


def two_bone(a, c, l1, l2, pole):
    """The middle joint of a two-bone chain from `a` to `c`, bending toward `pole`."""
    d = sub(c, a)
    n = norm(d)
    u = mul(d, 1 / n)
    x = (l1 * l1 - l2 * l2 + n * n) / (2 * n)
    h = math.sqrt(max(l1 * l1 - x * x, 0.0))
    p = sub(pole, mul(u, dot(pole, u)))
    p = mul(p, 1 / norm(p))
    return add(add(a, mul(u, x)), mul(p, h))


def main():
    with open(os.path.join(HERE, 'shapes.json'), encoding='utf-8') as fh:
        shapes = json.load(fh)
    J = shapes['joints']
    worn = {k: list(J[k]) for k in ('waist', 'chest', 'neck', 'shoulder', 'elbow', 'wrist', 'hand', 'hip', 'knee', 'ankle')}
    worn['head'] = list(shapes['surfaces']['cabeca']['origin'])
    # the leg turned out about the hip (about z: the knee and the ankle move out, the foot stays level)
    out = rot_z(SPREAD)
    for k in ('knee', 'ankle'):
        worn[k] = add(worn['hip'], matvec(out, sub(J[k], worn['hip'])))
    length = lambda a, b: norm(sub(worn[a], worn[b]))
    thigh, shin = length('hip', 'knee'), length('knee', 'ankle')
    upper, fore, hand = length('shoulder', 'elbow'), length('elbow', 'wrist'), length('wrist', 'hand')

    o = {}
    o['knee'] = [worn['knee'][0], KNEE_HEIGHT, 0.06]
    dx = worn['hip'][0] - o['knee'][0]
    v = math.sqrt(thigh * thigh - dx * dx)
    t = math.radians(THIGH_BACK)
    o['hip'] = add(o['knee'], [dx, v * math.cos(t), -v * math.sin(t)])
    dxa = worn['ankle'][0] - o['knee'][0]
    drop = o['knee'][1] - 0.07  # the ankle a little lower than the knee: the shin lies on the ground
    o['ankle'] = add(o['knee'], [dxa, -drop, -math.sqrt(shin * shin - dxa * dxa - drop * drop)])
    o['waist'] = [0.0, o['hip'][1] + worn['waist'][1] - worn['hip'][1], o['hip'][2]]
    R = rot_x(LEAN)
    for k in ('chest', 'shoulder'):
        o[k] = add(o['waist'], matvec(R, sub(worn[k], worn['waist'])))
    o['neck'] = add(o['chest'], matvec(R, sub(worn['neck'], worn['chest'])))
    Rh = matmul(matmul(rot_z(TILT), rot_x(BOW)), R)
    o['head'] = add(o['neck'], matvec(Rh, sub(worn['head'], worn['neck'])))
    o['wrist'] = [PRAYER[0], o['chest'][1] + PRAYER[1], o['chest'][2] + PRAYER[2]]
    o['elbow'] = two_bone(o['shoulder'], o['wrist'], upper, fore, list(ELBOW_POLE))
    fdir = mul(sub(o['wrist'], o['elbow']), 1 / fore)
    hdir = add(mul(list(HAND), (1 - HAND_FOLLOW) / norm(HAND)), mul(fdir, HAND_FOLLOW))
    o['hand'] = add(o['wrist'], mul(hdir, hand / norm(hdir)))

    order = ('waist', 'chest', 'neck', 'head', 'shoulder', 'elbow', 'wrist', 'hand', 'hip', 'knee', 'ankle')
    r5 = lambda p: [round(x, 5) for x in p]
    doc = {
        '_doc': 'The wearer of the classic Virgo cloth (site axes, metres, the left side), written by '
                'tools/blender/virgo/body.py from the joints the pieces were measured on: read its docstring '
                'before changing anything here. virgo.model.ts and tools/blender/virgo/frame.py read it.',
        'worn': {k: r5(worn[k]) for k in order},
        'object': {k: r5(o[k]) for k in order},
        'spread': SPREAD, 'lean': LEAN, 'bow': BOW, 'tilt': TILT,
    }
    with open(OUT, 'w', encoding='utf-8') as fh:
        json.dump(doc, fh, indent=1)
        fh.write('\n')
    for a, b in (('hip', 'knee'), ('knee', 'ankle'), ('shoulder', 'elbow'), ('elbow', 'wrist'), ('wrist', 'hand'), ('neck', 'head')):
        print(f'{a}-{b}: worn {norm(sub(worn[a], worn[b])):.5f} object {norm(sub(o[a], o[b])):.5f}')
    print('->', os.path.normpath(OUT))


if __name__ == '__main__':
    main()
