import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from scipy import signal
import soundfile as sf

from rain.engine import render, load_preset, validate_preset, ALIASES
from rain.filters import organic_envelope
from rain.surfaces import impact
from rain.thunder import synthesize


class QualityTests(unittest.TestCase):
    def test_gentle_baseline_is_unchanged(self):
        expected = '20157e96c6a9c8d82b523b80c12a254caac095fa0b60ade676a6243edd23c86f'
        audio = render('gentle-rain', 2, 123, synthesis='legacy')
        self.assertEqual(hashlib.sha256(audio.tobytes()).hexdigest(), expected)

    def test_aliases_are_identical(self):
        for alias, original in ALIASES.items():
            np.testing.assert_array_equal(render(alias, .3, 5), render(original, .3, 5))

    def test_independent_weather_streams(self):
        quiet, windy = {}, {}
        render('forest', 2, 22, wind_mode='none', metadata=quiet)
        render('forest', 2, 22, wind_mode='strong', metadata=windy)
        self.assertEqual(quiet['drop_events'], windy['drop_events'])
        self.assertEqual(quiet['thunder_events'], windy['thunder_events'])

    def test_intensity_changes_density_and_spectrum(self):
        gentle, heavy = {}, {}
        render('forest', 4, 41, intensity='gentle', metadata=gentle)
        render('forest', 4, 41, intensity='heavy', metadata=heavy)
        self.assertGreater(sum(x['events'] for x in heavy['drop_events']),
                           sum(x['events'] for x in gentle['drop_events']))
        self.assertGreater(heavy['settings']['rain']['brightness'],
                           gentle['settings']['rain']['brightness'])
        self.assertGreater(heavy['settings']['rain']['micro_rate'],
                           gentle['settings']['rain']['micro_rate'])

    def test_surfaces_have_different_spectral_centroids(self):
        centroids = {}
        for surface in ('glass', 'leaf', 'wood', 'car-roof'):
            event = impact(np.random.default_rng(44), surface, 1, 1, .1)
            self.assertTrue(np.isfinite(event).all())
            self.assertAlmostEqual(event[0], 0)
            frequencies, energy = signal.periodogram(event, 48000)
            centroids[surface] = float(np.sum(frequencies * energy) / np.sum(energy))
        self.assertGreater(centroids['glass'], centroids['wood'] * 1.5)
        self.assertGreater(centroids['leaf'], centroids['car-roof'])

    def test_thunder_varies_and_stays_soft(self):
        details = []
        for seed in (1, 9, 32):
            metadata = {}
            event = synthesize(np.random.default_rng(seed), 'distant', metadata, model='legacy')
            self.assertTrue(np.isfinite(event).all())
            self.assertLessEqual(np.max(np.abs(event)), .12)
            self.assertLess(np.max(np.abs(event[:480])), .02)
            self.assertLess(np.max(np.abs(event[-480:])), .002)
            details.append(metadata)
        self.assertGreater(len({d['style'] for d in details}), 1)
        self.assertEqual(len({d['duration'] for d in details}), 3)

    def test_invalid_preset_parameters(self):
        original = load_preset('car')
        for key, value in (('surface', 'unknown'), ('pan', [-2, 0]),
                           ('distance', [2, 1]), ('rate', -1)):
            settings = copy.deepcopy(original)
            settings['drops'][0][key] = value
            with self.assertRaises(ValueError):
                validate_preset(settings)
        for kwargs in ({'wind_mode': 'invalid'}, {'texture': 'invalid'}):
            with self.assertRaises(ValueError):
                render(duration=.1, **kwargs)

    def test_envelope_is_bounded_and_smooth(self):
        envelope = organic_envelope(np.random.default_rng(33), 480000, depth=.2)
        self.assertTrue(np.all((envelope >= .8) & (envelope <= 1.2)))
        self.assertLess(np.max(np.abs(np.diff(envelope))), .0001)

    def test_cli_wav_and_metadata(self):
        root = Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'car.wav'
            result = subprocess.run([sys.executable, str(root/'rain_generator.py'),
                                     '--preset', 'car-rain', '--duration', '.3', '--seed', '32',
                                     '--wind', 'light', '--thunder', 'none', '--output', str(output)],
                                    capture_output=True, text=True, cwd=root)
            self.assertEqual(result.returncode, 0, result.stderr)
            info = sf.info(output)
            self.assertEqual((info.samplerate, info.channels, info.frames, info.subtype),
                             (48000, 2, 14400, 'PCM_24'))
            audio, _ = sf.read(output)
            self.assertTrue(np.isfinite(audio).all())
            self.assertLess(np.max(np.abs(audio)), .81)
            metadata = json.loads(output.with_suffix('.json').read_text())
            self.assertEqual(metadata['seed'], 32)
            self.assertEqual(metadata['synthesis'], 'modern')
            self.assertEqual(metadata['synthesis_version'], 'v3')
            self.assertEqual(metadata['settings']['rain']['texture'], 'field')
            self.assertTrue(all(layer['model'] == 'modern'
                                for layer in metadata['settings']['drops']))
            self.assertEqual(len(metadata['drop_events']), 2)


if __name__ == '__main__':
    unittest.main()
