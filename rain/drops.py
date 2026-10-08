"""Shared drop scheduling, with explicitly selected surface synthesis."""
import numpy as np
from . import SAMPLE_RATE
from .models.legacy.drops import SURFACES, generate as classic
from .models.legacy.surfaces import impact
from .models.modern.surfaces import impact as diffuse_impact
from .events import add_event
from .propagation import place

def source(rng, settings):
    """One approved surface event and its pan, shared by both schedulers."""
    size = np.clip(rng.lognormal(-.18, .45), .35, 2.5)
    distance = rng.uniform(*settings.get('distance', [.15, 1.2]))
    modern = settings.get('model') in ('modern', 'experimental')
    synth = diffuse_impact if modern else impact
    event = synth(rng, settings['surface'], size, rng.uniform(.65, 1.4), distance)
    pan = rng.uniform(*settings.get('pan', [-.75, .75]))
    event = event * settings['gain'] * rng.uniform(.65, 1.15)
    return event, pan


def generate(rng, samples, settings, metadata=None):
    if settings.get('model', 'surface') == 'classic':
        return classic(rng, samples, settings)
    audio = np.zeros((samples, 2))
    rate = settings['rate']
    if rate <= 0:
        return audio
    # Thinning a Poisson process varies density without scheduled drop trains.
    maximum_rate = rate * 1.3
    time = rng.exponential(1 / maximum_rate)
    next_anchor = 0.0
    density = 1.0
    count = 0
    while time * SAMPLE_RATE < samples:
        if time >= next_anchor:
            density = rng.uniform(.7, 1.3)
            next_anchor = time + rng.uniform(3, 12)
        if rng.uniform() < density / 1.3:
            event, pan = source(rng, settings)
            modern = settings.get('model') in ('modern', 'experimental')
            spatialize = place if modern else add_event
            spatialize(audio, event, int(time*SAMPLE_RATE), pan)
            count += 1
        time += rng.exponential(1 / maximum_rate)
    if metadata is not None:
        metadata.append({'surface': settings['surface'], 'events': count})
    return audio
