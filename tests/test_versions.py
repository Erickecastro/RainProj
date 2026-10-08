import hashlib
import json
from pathlib import Path
import unittest

import numpy as np

from rain.engine import load_preset, render


class VersionTests(unittest.TestCase):
    def test_legacy_signals_are_unchanged(self):
        references = json.loads((Path(__file__).parent/'fixtures/checksums/legacy_v2.json').read_text())
        for preset, checksum in references.items():
            with self.subTest(preset=preset):
                audio = render(preset, .75, 123, synthesis='legacy')
                self.assertEqual(hashlib.sha256(audio.tobytes()).hexdigest(), checksum)

    def test_old_model_names_are_compatible_aliases(self):
        for old_name, canonical in (('experimental', 'modern'), ('current', 'legacy')):
            metadata = {}
            actual = render('window', .3, 7, synthesis=old_name, metadata=metadata)
            expected = render('window', .3, 7, synthesis=canonical)
            np.testing.assert_array_equal(actual, expected)
            self.assertEqual(metadata['synthesis'], canonical)

    def test_presets_are_separate_and_not_mutated(self):
        modern = load_preset('gentle-rain', 'modern')
        legacy = load_preset('gentle-rain', 'legacy')
        self.assertEqual(modern['rain']['texture'], 'field')
        self.assertEqual(modern['drops']['model'], 'modern')
        self.assertNotIn('texture', legacy['rain'])
        self.assertEqual(legacy['drops']['model'], 'classic')
        modern['rain']['gain'] = 0
        self.assertEqual(load_preset('gentle-rain', 'legacy')['rain']['gain'], .16)
        self.assertEqual(load_preset('gentle-rain', 'modern')['rain']['gain'], .16)
