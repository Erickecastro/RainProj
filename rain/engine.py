import json
import copy
from pathlib import Path

import numpy as np

from . import SAMPLE_RATE, DEFAULT_SYNTHESIS, ENGINE_VERSION, noise, drops, thunder, wind, environments, mixer
from .surfaces import SURFACES, WET_BANDS, ALIASES as SURFACE_ALIASES
from .models import SYNTHESIS_MODELS, SYNTHESIS_VERSIONS, normalize_synthesis

PRESET_DIR = Path(__file__).resolve().parent.parent / 'presets'
BASE_PRESETS = ('gentle-rain', 'window', 'bedroom', 'forest', 'storm', 'car', 'cabin')
ALIASES = {'rain-window': 'window', 'cozy-bedroom': 'bedroom',
           'forest-rain': 'forest', 'car-rain': 'car', 'wooden-cabin': 'cabin'}
PRESETS = BASE_PRESETS + tuple(ALIASES)
TEXTURES = ('classic', 'detailed', 'field')
INTENSITIES = {
    'gentle': {'gain': .78, 'density': .55, 'brightness': -.08, 'variation': .7},
    'medium': {'gain': 1., 'density': 1., 'brightness': 0., 'variation': 1.},
    'heavy': {'gain': 1.3, 'density': 1.85, 'brightness': .10, 'variation': 1.3},
}


def _number(value, low, high, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not np.isfinite(value) or not low <= value <= high:
        raise ValueError(f'Invalid {name}: expected {low}..{high}')


def validate_preset(settings):
    rain = settings['rain']
    _number(rain['gain'], 0, 1, 'rain gain')
    _number(rain['brightness'], 0, 1, 'brightness')
    _number(rain['variation'], 0, .9, 'variation')
    if rain.get('texture', 'classic') not in TEXTURES:
        raise ValueError('Unknown rain texture')
    _number(rain.get('micro_rate', 100), 1, 1000, 'micro impact rate')
    environment = settings['environment']
    for key in ('cutoff', 'interior_cutoff'):
        if key in environment:
            _number(environment[key], 30, 20000, key)
    _number(environment['gain'], 0, 1, 'environment gain')
    _number(environment.get('room_tone', 0), 0, .1, 'room tone')
    _number(environment.get('foliage', 0), 0, 1, 'foliage')
    for seconds, gain in environment.get('reflections', []):
        _number(seconds, .001, 1, 'reflection delay')
        _number(gain, 0, .3, 'reflection gain')
    layers = settings['drops'] if isinstance(settings['drops'], list) else [settings['drops']]
    for layer in layers:
        _number(layer['rate'], 0, 200, 'drop rate')
        _number(layer['gain'], 0, .5, 'drop gain')
        surface = SURFACE_ALIASES.get(layer['surface'], layer['surface'])
        surface_registry = WET_BANDS if layer.get('model') in ('modern', 'experimental') else SURFACES
        if surface not in surface_registry:
            raise ValueError('Unknown surface')
        if layer.get('model', 'surface') not in ('classic', 'surface', 'modern', 'experimental'):
            raise ValueError('Unknown impact model')
        if layer.get('acoustics', 'direct') not in ('direct', 'room', 'outside'):
            raise ValueError('Unknown impact acoustics')
        for key, low, high in (('pan', -1, 1), ('distance', 0, 5)):
            limits = layer.get(key, [low, high])
            if len(limits) != 2 or limits[0] > limits[1]:
                raise ValueError(f'Invalid {key} range')
            for limit in limits:
                _number(limit, low, high, key)
    if settings['thunder'] not in thunder.MODES:
        raise ValueError('Unknown thunder mode')
    _number(settings['wind'], 0, .3, 'wind gain')


def load_preset(name, synthesis=DEFAULT_SYNTHESIS):
    if name not in PRESETS:
        raise ValueError('Unknown preset')
    family = normalize_synthesis(synthesis)
    with (PRESET_DIR / family / f'{ALIASES.get(name, name)}.json').open(encoding='utf-8') as handle:
        settings = json.load(handle)
    settings['name'] = name
    try:
        validate_preset(settings)
    except (KeyError, TypeError) as error:
        raise ValueError(f'Invalid preset structure: {name}') from error
    return settings


def resolve_settings(settings, intensity=None, thunder_mode=None, wind_mode=None, texture=None):
    """Resolve optional controls once, for both direct renders and productions."""
    settings = copy.deepcopy(settings)
    validate_preset(settings)
    layers = settings['drops'] if isinstance(settings['drops'], list) else [settings['drops']]
    if intensity is not None:
        if intensity not in INTENSITIES:
            raise ValueError('Unknown intensity')
        modifier = INTENSITIES[intensity]
        rain = settings['rain']
        rain['gain'] *= modifier['gain']
        rain['brightness'] = float(np.clip(rain['brightness'] + modifier['brightness'], 0, 1))
        rain['variation'] *= modifier['variation']
        rain['micro_rate'] = rain.get('micro_rate', 100) * modifier['density']
        for layer in layers:
            layer['rate'] *= modifier['density']
    mode = settings['thunder'] if thunder_mode is None else thunder_mode
    if mode not in thunder.MODES:
        raise ValueError('Unknown thunder mode')
    if wind_mode is not None:
        if wind_mode not in wind.MODES:
            raise ValueError('Unknown wind mode')
        settings['wind'] = wind.MODES[wind_mode]
    if texture is not None:
        if texture not in TEXTURES:
            raise ValueError('Unknown rain texture')
        settings['rain']['texture'] = texture
    settings['thunder'] = mode
    return settings


def render(preset='gentle-rain', duration=60, seed=42, intensity=None,
           thunder_mode=None, wind_mode=None, texture=None, metadata=None, progress=None,
           synthesis=DEFAULT_SYNTHESIS, wind_profile='legacy', preset_settings=None,
           apply_fades=True):
    """Compose independent weather and impact layers; return stereo float audio.

    Optional metadata receives resolved settings and stochastic event information.
    Rendering is still in memory; no layer caches or sample files are read.
    """
    if not np.isfinite(duration) or duration <= 0 or round(duration * SAMPLE_RATE) < 1:
        raise ValueError('Duration must be finite and at least one sample')
    if not isinstance(seed, int) or isinstance(seed, bool) or seed < 0:
        raise ValueError('Seed must be a nonnegative integer')
    synthesis = normalize_synthesis(synthesis)
    base = load_preset(preset, synthesis) if preset_settings is None else preset_settings
    settings = resolve_settings(base, intensity, thunder_mode, wind_mode, texture)
    if wind_profile not in wind.PROFILES:
        raise ValueError('Unknown wind profile')
    layers = settings['drops'] if isinstance(settings['drops'], list) else [settings['drops']]
    mode = settings['thunder']
    samples = round(duration * SAMPLE_RATE)
    seeds = np.random.SeedSequence(seed).spawn(5)
    rngs = [np.random.default_rng(s) for s in seeds]
    drop_rngs = [rngs[1]] + [np.random.default_rng(s) for s in seeds[1].spawn(len(layers)-1)]
    thunder_events, drop_events = [], []
    notify = progress or (lambda message: None)
    notify('Gerando chuva continua e microimpactos...')
    audio = noise.generate(rngs[0], samples, settings['rain'])
    notify(f'Gerando trovoes ({mode}) e vento...')
    audio += thunder.generate(rngs[2], samples, mode, thunder_events, model=synthesis)
    audio += wind.generate(rngs[3], samples, settings['wind'], settings['environment'].get('foliage', 0), profile=wind_profile)
    notify('Aplicando acustica externa...')
    audio = environments.apply(audio, settings['environment'])
    for layer, rng in zip(layers, drop_rngs):
        notify(f"Gerando impactos: {layer['surface']}...")
        impacts = drops.generate(rng, samples, layer, drop_events)
        acoustics = layer.get('acoustics', 'direct')
        if acoustics == 'outside':
            impacts = environments.apply(impacts, settings['environment'])
        elif acoustics == 'room':
            impacts = environments.room(impacts, settings['environment'])
        audio += impacts
    audio += environments.ambience(rngs[4], samples, settings['environment'])
    peak_before = float(np.max(np.abs(audio)))
    notify('Mixando e controlando picos...')
    audio = mixer.finish(audio, apply_fades=apply_fades)
    if metadata is not None:
        metadata.update(engine_version=ENGINE_VERSION, synthesis=synthesis, wind_profile=wind_profile,
                        synthesis_version=SYNTHESIS_VERSIONS[synthesis], seed=seed, duration=duration,
                        sample_rate=SAMPLE_RATE, frames=samples, channels=2,
                        subtype='PCM_24', settings=settings, thunder_events=thunder_events,
                        drop_events=drop_events, peak_before=peak_before,
                        peak=float(np.max(np.abs(audio))),
                        rms=float(np.sqrt(np.einsum('ij,ij->', audio, audio) / audio.size)),
                        attenuation_db=float(20*np.log10(min(1, .8 / max(peak_before, 1e-12)))))
    return audio
