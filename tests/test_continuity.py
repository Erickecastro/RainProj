import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from scipy import signal
import soundfile as sf

from production.spec import Production, make_production, parse_duration
from production.stream import write_stream
from production.quality import file_hash
from rain import SAMPLE_RATE
from rain.continuous import Events, Scene
from rain.engine import BASE_PRESETS, load_preset
from rain.state import Acoustics, Envelope, Filter


class ContinuityTests(unittest.TestCase):
    def test_filter_retains_the_exact_causal_response(self):
        rng = np.random.default_rng(32)
        source = rng.normal(size=(12000, 2))
        filt = Filter((65, 550), 'bandpass')
        actual = np.concatenate([filt.process(part) for part in np.split(source, [1, 17, 1000, 2345, 11999])])
        expected = signal.sosfilt(filt.sos, source, axis=0)
        np.testing.assert_array_equal(actual, expected)

    def test_envelope_keeps_anchors_across_arbitrary_reads(self):
        whole = Envelope(np.random.default_rng(42), .003, .4).read(0, 20000)
        split = Envelope(np.random.default_rng(42), .003, .4)
        parts, position = [], 0
        for size in (1, 19, 300, 7, 1500, 7000, 11173):
            parts.append(split.read(position, size))
            position += size
        np.testing.assert_array_equal(whole, np.concatenate(parts))
        self.assertTrue(np.all((whole >= .6) & (whole <= 1.4)))

    def test_reflections_cross_the_read_boundary(self):
        settings = {'cutoff': 12000, 'gain': .9, 'reflections': [[.017, .2], [.049, .1]]}
        source = np.zeros((8000, 2))
        source[2400, 0] = 1.
        whole = Acoustics(settings).process(source)
        split = Acoustics(settings)
        parts = np.concatenate([split.process(source[:2500]), split.process(source[2500:])])
        np.testing.assert_array_equal(parts, whole)
        self.assertGreater(np.max(np.abs(parts[3200:, 1])), .01)

    def test_event_tails_are_preserved_even_with_one_frame_reads(self):
        def source(rng, seconds):
            return np.ones((150, 2))*rng.uniform(.01, .03)
        whole = Events(np.random.default_rng(9), 500, source)
        split = Events(np.random.default_rng(9), 500, source)
        reference = whole.read(1200)
        actual = np.concatenate([split.read(size) for size in (1, 5, 90, 11, 400, 693)])
        np.testing.assert_array_equal(reference, actual)
        self.assertEqual(whole.count, split.count)

    def test_scene_is_independent_of_read_sizes_for_every_modern_preset(self):
        for preset in BASE_PRESETS:
            with self.subTest(preset=preset):
                settings = load_preset(preset)
                whole, split = Scene(settings, 37), Scene(settings, 37)
                reference = whole.read(24000)
                actual = np.concatenate([split.read(size) for size in (1, 7, 101, 4096, 12000, 7795)])
                np.testing.assert_array_equal(reference, actual)
                self.assertEqual(whole.metadata(), split.metadata())
                self.assertTrue(np.isfinite(actual).all())

    def test_legacy_wind_can_run_continuously_with_modern_rain(self):
        settings = load_preset('forest')
        a, b = Scene(settings, 10, 'legacy'), Scene(settings, 10, 'legacy')
        np.testing.assert_array_equal(a.read(48000), np.concatenate([b.read(24000), b.read(24000)]))

    def test_real_duration_envelopes_cross_twenty_and_forty_second_boundaries(self):
        settings = load_preset('forest')
        settings['rain']['micro_rate'] = 1  # Exercise long DSP state cheaply.
        for layer in settings['drops']:
            layer['rate'] = .1
        whole, split = Scene(settings, 48), Scene(settings, 48)
        reference = whole.read(42*SAMPLE_RATE)
        position = 0
        for size in (19*SAMPLE_RATE+13, 20*SAMPLE_RATE-13, 3*SAMPLE_RATE):
            part = split.read(size)
            np.testing.assert_array_equal(part, reference[position:position+size])
            position += size
        self.assertEqual(whole.metadata(), split.metadata())

    def test_production_pcm_is_independent_of_segment_duration(self):
        with tempfile.TemporaryDirectory() as folder:
            checksums = []
            for segment in (.25, .333, .8):
                spec = make_production('forest', 'windy', 32, ['2s'], segment_seconds=segment)
                path = Path(folder)/f'{segment}.wav'
                timeline = write_stream(path, spec, spec.maximum_frames)
                checksums.append(file_hash(path))
                self.assertEqual(timeline['crossfade_frames'], 0)
                self.assertEqual(timeline['scene']['frames_consumed'], spec.maximum_frames)
            self.assertEqual(len(set(checksums)), 1)

    def test_continuous_preview_is_master_prefix_before_end_fade(self):
        spec = make_production('forest', 'windy', 42, ['3s'], preview_seconds='1.5s', segment_seconds=.7)
        with tempfile.TemporaryDirectory() as folder:
            master, preview = Path(folder)/'master.wav', Path(folder)/'preview.wav'
            write_stream(master, spec, spec.maximum_frames)
            write_stream(preview, spec, round(spec.preview_seconds*SAMPLE_RATE))
            full, _ = sf.read(master)
            small, _ = sf.read(preview)
            np.testing.assert_array_equal(full[:SAMPLE_RATE], small[:SAMPLE_RATE])

    def test_recipe_distinguishes_new_mode_and_preserves_old_digests(self):
        modern = make_production('forest', 'windy', 42, ['10h'])
        legacy = make_production('forest', 'windy', 42, ['10h'], synthesis='legacy')
        self.assertEqual(modern.continuity, 'continuous')
        self.assertEqual(legacy.continuity, 'crossfade')
        fixture = Path(__file__).parent/'fixtures/recipes/crossfade.json'
        values = json.loads(fixture.read_text(encoding='utf-8'))
        self.assertEqual(Production.from_dict(values).to_dict(), values)
        self.assertEqual(Production.from_dict(values).continuity, 'crossfade')
        old = make_production('forest', 'windy', 42, ['10h'], continuity='crossfade')
        self.assertNotEqual(modern.identifier, old.identifier)
        self.assertEqual(Production.from_dict(modern.to_dict()).continuity, 'continuous')

    def test_one_frame_duration_roundtrips_and_unsupported_modes_fail(self):
        seconds = parse_duration('.000020834s')
        self.assertEqual(parse_duration(seconds), 1/SAMPLE_RATE)
        spec = make_production('forest', 'windy', 2, [seconds], preview_seconds=seconds)
        self.assertEqual(spec.maximum_frames, 1)
        with self.assertRaisesRegex(ValueError, 'requires'):
            make_production('forest', 'windy', 42, ['1s'], synthesis='legacy', continuity='continuous')
        with self.assertRaisesRegex(ValueError, 'Unknown continuity'):
            make_production('forest', 'windy', 42, ['1s'], continuity='')
        with self.assertRaises(ValueError):
            Scene(load_preset('forest'), 42).read(0)


if __name__ == '__main__':
    unittest.main()
