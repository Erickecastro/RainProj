"""Local packages, provenance, approval and validated audio artifacts."""
from datetime import datetime, timezone
import json
import platform
from pathlib import Path
import zipfile

import numpy as np
import scipy
import soundfile as sf

from rain import ENGINE_VERSION, SAMPLE_RATE
from rain.paths import PROJECT_ROOT, PRODUCTION_DIR
from . import PIPELINE_VERSION
from .quality import file_hash, validate_wav
from .spec import Production, digest
from .stream import write_stream

ROOT = PROJECT_ROOT
ENVIRONMENTS = {'bedroom': 'Cozy Bedroom', 'window': 'Rain on a Window', 'forest': 'Forest',
                'car': 'Rain Inside a Car', 'cabin': 'Wooden Cabin', 'storm': 'Open Storm',
                'gentle-rain': 'Open Rain'}


def write_json(path, value):
    path = Path(path)
    temporary = path.with_name(path.name+'.tmp')
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+'\n', encoding='utf-8')
    temporary.replace(path)


def runtime():
    return dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                soundfile=sf.__version__, libsndfile=sf.__libsndfile_version__)


def source_files():
    paths = [path for folder in ('src/rain', 'src/production') for path in (ROOT/folder).rglob('*.py')]
    paths += list((ROOT/'src'/'rain'/'presets').rglob('*.json'))
    paths += [ROOT/name for name in ('produce.py', 'rain_generator.py', 'requirements.txt', 'pyproject.toml')]
    return sorted(paths)


def provenance():
    checksums = {path.relative_to(ROOT).as_posix(): file_hash(path) for path in source_files()}
    return dict(engine_version=ENGINE_VERSION, pipeline_version=PIPELINE_VERSION,
                runtime=runtime(), source_files=checksums, source_digest=digest(checksums))


def metadata(spec):
    environment = ENVIRONMENTS[spec.preset]
    suffix = {'gentle': 'Gentle Rain', 'medium': 'Steady Rain', 'heavy': 'Heavy Rain',
              'distant-thunder': 'Rain & Distant Thunder', 'storm': 'Rain, Wind & Thunder',
              'deep-sleep': 'Gentle Rain for Deep Sleep', 'windy': 'Rain & Wind'}[spec.variation]
    editions = []
    for seconds in spec.durations:
        duration = f'{seconds/3600:g} Hours' if seconds >= 3600 else f'{seconds/60:g} Minutes' if seconds >= 60 else f'{seconds:g} Seconds'
        editions.append({'duration_seconds': seconds, 'title': f'{environment} — {suffix} — {duration}',
                         'suggested_filename': f'{spec.preset}-{spec.variation}-{seconds:g}s',
                         'description': f'MizuDrop procedural {suffix.lower()} ambience in {environment.lower()}. '
                                        'Stereo 48 kHz / 24-bit audio for relaxation and concentration. '
                                        'Created with RainProj procedural synthesis.',
                         'master': 'audio/master.wav', 'start_frame': 0,
                         'frames': round(seconds*SAMPLE_RATE), 'export_end_fade_seconds': .5})
    return dict(brand='MizuDrop', environment=environment, seed=spec.seed,
                parameters=spec.parameters, editions=editions, publication_status='local suggestions only')


def create_package(spec, output_root=PRODUCTION_DIR):
    spec.validate()
    directory = Path(output_root)/spec.identifier
    if (directory/'manifest.json').exists():
        saved, manifest = load_package(directory)
        if saved.to_dict() != spec.to_dict():
            raise ValueError('Existing package has a different recipe')
        return directory, manifest
    directory.mkdir(parents=True, exist_ok=True)
    for folder in ('previews', 'audio', 'metadata'):
        (directory/folder).mkdir(exist_ok=True)
    manifest = dict(schema_version=1, brand='MizuDrop', production_id=spec.identifier,
                    created_utc=datetime.now(timezone.utc).isoformat(), status='planned',
                    recipe=spec.to_dict(), recipe_digest=digest(spec.to_dict()), provenance=provenance(),
                    source_snapshot='metadata/source.zip', artifacts={}, approval=None,
                    editions=metadata(spec)['editions'],
                    future_video={'audio_master': 'audio/master.wav', 'duration_editions': 'metadata/suggestions.json',
                                  'renderer': 'FFmpeg', 'implemented': False})
    write_json(directory/'metadata'/'recipe.json', spec.to_dict())
    write_json(directory/'metadata'/'suggestions.json', metadata(spec))
    with zipfile.ZipFile(directory/'metadata'/'source.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
        for path in source_files():
            archive.write(path, path.relative_to(ROOT).as_posix())
        archive.writestr('resolved-production.json', json.dumps(spec.to_dict(), indent=2))
    manifest['source_snapshot_sha256'] = file_hash(directory/'metadata'/'source.zip')
    write_json(directory/'manifest.json', manifest)
    return directory, manifest


def load_package(directory):
    directory = Path(directory)
    manifest = json.loads((directory/'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('schema_version') != 1:
        raise ValueError('Unsupported production manifest version')
    spec = Production.from_dict(manifest['recipe'])
    if digest(spec.to_dict()) != manifest['recipe_digest']:
        raise ValueError('Production recipe checksum mismatch')
    current = provenance()
    if current != manifest['provenance']:
        raise ValueError('Source/runtime differs from the recorded production. Use its source snapshot and pinned dependencies to replay.')
    return spec, manifest


def artifact_path(directory, relative):
    root = Path(directory).resolve()
    path = (root/relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError('Artifact path leaves the production directory')
    return path


def checked_artifact(directory, artifact):
    quality = validate_wav(artifact_path(directory, artifact['path']), artifact['quality']['frames'])
    if quality['sha256'] != artifact['quality']['sha256']:
        raise ValueError('Recorded audio changed after validation')
    return quality


def render_package(directory, preview=True, approve_preview=False, progress=None):
    directory = Path(directory)
    spec, manifest = load_package(directory)
    frames = min(round(spec.preview_seconds*SAMPLE_RATE), spec.maximum_frames) if preview else spec.maximum_frames
    if not preview and frames >= 3600*SAMPLE_RATE:
        candidate = manifest['artifacts'].get('preview')
        if candidate is None:
            raise ValueError('Generate and listen to a preview before rendering hours of audio')
        checked_artifact(directory, candidate)
        approved = dict(preview_sha256=candidate['quality']['sha256'], recipe_digest=manifest['recipe_digest'],
                        source_digest=manifest['provenance']['source_digest'])
        if approve_preview:
            manifest['approval'] = approved
            write_json(directory/'manifest.json', manifest)
        if manifest.get('approval') != approved:
            raise ValueError('After listening, explicitly approve this preview with --approve-preview')
    key = 'preview' if preview else 'master'
    if key in manifest['artifacts']:
        checked_artifact(directory, manifest['artifacts'][key])
        return artifact_path(directory, manifest['artifacts'][key]['path'])
    relative = f'previews/preview_{frames/SAMPLE_RATE:g}s.wav' if preview else 'audio/master.wav'
    destination = artifact_path(directory, relative)
    partial = destination.with_name(destination.stem+'.partial.wav')
    manifest['status'] = 'rendering_preview' if preview else 'rendering_master'
    write_json(directory/'manifest.json', manifest)
    try:
        timeline = write_stream(partial, spec, frames, progress=progress)
        quality = validate_wav(partial, frames)
        partial.replace(destination)
        timeline_name = f'metadata/{key}_timeline.json'
        write_json(directory/timeline_name, timeline)
        manifest['artifacts'][key] = dict(path=relative, quality=quality, timeline=timeline_name,
                                         timeline_sha256=file_hash(directory/timeline_name))
        manifest['status'] = 'preview_ready_for_review' if preview else 'audio_ready'
        manifest.pop('last_error', None)
        write_json(directory/'manifest.json', manifest)
    except Exception as error:
        manifest.update(status='failed', last_error=f'{type(error).__name__}: {error}')
        write_json(directory/'manifest.json', manifest)
        raise
    return destination
