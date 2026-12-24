"""The object frame of the classic Virgo cloth: what the maiden of the object form has that the pieces do not.

Like a collectible figure's object-frame parts (docs/pipeline-das-armaduras.md, 4.12): her face and neck
under the helmet, the two fan-shaped wings (translucent on the miniature, gold
here) and a dark core that fills the gaps the pieces leave between them (the upper arms and the thighs
under the skirt). Everything is built where it goes in the object form, on the joints of
src/app/cloths/virgo/model/body.json, so the piece's pose there is the identity.
"""
import json
import math
import os

import numpy as np

from armorkit import kit
from armorkit.kit import M

HERE = os.path.dirname(os.path.abspath(__file__))
BODY = os.path.join(HERE, '..', '..', '..', 'src', 'app', 'cloths', 'virgo', 'model', 'body.json')
with open(BODY, encoding='utf-8') as fh:
    DOC = json.load(fh)
O = {k: np.array(v, float) for k, v in DOC['object'].items()}
PARTS = ('rosto', 'asas', 'nucleo')


def _rot_x(deg):
    a = math.radians(deg)
    return np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])


def _rot_z(deg):
    a = math.radians(deg)
    return np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])


HEAD_R = _rot_z(DOC['tilt']) @ _rot_x(DOC['bow']) @ _rot_x(DOC['lean'])
TRUNK_R = _rot_x(DOC['lean'])


def _in(R, origin, geo):
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = R, origin
    return geo.xform(m)


def face():
    """A calm face under the helmet, the eyes closed as Shaka keeps his, and the neck down into the collar."""
    head = kit.ellipsoid((0, -0.012, 0.012), (0.066, 0.092, 0.08), seg=32, rings=20)
    nose = kit.ellipsoid((0, -0.01, 0.088), (0.011, 0.02, 0.012), seg=12, rings=8)
    neck = kit.tube([(0, -0.07, -0.005), (0, -0.2, -0.02)], 0.042, sides=20)
    return [_in(HEAD_R, O['head'], g) for g in (head, nose, neck)]


WING_ROOT = (0.09, -0.12, -0.2)  # from the chest joint, low on the back beside the spine, clear of it
WING_BLADES = 10
WING_SPREAD = (-35.0, 104.0)  # the lowest blade's angle from the side, out and down, to the highest one's
WING_SWEEP = 30.0  # the fan's plane turned back from the frontal plane
WING_SIZE = 1.2  # the top of the fan level with the top of the helmet, as on the miniature


def wing(side):
    """A pleated fan as on the miniature: blades from a root low on the back, out to the side and up past
    the head, short at the bottom and longest near the top, their tips rounded into scallops and every
    other one folded the other way. Built on the left and mirrored."""
    blades = []
    a0, a1 = WING_SPREAD
    for i in range(WING_BLADES):
        t = i / (WING_BLADES - 1)
        length = WING_SIZE * (0.25 + 0.23 * math.sin(0.5 * math.pi * min(1.0, 1.25 * t)) - 0.06 * max(0.0, t - 0.8) / 0.2)
        w = WING_SIZE * (0.04 + 0.024 * t)
        outline = kit.spline([(0.0, -0.01, 1), (length * 0.45, -w * 0.62), (length * 0.9, -w), (length, 0.0),
                              (length * 0.9, w), (length * 0.45, w * 0.62), (0.0, 0.01, 1)], True, 8)
        g = kit.slab(outline, t=0.006, bevel=0.0024, step=0.006, slot='gold', edge_gap=0.0016)
        # folded about its own length (x), then turned to its angle in the fan; stacked a little so the
        # blades overlap like the folds of a fan instead of sharing one plane
        fold = 14 if i % 2 == 0 else -14
        blades.append(g.xform(M((0, 0, -0.003 * i), (fold, 0, a0 + (a1 - a0) * t), order='ZYX')))
    fan = kit.merge(blades)
    fan.xform(M(r=(0, WING_SWEEP, 0)))
    g = _in(TRUNK_R, O['chest'] + TRUNK_R @ np.array(WING_ROOT), fan)
    return g if side == 1 else g.mirror_x()


def core():
    """Dark filler: the upper arms from the shoulders to the elbows, and the thighs under the skirt."""
    out = []
    for side in (1, -1):
        k = np.array([side, 1, 1])
        sh, el = O['shoulder'] * k, O['elbow'] * k
        out.append(kit.tube([sh + (el - sh) * 0.35, sh + (el - sh) * 0.72], 0.022, sides=16, slot='dark'))
        hip, knee = O['hip'] * k, O['knee'] * k
        out.append(kit.tube([hip + (0, 0.02, 0), hip + (knee - hip) * 0.6], 0.045, sides=18, slot='dark'))
    out.append(kit.ellipsoid(O['waist'] + (0, 0.05, 0.0), (0.09, 0.08, 0.065), seg=24, rings=12, slot='dark'))
    return out


def parts():
    return {'rosto': face(), 'asas': [wing(1), wing(-1)], 'nucleo': core()}
