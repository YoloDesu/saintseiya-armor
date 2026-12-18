"""Regression tests of the sheet-space kit (armorkit/kit.py).

    blender -b --factory-startup --python-exit-code 1 -P tools/blender/tests/test_kit.py

B04 of the review of 727cf71: the polished crest of the wing arch showed dark teeth along its
edge. The cap triangles that touch the bevel take the bevel's smooth normal at their outer
corners; when they reach far into the cap, the inner limit of that tint follows the hex grid
and reads as a toothed line. slab(fine_edge=True) adds a support loop a third of the bevel
radius in, so the tinted band is narrow and follows the outline.
"""
import math
import os
import sys
import unittest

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


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    result = unittest.main(argv=[sys.argv[0], '-v'] + argv, exit=False).result
    if not result.wasSuccessful():
        raise SystemExit(1)
