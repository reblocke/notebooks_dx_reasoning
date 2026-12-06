"""Geometry of the objects actually passed to Manim (no speech service required)."""
from pathlib import Path
import unittest

import numpy as np
from manim import Text

from core.adjustment_exhibits import exhibit
from core.adjustment_graphics import cohort_scale
from core.story07 import COUNTER, DEMO, compare, distribution
from core.story07_clinical import storyboard


class CovariateGraphics(unittest.TestCase):
    def test_every_view_has_readable_bounds_above_subtitles(self):
        slides = storyboard(Path(__file__).resolve().parents[1])
        for view in sorted({event[0].split('_',1)[1] for s in slides for event in s['events']}):
            with self.subTest(view=view):
                layout = exhibit(view)
                texts = [m for group in layout.fixed.values() for m in group.get_family() if isinstance(m, Text)]
                self.assertTrue(texts)
                for text in texts:
                    self.assertGreaterEqual(text.get_left()[0], -6.68, text.original_text)
                    self.assertLessEqual(text.get_right()[0], 6.68, text.original_text)
                    self.assertGreaterEqual(text.get_bottom()[1], -2.38, text.original_text)
                    self.assertLessEqual(text.get_top()[1], 2.70, text.original_text)

    def test_all_sixteen_participants_and_their_reference_marks_translate(self):
        for method, view in [('single','bp_single'),('rich','bp_rich'),('reverse','bp_reverse')]:
            trial = compare('bp', DEMO, method)
            pairs, residuals = exhibit(view+'_pairs'), exhibit(view+'_res')
            for i, ident in enumerate(trial.ids):
                key = f'bp/{ident}'
                for suffix, original, translated in [('',trial.observed[i],trial.residual[i]),
                                                      ('/reference',trial.score[i],0.)]:
                    old = pairs.moving[key+suffix].get_center()
                    new = residuals.moving[key+suffix].get_center()
                    self.assertAlmostEqual(old[0], new[0])
                    self.assertAlmostEqual(old[1], cohort_scale('bp',False).y(original))
                    self.assertAlmostEqual(new[1], cohort_scale('bp',True).y(translated))
                self.assertEqual(len(residuals.participants),32)

    def test_mobile_marks_remain_attached_to_people_and_estimates(self):
        before, after = exhibit('bp_assign_scores'), exhibit('bp_swap_scores')
        for i in range(1,17):
            np.testing.assert_allclose(before.moving[f'bp/{i}'].get_center(),
                                       after.moving[f'bp/{i}'].get_center(),atol=1e-10)
        hist = exhibit('bp_hist')
        for key, values in hist.measures.items():
            estimates = distribution('bp',key)
            counts, edges = np.histogram(estimates, bins=values['bin_edges'])
            np.testing.assert_array_equal(counts, values['counts'])
            self.assertEqual(sum(values['counts']),12870)
            trial = compare('bp',COUNTER,key)
            val = trial.difference('residual')
            x = -4.15 + (val-edges[0])/(edges[-1]-edges[0])*(4.39+4.15)
            self.assertAlmostEqual(hist.moving['estimate/'+key].get_x(),x)
