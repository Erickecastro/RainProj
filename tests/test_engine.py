import unittest
import numpy as np
from rain import SAMPLE_RATE
from rain.engine import render, load_preset, PRESETS
from rain.thunder import synthesize

class EngineTests(unittest.TestCase):
    def test_presets(self):
        for preset in PRESETS:
            self.assertEqual(load_preset(preset)['name'], preset)
            audio = render(preset, .2, 123)
            self.assertEqual(audio.shape, (9600, 2))
            self.assertTrue(np.isfinite(audio).all())
            self.assertLessEqual(np.max(np.abs(audio)), .8)
            self.assertFalse(np.array_equal(audio[:, 0], audio[:, 1]))
    def test_seed(self):
        np.testing.assert_array_equal(render(duration=.2, seed=12), render(duration=.2, seed=12))
        self.assertFalse(np.array_equal(render(duration=.2, seed=12), render(duration=.2, seed=13)))
    def test_invalid(self):
        for duration in (0, -1, float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                render(duration=duration)
        for kwargs in ({'seed': -1}, {'preset': 'bad'}, {'intensity': 'bad'}, {'thunder_mode': 'bad'}):
            with self.assertRaises(ValueError):
                render(duration=.1, **kwargs)
    def test_thunder(self):
        event = synthesize(np.random.default_rng(4), 'distant')
        self.assertTrue(np.isfinite(event).all())
        self.assertGreater(len(event), 7*SAMPLE_RATE)
        self.assertLessEqual(np.max(np.abs(event)), .12)

if __name__ == '__main__':
    unittest.main()
