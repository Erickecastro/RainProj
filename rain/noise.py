"""Dispatch rain texture; implementations live in models/modern and models/legacy."""
from .models.legacy.noise import classic
from .models.legacy.noise import generate as legacy_rain
from .models.modern.noise import generate as field


def generate(rng, samples, settings):
    texture = settings.get('texture', 'classic')
    if texture == 'field':
        return field(rng, samples, settings)
    if texture in ('classic', 'detailed'):
        return legacy_rain(rng, samples, settings)
    raise ValueError('Unknown rain texture')
