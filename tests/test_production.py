import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from production.package import create_package, load_package, render_package
from production.quality import audio_format, file_hash, validate_wav
from production.spec import Production, VARIATIONS, derive_seed, make_production, parse_duration
from production.stream import make_timeline, write_stream
from rain import SAMPLE_RATE
from rain.engine import load_preset, render
from rain.wind import generate


class ProductionTests(unittest.TestCase):
    def spec(self, durations=('2s',), preview_seconds='1.3s', variation='gentle'):
        return make_production('bedroom', variation, 123, durations, preview_seconds,
                               segment_seconds=.4, crossfade_seconds=.08, continuity='crossfade')

    def test_duration_units_and_invalid_values(self):
        for value, expected in [('1h', 3600), ('3h', 10800), ('8h', 28800), ('10h', 36000),
                                ('2.5m', 150), ('.125s', .125), ('12', 12)]:
            self.assertEqual(parse_duration(value), expected)
        for value in ('0', '-2m', 'nan', 'inf', '8days', '1e9', '169h'):
            with self.assertRaises(ValueError):
                parse_duration(value)

    def test_variations_modify_more_than_volume(self):
        gentle, heavy, sleep = [self.spec(variation=v) for v in ('gentle', 'heavy', 'deep-sleep')]
        self.assertGreater(heavy.settings['rain']['micro_rate'], gentle.settings['rain']['micro_rate'])
        self.assertGreater(heavy.settings['rain']['brightness'], gentle.settings['rain']['brightness'])
        self.assertLess(sleep.settings['rain']['brightness'], gentle.settings['rain']['brightness'])
        self.assertLessEqual(sleep.settings['environment']['cutoff'], 3500)
        self.assertEqual(self.spec(variation='storm').settings['thunder'], 'storm')
        self.assertEqual(self.spec(variation='windy').parameters['wind'], 'medium')
        self.assertEqual(Production.from_dict(sleep.to_dict()), sleep)
        # Resolve every environment/variation combination without generating audio.
        for preset in ('gentle-rain', 'window', 'bedroom', 'forest', 'storm', 'car', 'cabin'):
            for variation in VARIATIONS:
                make_production(preset, variation, 42, ['1h', '3h', '8h', '10h'])

    def test_derived_seeds_are_stable_and_namespaced(self):
        self.assertEqual(derive_seed(42, 'wind', 3), derive_seed(42, 'wind', 3))
        self.assertEqual(len({derive_seed(42, 'rain', i) for i in range(100)}), 100)
        self.assertNotEqual(derive_seed(42, 'wind'), derive_seed(42, 'rain'))

    def test_preview_matches_master_before_its_end_fade(self):
        spec = self.spec()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            first, preview, second = [folder/name for name in ('master.wav', 'preview.wav', 'repeat.wav')]
            timeline = write_stream(first, spec, spec.maximum_frames)
            write_stream(preview, spec, round(spec.preview_seconds*SAMPLE_RATE))
            write_stream(second, spec, spec.maximum_frames)
            self.assertEqual(file_hash(first), file_hash(second))
            full, _ = sf.read(first)
            small, _ = sf.read(preview)
            np.testing.assert_array_equal(full[:38400], small[:38400])
            self.assertEqual(len({x['seed'] for x in timeline['segments']}), 5)
            self.assertEqual(validate_wav(first, spec.maximum_frames)['format'], 'WAV')

    def test_crossfade_transitions_do_not_create_resets(self):
        spec = self.spec(durations=['3s'])
        # Correlated sources deliberately expose gain modulation, testing fade continuity.
        def source(*args, **kwargs):
            return np.full((round(args[1]*SAMPLE_RATE), 2), .1)
        with tempfile.TemporaryDirectory() as folder, patch('production.stream.engine.render', side_effect=source):
            path = Path(folder)/'blend.wav'
            write_stream(path, spec, spec.maximum_frames)
            audio, _ = sf.read(path)
            self.assertLess(np.max(np.abs(np.diff(audio, axis=0))), .0001)

    def test_thunder_tail_survives_segment_boundaries(self):
        spec = self.spec(durations=['3s'], variation='distant-thunder')
        timeline = make_timeline(spec)
        timeline['weather_anchors'] = [{'frame': 0, 'gain': 1.}, {'frame': spec.maximum_frames, 'gain': 1.}]
        timeline['thunder_events'] = [{'frame': round(.9*SAMPLE_RATE), 'seed': 9, 'mode': 'distant'}]
        def base(*args, **kwargs):
            return np.zeros((round(args[1]*SAMPLE_RATE), 2))
        def event(*args):
            return np.full((round(1.2*SAMPLE_RATE), 2), .1)
        with tempfile.TemporaryDirectory() as folder, patch('production.stream.engine.render', side_effect=base), \
                patch('production.stream.thunder_source', side_effect=event) as synth:
            path = Path(folder)/'tail.wav'
            write_stream(path, spec, spec.maximum_frames, timeline=timeline)
            audio, _ = sf.read(path)
            np.testing.assert_allclose(audio[48000:96000], .07, atol=2**-23)
            self.assertEqual(synth.call_count, 1)
            self.assertEqual(float(audio[round(2.2*SAMPLE_RATE), 0]), 0.)

    def test_rejects_nonfinite_audio_before_pcm_encoding(self):
        spec = self.spec()
        def corrupt(*args, **kwargs):
            return np.full((round(args[1]*SAMPLE_RATE), 2), np.nan)
        with tempfile.TemporaryDirectory() as folder, patch('production.stream.engine.render', side_effect=corrupt):
            with self.assertRaisesRegex(ValueError, 'Nonfinite'):
                write_stream(Path(folder)/'invalid.wav', spec, spec.maximum_frames)

    def test_quality_rejects_clipping_and_incorrect_formats(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'invalid.wav'
            for rate, channels, subtype, gain in [(44100, 2, 'PCM_24', .1), (48000, 1, 'PCM_24', .1),
                                                   (48000, 2, 'PCM_16', .1), (48000, 2, 'PCM_24', 1.)]:
                sf.write(path, np.full((48, channels), gain), rate, subtype=subtype)
                with self.assertRaises(ValueError):
                    validate_wav(path, 48)
            sf.write(path, np.zeros((48, 2)), 48000, subtype='PCM_24')
            with self.assertRaises(ValueError):
                validate_wav(path, 49)
            self.assertEqual(audio_format(48000*3600*3), 'WAV')
            self.assertEqual(audio_format(48000*3600*8), 'RF64')
            self.assertTrue(sf.check_format('RF64', 'PCM_24'))

    def test_package_has_one_master_metadata_and_provenance(self):
        with tempfile.TemporaryDirectory() as folder:
            spec = self.spec(durations=['1.5s', '2s'])
            directory, _ = create_package(spec, folder)
            preview = render_package(directory)
            self.assertEqual(render_package(directory), preview)
            render_package(directory, preview=False)
            saved, manifest = load_package(directory)
            self.assertEqual(saved.to_dict(), spec.to_dict())
            self.assertEqual(manifest['status'], 'audio_ready')
            self.assertEqual(len(list((directory/'audio').glob('*.wav'))), 1)
            self.assertEqual(len(manifest['editions']), 2)
            self.assertTrue(manifest['artifacts']['master']['quality']['finite'])
            self.assertTrue((directory/'metadata'/'source.zip').is_file())
            self.assertEqual(len(manifest['provenance']['source_digest']), 64)

    def test_hour_render_requires_existing_preview_and_approval(self):
        with tempfile.TemporaryDirectory() as folder:
            spec = self.spec(durations=['1h'], preview_seconds='.6s')
            directory, _ = create_package(spec, folder)
            with self.assertRaisesRegex(ValueError, 'Generate and listen'):
                render_package(directory, preview=False, approve_preview=True)
            preview = render_package(directory)
            with self.assertRaisesRegex(ValueError, 'explicitly approve'):
                render_package(directory, preview=False)
            # Approve the reviewed artifact; mock only the expensive hour renderer.
            with patch('production.package.write_stream', side_effect=RuntimeError('skip expensive render')) as writer:
                with self.assertRaisesRegex(RuntimeError, 'skip expensive render'):
                    render_package(directory, preview=False, approve_preview=True)
                self.assertEqual(writer.call_count, 1)
            manifest = json.loads((directory/'manifest.json').read_text())
            self.assertEqual(manifest['approval']['preview_sha256'], file_hash(preview))
            self.assertEqual(manifest['status'], 'failed')
            with preview.open('ab') as stream:
                stream.write(b'changed')
            with self.assertRaisesRegex(ValueError, 'changed'):
                render_package(directory, preview=False, approve_preview=True)

    def test_recipe_and_source_change_refuse_replay(self):
        with tempfile.TemporaryDirectory() as folder:
            directory, manifest = create_package(self.spec(), folder)
            altered = copy.deepcopy(manifest)
            altered['recipe']['seed'] += 1
            (directory/'manifest.json').write_text(json.dumps(altered))
            with self.assertRaisesRegex(ValueError, 'checksum'):
                load_package(directory)
            manifest['provenance']['engine_version'] = 'wrong'
            (directory/'manifest.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'Source/runtime'):
                load_package(directory)

    def test_cli_batch_produces_only_requested_previews(self):
        with tempfile.TemporaryDirectory() as folder:
            result = subprocess.run([sys.executable, 'produce.py', '--preset', 'forest', '--variations', 'gentle', 'windy',
                                     '--seed', '25', '--durations', '.8s', '--preview-duration', '.6s',
                                     '--segment-duration', '.4s', '--crossfade', '.08s', '--output-root', folder],
                                    cwd=Path(__file__).resolve().parent.parent, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            manifests = list(Path(folder).glob('*/manifest.json'))
            self.assertEqual(len(manifests), 2)
            for path in manifests:
                manifest = json.loads(path.read_text())
                self.assertEqual(manifest['status'], 'preview_ready_for_review')
                self.assertEqual(set(manifest['artifacts']), {'preview'})
                self.assertEqual(len(list((path.parent/'audio').glob('*.wav'))), 0)


class WindTests(unittest.TestCase):
    def test_modern_wind_is_finite_stereo_and_reproducible(self):
        first = generate(np.random.default_rng(42), 96000, .13, .8, profile='modern')
        second = generate(np.random.default_rng(42), 96000, .13, .8, profile='modern')
        np.testing.assert_array_equal(first, second)
        self.assertTrue(np.isfinite(first).all())
        self.assertGreater(np.std(first[:, 0]-first[:, 1]), 0.)
        self.assertLess(np.max(np.abs(first)), .3)
        np.testing.assert_array_equal(generate(np.random.default_rng(3), 48, 0, profile='modern'), np.zeros((48, 2)))

    def test_wind_profile_preserves_independent_rain_events(self):
        legacy, modern = {}, {}
        a = render('forest', .5, 22, wind_profile='legacy', metadata=legacy)
        b = render('forest', .5, 22, wind_profile='modern', metadata=modern)
        self.assertEqual(legacy['drop_events'], modern['drop_events'])
        self.assertEqual(legacy['thunder_events'], modern['thunder_events'])
        self.assertFalse(np.array_equal(a, b))
        self.assertEqual(load_preset('forest')['rain']['texture'], 'field')


if __name__ == '__main__':
    unittest.main()
