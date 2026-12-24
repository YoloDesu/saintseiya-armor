"""The classic Virgo cloth's measured surfaces and outlines (shapes.json, written by measure.py).

A surface is a radius over a grid: stations along an axis by angles around it (a cylinder), or latitudes by
longitudes (a sphere, for the head). `surface()` turns one into a kit.Surface in a piece's own frame, so a
plate drawn in its sheet coordinates (x the arc at the surface's mean radius R0, y the station or the
latitude's arc) wraps onto the measured shape; `outline()` gives the piece's measured outline in the same
sheet coordinates.

Frames are in site axes (y up, +z front, +x the wearer's left). The limbs' frames are those of
three/pose.ts aimPose from one joint to the next, so a piece built here and posed by aimPose between the
same joints of the wearer lands where it was measured.
"""
import json
import math
import os

import numpy as np

from armorkit import kit

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, 'shapes.json'), encoding='utf-8') as fh:
    DATA = json.load(fh)
J = {k: np.array(v, float) for k, v in DATA['joints'].items()}


class Frame:
    """An origin and three axes (site axes); local = R^T (p - O)."""

    def __init__(self, O, X=(1, 0, 0), Y=(0, 1, 0), Z=(0, 0, 1)):
        self.O = np.asarray(O, float)
        self.R = np.stack([np.asarray(a, float) for a in (X, Y, Z)], axis=1)

    def local(self, P):
        return (np.asarray(P, float) - self.O) @ self.R


def aim(frm, to, front=(0, 0, 1)):
    """three/pose.ts aimPose's frame: origin at `frm`, +y from `to` back to it, z the front made square."""
    Y = -(np.asarray(to, float) - np.asarray(frm, float))
    Y /= np.linalg.norm(Y)
    Z = np.asarray(front, float) - Y * np.dot(front, Y)
    Z /= np.linalg.norm(Z)
    return Frame(frm, np.cross(Y, Z), Y, Z)


# the pieces' frames (the poses in src/app/cloths/virgo/model/virgo.model.ts use the same points)
HEAD = np.array(DATA['surfaces']['cabeca']['origin'])
FRAMES = {
    'tronco': Frame(J['chest']),
    'quadril': Frame(J['waist']),
    'cabeca': Frame(HEAD),
    'bracal': aim(J['shoulder'], J['elbow']),
    'bracelete': aim(J['elbow'], J['wrist']),
    'manopla': aim(J['wrist'], J['hand']),
    'coxal': aim(J['hip'], J['knee']),
    'perneira': aim(J['knee'], J['ankle']),
    'bota': Frame(J['ankle']),
}


def _catmull(p0, p1, p2, p3, t):
    t2, t3 = t * t, t * t * t
    return 0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (3 * p1 - p0 - 3 * p2 + p3) * t3)


class Field:
    """The smoothed radius of one surface, bicubic between its cells, periodic around."""

    def __init__(self, name):
        s = DATA['surfaces'][name]
        self.name, self.s = name, s
        self.kind = s.get('kind', 'cylinder')
        self.r = np.array(s['r_mm'], float) / 1000.0
        self.O, self.Y, self.Z = (np.array(s[k], float) for k in ('origin', 'Y', 'Z'))
        self.X = np.cross(self.Y, self.Z)
        self.R0 = s['R0']
        self.da = math.radians(DATA['step_a'])
        if self.kind == 'sphere':
            self.h0, self.dh = math.radians(s['h0']), self.da
        else:
            self.h0, self.dh = s['h0'], DATA['step_h']

    def radius(self, theta, h):
        """theta (rad) and h (m, or the latitude in rad on a sphere), numpy arrays of one shape."""
        n_h, n_a = self.r.shape
        u = np.asarray(theta, float) / self.da
        v = np.clip((np.asarray(h, float) - self.h0) / self.dh, 0, n_h - 1)
        iu, iv = np.floor(u).astype(int), np.floor(v).astype(int)
        tu, tv = u - iu, v - iv
        rows = []
        for dv in (-1, 0, 1, 2):
            ii = np.clip(iv + dv, 0, n_h - 1)
            cols = [self.r[ii, (iu + du) % n_a] for du in (-1, 0, 1, 2)]
            rows.append(_catmull(*cols, tu))
        return _catmull(*rows, tv)

    def point(self, theta, h, r):
        """Site points at (theta, h) and radius r."""
        theta, h, r = (np.asarray(a, float) for a in (theta, h, r))
        d = np.sin(theta)[:, None] * self.X + np.cos(theta)[:, None] * self.Z
        if self.kind == 'sphere':
            d = np.cos(h)[:, None] * d + np.sin(h)[:, None] * self.Y
            return self.O + d * r[:, None]
        return self.O + h[:, None] * self.Y + d * r[:, None]

    def sheet_to(self, x, y):
        """Sheet coordinates (m) to (theta, h)."""
        return np.asarray(x, float) / self.R0, (np.asarray(y, float) / self.R0 if self.kind == 'sphere' else np.asarray(y, float))

    def to_sheet(self, theta_deg, h):
        theta = np.radians(theta_deg)
        return theta * self.R0, (np.radians(h) * self.R0 if self.kind == 'sphere' else np.asarray(h, float))


FIELDS = {}


def field(name):
    if name not in FIELDS:
        FIELDS[name] = Field(name)
    return FIELDS[name]


def surface(name, frame, inset=0.0, radius=None, clear=None):
    """kit.Surface on the measured surface `name`, in `frame` (a FRAMES key or a Frame). The plate's inner face
    lies `inset` under the measurement, so a plate `inset` thick keeps the reference's outer face.
    radius(theta, h, r) may reshape the measured radius (clamp it, flare it).
    clear=(other, gap): a piece over another one measured on a cylinder of its own axis (the pauldron over
    the cuirass): where the surface would come within `gap` of `other`'s measurement, measured along its
    normal, it is pushed out along `other`'s radius (further where `other` slopes away from its axis, as on
    top of the shoulder). The game's pad lies right on its body, and the coarse inner cap of the lite copy
    sags a few millimetres between its points."""
    f = field(name)
    fr = FRAMES[frame] if isinstance(frame, str) else frame
    under = None if clear is None else (field(clear[0]), clear[1])

    def fn(x, y):
        theta, h = f.sheet_to(x, y)
        r = f.radius(theta, h)
        if radius is not None:
            r = radius(theta, h, r)
        P = f.point(theta, h, r - inset)
        if under is not None:
            g, gap = under
            d = P - g.O
            hh = d @ g.Y
            q = d - hh[:, None] * g.Y
            rho = np.maximum(np.linalg.norm(q, axis=1), 1e-9)
            th2 = np.arctan2(q @ g.X, q @ g.Z)
            r2 = g.radius(th2, hh)
            e = 0.002
            dr_dh = (g.radius(th2, hh + e) - g.radius(th2, hh - e)) / (2 * e)
            dr_da = (g.radius(th2 + e / r2, hh) - g.radius(th2 - e / r2, hh)) / (2 * e)
            need = r2 + gap * np.sqrt(1 + dr_dh ** 2 + dr_da ** 2)
            P = P + (np.maximum(0.0, need - rho) / rho)[:, None] * q
        return fr.local(P)
    return kit.Surface(fn)


def outline(piece, mirror=False):
    """The measured outline of a piece: (outer loop, [hole loops]) in its surface's sheet coordinates.
    mirror: theta -> -theta (the right half of a symmetric part drawn on the left), order kept CCW."""
    p = DATA['pieces'][piece]
    f = field(p['surface'])

    def sheet(loop):
        a = np.array(loop, float)
        if mirror:
            a = a[::-1] * (-1, 1)
        x, y = f.to_sheet(a[:, 0], a[:, 1])
        return np.stack([x, y], axis=1)
    return sheet(p['outer'][0]), [sheet(h) for h in p['holes']]


def clip(loop, lo=None, hi=None, square=0.0):
    """The part of a closed outline with sheet y between lo and hi (straight cuts). With `square`, the
    last `square` metres before each cut run straight across in y: an outline that narrows just before
    the cut (as the skirt's flaps do toward the waist) would otherwise leave a sliver too thin to bevel."""
    P = np.asarray(loop, float)
    for bound, sign in ((lo, -1), (hi, 1)):
        if bound is None:
            continue
        edge = bound - sign * square
        keep = (lambda y: y <= edge) if sign > 0 else (lambda y: y >= edge)
        out = []
        for a, b in zip(P, np.roll(P, -1, axis=0)):
            ka, kb = keep(a[1]), keep(b[1])
            if ka:
                out.append(a)
            if ka != kb:
                c = a + (b - a) * (edge - a[1]) / (b[1] - a[1])
                ext = np.array([c[0], bound])
                out += ([c, ext] if ka else [ext, c]) if square else [c]
        P = np.array(out)
    return P
