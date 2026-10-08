import unittest
import hashlib
import json
from pathlib import Path

import numpy as np

from rain.engine import render
from rain.surfaces import diffuse_impact
from rain.thunder import synthesize


class ModernTests(unittest.TestCase):
    def test_defaults_preserve_the_approved_signals(self):
        reference = json.loads((Path(__file__).parent/'fixtures/checksums/modern_v3.json').read_text())
        for preset, checksum in reference['presets'].items():
            with self.subTest(preset=preset):
                if preset == 'thunder_distant':
                    audio = synthesize(np.random.default_rng(reference['seed']), 'distant')
                else:
                    metadata = {}
                    audio = render(preset, reference['duration'], reference['seed'], metadata=metadata)
                    self.assertEqual(metadata['synthesis'], 'modern')
                    self.assertEqual(metadata['settings']['rain']['texture'], 'field')
                self.assertEqual(hashlib.sha256(audio.tobytes()).hexdigest(), checksum)

    def test_render_is_deterministic_and_valid(self):
        a = render('car', .75, 73, synthesis='modern')
        b = render('car', .75, 73, synthesis='modern')
        np.testing.assert_array_equal(a, b)
        self.assertEqual(a.shape, (36000, 2))
        self.assertTrue(np.isfinite(a).all())
        self.assertLessEqual(np.max(np.abs(a)), .8)
        self.assertFalse(np.array_equal(a[:, 0], a[:, 1]))

    def test_surface_contacts_end_cleanly(self):
        for surface in ('glass', 'wood', 'car-roof', 'leaf'):
            event = diffuse_impact(np.random.default_rng(5), surface, 1, 1, .2)
            self.assertTrue(np.isfinite(event).all())
            self.assertEqual(event[-1], 0)
            self.assertLess(np.max(np.abs(event[-480:])), np.max(np.abs(event))*.15)

    def test_thunder_has_physical_arrival_metadata(self):
        details = {}
        event = synthesize(np.random.default_rng(123), 'distant', details, model='modern')
        self.assertTrue(np.isfinite(event).all())
        self.assertLessEqual(np.max(np.abs(event)), .12)
        self.assertLess(np.max(np.abs(event[:480])), .002)
        self.assertLess(np.max(np.abs(event[-480:])), .002)
        self.assertGreater(details['segments'], 100)
        span = (details['farthest_distance_m']-details['nearest_distance_m'])/343
        self.assertAlmostEqual(span, details['arrival_span_s'])

    def test_invalid_model(self):
        with self.assertRaises(ValueError):
            render(duration=.1, synthesis='invalid')


if __name__ == '__main__':
    unittest.main()
