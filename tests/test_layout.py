"""Contracts for source packaging, saved recipes and the reference library."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from production.package import create_package, ROOT, source_files
from production.quality import file_hash, validate_wav
from production.spec import Production, make_production
from rain import SAMPLE_RATE
from rain.engine import PRESET_DIR
from rain.paths import PRODUCTION_DIR, PROJECT_ROOT, RENDER_DIR


class LayoutTests(unittest.TestCase):
    def test_catalog_matches_preserved_audio_and_metadata(self):
        root = ROOT/'assets/audio'
        entries = json.loads((root/'catalog.json').read_text(encoding='utf-8'))['assets']
        self.assertEqual(len(entries), 10)
        listed = set()
        for item in entries:
            with self.subTest(path=item['path']):
                path = root/item['path']
                self.assertTrue(path.resolve().is_relative_to(root.resolve()))
                self.assertEqual(file_hash(path), item['sha256'])
                quality = validate_wav(path, 30*SAMPLE_RATE)
                self.assertEqual(quality['sha256'], item['sha256'])
                self.assertTrue((root/item['metadata']).is_file())
                listed.add(path.resolve())
        self.assertEqual(listed, {path.resolve() for path in root.rglob('*.wav')})

    def test_sources_and_presets_are_in_snapshot(self):
        self.assertEqual(PRESET_DIR, ROOT/'src/rain/presets')
        self.assertEqual(PROJECT_ROOT, ROOT)
        self.assertEqual(RENDER_DIR, ROOT/'var/renders')
        self.assertEqual(PRODUCTION_DIR, ROOT/'var/productions')
        spec = make_production('forest', 'windy', 8, ['1s'])
        with tempfile.TemporaryDirectory() as directory:
            folder, _ = create_package(spec, directory)
            with zipfile.ZipFile(folder/'metadata/source.zip') as archive:
                names = set(archive.namelist())
                self.assertIn('pyproject.toml', names)
                self.assertIn('src/rain/presets/modern/forest.json', names)
                self.assertIn('src/production/cli.py', names)
                self.assertEqual(names-{'resolved-production.json'},
                                 {path.relative_to(ROOT).as_posix() for path in source_files()})

    def test_recipe_cli_works_outside_the_repository(self):
        recipe = ROOT/'productions/forest-windy.json'
        expected = Production.from_dict(json.loads(recipe.read_text(encoding='utf-8')))
        self.assertEqual(expected.preset, 'forest')
        self.assertEqual(expected.seed, 42)
        self.assertEqual(expected.continuity, 'continuous')
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, '-m', 'production.cli', '--recipe', str(recipe),
                                     '--plan', '--output-root', directory, '--seed', '999'],
                                    cwd=directory, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            actual = json.loads((Path(directory)/expected.identifier/'manifest.json').read_text(encoding='utf-8'))
            self.assertEqual(actual['recipe'], expected.to_dict())
