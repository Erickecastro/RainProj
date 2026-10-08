import copy
from dataclasses import asdict, dataclass
import hashlib
import json
import math
import re

import numpy as np

from rain import SAMPLE_RATE
from rain.engine import ALIASES, load_preset, resolve_settings, validate_preset
from rain.models import normalize_synthesis
from rain.wind import PROFILES as WIND_PROFILES

VARIATIONS = {
    'gentle': {'intensity': 'gentle', 'thunder': 'none', 'mood': 'natural'},
    'medium': {'intensity': 'medium', 'thunder': 'none', 'mood': 'natural'},
    'heavy': {'intensity': 'heavy', 'thunder': 'none', 'mood': 'natural'},
    'distant-thunder': {'intensity': 'gentle', 'thunder': 'distant', 'wind': 'none', 'mood': 'natural'},
    'storm': {'intensity': 'heavy', 'thunder': 'storm', 'wind': 'strong', 'mood': 'natural'},
    'deep-sleep': {'intensity': 'gentle', 'thunder': 'none', 'wind': 'none', 'mood': 'deep-sleep'},
    'windy': {'intensity': 'medium', 'thunder': 'none', 'wind': 'medium', 'mood': 'natural'},
}
CONTINUITY_MODES = ('continuous', 'crossfade')


def parse_duration(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        seconds = float(value)
    else:
        match = re.fullmatch(r'\s*(\d+(?:\.\d+)?|\.\d+)\s*([smh]?)\s*', str(value), re.I)
        if not match:
            raise ValueError('Use seconds, minutes or hours, e.g. 30s, 3m, 8h')
        seconds = float(match[1]) * {'': 1, 's': 1, 'm': 60, 'h': 3600}[match[2].lower()]
    if not math.isfinite(seconds) or not 1/SAMPLE_RATE <= seconds <= 7*24*3600:
        raise ValueError('Duration must be at least one sample and at most seven days')
    return round(seconds*SAMPLE_RATE)/SAMPLE_RATE


def derive_seed(seed, namespace, index=0):
    salt = int.from_bytes(hashlib.sha256(namespace.encode()).digest()[:8], 'little')
    return int(np.random.SeedSequence([seed, salt, index]).generate_state(1, dtype=np.uint64)[0])


def digest(value):
    data = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return hashlib.sha256(data).hexdigest()


@dataclass
class Production:
    preset: str
    variation: str
    seed: int
    production_seed: int
    durations: list[float]
    preview_seconds: float
    segment_seconds: float
    crossfade_seconds: float
    synthesis: str
    wind_profile: str
    parameters: dict
    settings: dict
    continuity: str = 'crossfade'

    @property
    def maximum_frames(self):
        return round(max(self.durations)*SAMPLE_RATE)

    @property
    def identifier(self):
        return f'{self.preset}-{self.variation}-seed{self.seed}-{digest(self.to_dict())[:10]}'

    def to_dict(self):
        result = asdict(self)
        if self.continuity == 'crossfade':
            result.pop('continuity')  # Preserve the original recipe schema/digest.
        return result

    @classmethod
    def from_dict(cls, values):
        spec = cls(**values)
        spec.validate()
        return spec

    def validate(self):
        if not isinstance(self.seed, int) or isinstance(self.seed, bool) or self.seed < 0:
            raise ValueError('Seed must be a nonnegative integer')
        if not isinstance(self.production_seed, int) or self.production_seed < 0:
            raise ValueError('Invalid production seed')
        if self.variation not in VARIATIONS:
            raise ValueError('Unknown variation')
        if not self.durations or any(parse_duration(x) != x for x in self.durations):
            raise ValueError('Invalid production durations')
        if not math.isfinite(self.segment_seconds) or not .05 <= self.segment_seconds <= 60:
            raise ValueError('Segment duration must be between 0.05 and 60 seconds')
        if self.continuity not in CONTINUITY_MODES:
            raise ValueError('Unknown continuity mode')
        if not math.isfinite(self.crossfade_seconds) or self.crossfade_seconds <= 0:
            raise ValueError('Crossfade duration must be positive and finite')
        if self.continuity == 'crossfade' and self.crossfade_seconds >= self.segment_seconds/2:
            raise ValueError('Crossfade must be positive and shorter than half a segment')
        if parse_duration(self.preview_seconds) != self.preview_seconds:
            raise ValueError('Invalid preview duration')
        if self.synthesis != normalize_synthesis(self.synthesis) or self.wind_profile not in WIND_PROFILES:
            raise ValueError('Invalid synthesis configuration')
        validate_preset(self.settings)
        layers = self.settings['drops'] if isinstance(self.settings['drops'], list) else [self.settings['drops']]
        if self.continuity == 'continuous' and (self.settings['rain'].get('texture') != 'field'
                                                or any(layer.get('model') == 'classic' for layer in layers)):
            raise ValueError('Continuous mode requires field rain and surface impacts; use crossfade for legacy')


def make_production(preset, variation, seed, durations, preview_seconds=180,
                    segment_seconds=20, crossfade_seconds=2, synthesis='modern', wind_profile='modern', continuity=None):
    if variation not in VARIATIONS:
        raise ValueError('Unknown variation')
    family = normalize_synthesis(synthesis)
    canonical_preset = ALIASES.get(preset, preset)
    settings = load_preset(canonical_preset, family)
    parameters = copy.deepcopy(VARIATIONS[variation])
    settings = resolve_settings(settings, intensity=parameters['intensity'],
                                thunder_mode=parameters['thunder'], wind_mode=parameters.get('wind'))
    layers = settings['drops'] if isinstance(settings['drops'], list) else [settings['drops']]
    if 'wind' not in parameters:
        parameters['wind'] = 'preset'
    if parameters['mood'] == 'deep-sleep':
        settings['rain']['brightness'] *= .7
        settings['rain']['variation'] *= .65
        settings['environment']['cutoff'] = min(settings['environment']['cutoff'], 3500)
        for layer in layers:
            layer['gain'] *= .75
            layer['rate'] *= .8
            near, far = layer.get('distance', [.15, 1.2])
            layer['distance'] = [near+.25, far+.25]
    normalized_durations = sorted(set(parse_duration(x) for x in durations))
    if not isinstance(seed, int) or isinstance(seed, bool) or seed < 0:
        raise ValueError('Seed must be a nonnegative integer')
    spec = Production(canonical_preset, variation, seed,
                      derive_seed(seed, f'production:{canonical_preset}:{variation}'), normalized_durations,
                      parse_duration(preview_seconds), parse_duration(segment_seconds),
                      parse_duration(crossfade_seconds), family, wind_profile, parameters, settings,
                      continuity if continuity is not None else ('continuous' if family == 'modern' else 'crossfade'))
    spec.validate()
    return spec
