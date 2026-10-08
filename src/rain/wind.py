"""Wind selection. The legacy default preserves previously approved rain renders."""
from .models.legacy.wind import generate as legacy_wind
from .models.modern.wind import generate as modern_wind

MODES = {'none': 0.0, 'light': .04, 'medium': .075, 'strong': .13}
PROFILES = ('modern', 'legacy')

def generate(rng, samples, gain, foliage=0, profile='legacy'):
    if profile not in PROFILES:
        raise ValueError('Unknown wind profile')
    synth = modern_wind if profile == 'modern' else legacy_wind
    return synth(rng, samples, gain, foliage)
