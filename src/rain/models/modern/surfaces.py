"""Approved v3 wet, damped impact timbres."""
import numpy as np
from ... import SAMPLE_RATE
from ...filters import lowpass, bandpass

ALIASES = {'window': 'glass', 'leaves': 'leaf'}

WET_BANDS = {
    'generic': ((500, 2200, .55, .005), (2200, 9500, .28, .008)),
    'glass': ((650, 2800, .65, .004), (2800, 11000, .32, .003)),
    'leaf': ((400, 2600, .55, .004), (2600, 8500, .35, .010)),
    'wood': ((110, 800, .75, .010), (800, 3600, .30, .006)),
    'car-roof': ((75, 550, .75, .021), (550, 1800, .40, .011), (1800, 5500, .15, .005)),
}

def impact(rng, surface, size, velocity, distance):
    """Approved wet contact: noisy body, short splash and occasional scatter.

    Broad bands approximate heavily damped panels rather than tuned musical modes.
    The project approved this timbre; the model is not physically calibrated.
    """
    surface = ALIASES.get(surface, surface)
    bands = WET_BANDS[surface]
    scale = size ** .3 * rng.uniform(.85, 1.15)
    duration = max(band[3] for band in bands) * scale * 7
    t = np.arange(max(2, int(duration * SAMPLE_RATE))) / SAMPLE_RATE
    excitation = rng.normal(size=len(t))
    event = np.zeros(len(t))
    attack = rng.uniform(.00025, .0008) / np.sqrt(velocity)
    for low, high, gain, decay in bands:
        # Impact position mostly changes which bands are excited, not their pitch.
        component = bandpass(excitation, low, high)
        component /= max(np.std(component), 1e-12)
        envelope = (1-np.exp(-t/attack)) * np.exp(-t/(decay*scale))
        event += component * envelope * gain * rng.uniform(.7, 1.2)
    if surface in ('glass', 'leaf', 'generic') and rng.uniform() < .65:
        onset = rng.uniform(.003, .013)
        age = np.maximum(t-onset, 0)
        scatter = bandpass(rng.normal(size=len(t)), 1600, 10000)
        event += scatter * (1-np.exp(-age/.001)) * np.exp(-age/.005) * .3
    event = lowpass(event, 14000 / (1 + 3 * distance))
    # A common excitation scale retains different surface energies; no peak matching.
    event *= .35 * size ** .4 * velocity ** .6 / (1 + 1.7 * distance)
    fade = min(240, len(event)//3)
    event[-fade:] *= np.linspace(1, 0, fade)
    return event
