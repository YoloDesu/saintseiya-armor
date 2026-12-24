"""Regression tests of the sheet-space kit (armorkit/kit.py).

    blender -b --factory-startup --python-exit-code 1 -P tools/blender/tests/test_kit.py

B04 of the review of 727cf71: the polished crest of the wing arch showed dark teeth along its
edge. The cap triangles that touch the bevel take the bevel's smooth normal at their outer
corners; when they reach far into the cap, the inner limit of that tint follows the hex grid
and reads as a toothed line. slab(fine_edge=True) adds a support loop a third of the bevel
radius in, so the tinted band is narrow and follows the outline.

Box of Pandora, 23/12/2026: rivets and frames cast dark hexagons and rows of teeth on the flat plates
under them, because the occlusion is baked per vertex and the plate's grid points fell at any distance
from the castings. contact_rows() meshes the plate in rows parallel to their feet.

Thigh guards of the totem, 23/12/2026: two non-manifold edges that only the exported file had. On the
inside of a rim's corner the sections were 0.013 mm apart, less than the step of the file's grid.
"""
import math
import os
import sys
import unittest
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import numpy as np  # noqa: E402

from armorkit import kit  # noqa: E402


def band_width(geo, outline, t, bevel):
    """How far into the cap (from the bevel's first ring) each cap triangle that touches that ring
    reaches: the width of the band tinted by the bevel's smooth normal, one value per triangle."""
    V = np.asarray(geo.V)
    F = [f for f in geo.F if len(f) == 3]
    top = np.flatnonzero(np.abs(V[:, 2] - t) < 1e-9)
    on_top = np.zeros(len(V), bool)
    on_top[top] = True
    loop = np.asarray(outline)
    d = kit.min_dist(V[:, :2], np.vstack([loop, loop[:1]]))
    ring = on_top & (np.abs(d - bevel) < bevel * 0.02)
    reach = [max(d[i] for i in f) - bevel for f in F if all(on_top[i] for i in f) and any(ring[i] for i in f)]
    return np.asarray(reach)


def arc(n=400):
    """A gently curved band, like the wing crest: a 60 mm wide arch of 140 mm radius."""
    a = np.linspace(math.radians(20), math.radians(160), n)
    outer = np.stack([0.14 * np.cos(a), 0.14 * np.sin(a)], 1)
    inner = np.stack([0.11 * np.cos(a[::-1]), 0.11 * np.sin(a[::-1])], 1)
    return np.vstack([outer, inner])


class FineEdge(unittest.TestCase):
    T, BEVEL, STEP = 0.0065, 0.0024, 0.0028

    def build(self, detail, fine_edge):
        saved, saved_p = kit.DETAIL, kit.PREMIUM
        kit.DETAIL, kit.PREMIUM = detail, True
        try:
            return kit.slab(arc(), t=self.T, bevel=self.BEVEL, step=self.STEP, slot='trim', fine_edge=fine_edge)
        finally:
            kit.DETAIL, kit.PREMIUM = saved, saved_p

    def test_support_loop_keeps_the_tinted_band_narrow(self):
        plain = band_width(self.build(0.5, False), arc(), self.T, self.BEVEL)
        fine = band_width(self.build(0.5, True), arc(), self.T, self.BEVEL)
        # along the run the band is the support loop's third of the bevel radius; at the band's
        # 90-degree end corners the mitred support vertex sits farther in (allowance: one radius)
        self.assertLessEqual(np.percentile(fine, 99), self.BEVEL / 3 * 1.1, f'p99 {np.percentile(fine, 99) * 1000:.2f} mm')
        self.assertLessEqual(fine.max(), self.BEVEL, f'max {fine.max() * 1000:.2f} mm')
        self.assertGreater(np.median(plain), 2.5 * np.median(fine),
                           f'plain {np.median(plain) * 1000:.2f} mm vs fine {np.median(fine) * 1000:.2f} mm')

    def test_lower_profiles_are_untouched(self):
        for detail in (1.35, 2.8):
            a, b = self.build(detail, False), self.build(detail, True)
            self.assertEqual(len(a.V), len(b.V))
            self.assertTrue(np.array_equal(np.asarray(a.V), np.asarray(b.V)))
            self.assertEqual([tuple(f) for f in a.F], [tuple(f) for f in b.F])

    def test_outline_keeps_uniform_sampling_in_the_full_model(self):
        saved = kit.DETAIL
        kit.DETAIL = 0.5
        try:
            u = kit.adaptive(arc(), self.STEP, uniform_fine=True)
            a = kit.adaptive(arc(), self.STEP)
        finally:
            kit.DETAIL = saved
        gaps = np.linalg.norm(np.diff(np.vstack([u, u[:1]]), axis=0), axis=1)
        self.assertLess(gaps.max(), self.STEP * 0.5 * 1.3)
        self.assertGreater(len(u), len(a))


class RibbonCorners(unittest.TestCase):
    """A rim that turns a corner of 1 mm radius, tighter than its own half-width."""

    def rim(self, closed, detail=0.5):
        side, turn = 0.05, np.linspace(0, math.pi / 2, 12)
        corner = lambda cx, cy, a0: np.stack([cx + 0.001 * np.cos(a0 + turn), cy + 0.001 * np.sin(a0 + turn)], 1)
        path = np.vstack([corner(side, side, 0), corner(-side, side, math.pi / 2),
                          corner(-side, -side, math.pi), corner(side, -side, 1.5 * math.pi)])
        saved = kit.DETAIL, kit.PREMIUM
        kit.DETAIL, kit.PREMIUM = detail, True
        try:
            return kit.ribbon(path if closed else path[:30], 0.0028, 0.0024, closed=closed)
        finally:
            kit.DETAIL, kit.PREMIUM = saved

    def test_no_two_points_are_closer_than_the_exported_grid_resolves(self):
        for closed in (True, False):
            for detail in (0.5, 1.35, 2.8):
                rim = self.rim(closed, detail)
                V, name = np.asarray(rim.V), f'closed={closed} detail={detail}'
                sides = Counter(tuple(sorted(e)) for f in rim.F for e in zip(f, tuple(f[1:]) + (f[0],)))
                gap = min(np.linalg.norm(V[a] - V[b]) for a, b in sides)
                self.assertGreaterEqual(gap, kit.CROWD, f'{name}: {gap * 1000:.4f} mm')
                self.assertEqual({n for n in sides.values()}, {2}, name)
                self.assertEqual({i for f in rim.F for i in f}, set(range(len(V))), f'{name}: loose points')
                self.assertEqual(len(V) - len(sides) + len(rim.F), 0 if closed else 2, f'{name}: not one closed surface')


class ContactRows(unittest.TestCase):
    FINE = 0.0032

    def setUp(self):
        self.saved = kit.DETAIL, kit.PREMIUM
        kit.DETAIL, kit.PREMIUM = 0.5, True

    def tearDown(self):
        kit.DETAIL, kit.PREMIUM = self.saved

    def test_a_row_runs_along_both_sides_of_a_casting(self):
        # a ribbon leaves the kit inside out: the row must still fall outside it
        bar = kit.ribbon(np.array([(-0.05, 0.0), (0.05, 0.0)]), 0.004, 0.005, z0=-0.001, taper=0)
        half = np.abs(np.asarray(bar.V)[:, 1]).max()
        P = kit.contact_rows([bar], 0.0, (-0.07, -0.03), (0.07, 0.03), fine=self.FINE)
        P = P[np.abs(P[:, 0]) < 0.045]
        for side in (-1, 1):
            y = P[:, 1] * side
            row = P[(y > 0) & (y < half + 0.75 * self.FINE)]
            gaps = np.diff(np.sort(row[:, 0]))
            self.assertGreater(len(row), 20)
            self.assertLess(gaps.max(), 1.5 * self.FINE, f'gap of {gaps.max() * 1000:.2f} mm in the row')
            away = np.abs(row[:, 1])
            self.assertLess(np.ptp(away), 0.0002, f'the row wanders {np.ptp(away) * 1000:.2f} mm')
        self.assertGreater(np.abs(P[:, 1]).min(), half, 'a point under the casting')

    def test_low_studs_get_their_ring(self):
        stud = kit.stud_geo(0.0028, 0.0009)  # as low as the beads of the box's medallions
        P = kit.contact_rows([stud], 0.0, (-0.02, -0.02), (0.02, 0.02), fine=self.FINE)
        ring = np.hypot(*P.T)
        self.assertGreaterEqual((ring < 0.0028 + self.FINE).sum(), 5)
        self.assertGreater(ring.min(), 0.0028)

    def test_grid_points_on_a_straight_side_leave_no_crack(self):
        for w in (0.2, 0.31, 0.456):
            plate = [(-w / 2, 0.0, 1), (w / 2, 0.0, 1), (w / 2, 0.4, 1), (-w / 2, 0.4, 1)]
            contour = kit.resample(np.array([p[:2] for p in plate]), 0.004)
            dome = kit.ellipsoid((0.0, 0.2, 0.03), (0.01, 0.01, 0.008))
            guides = kit.contact_rows([dome], 0.03, contour.min(axis=0), contour.max(axis=0))
            geo = kit.slab(contour, t=0.03, bevel=0.006, step=0.014, grid=0.026, guides=guides, edge_gap=0.0012)
            sides = Counter(tuple(sorted(e)) for f in geo.F for e in zip(f, tuple(f[1:]) + (f[0],)))
            self.assertEqual([n for n in sides.values() if n != 2], [], f'plate {w} m wide')


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    result = unittest.main(argv=[sys.argv[0], '-v'] + argv, exit=False).result
    if not result.wasSuccessful():
        raise SystemExit(1)
