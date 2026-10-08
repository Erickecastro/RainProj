import numpy as np
from . import SAMPLE_RATE
from .filters import lowpass, highpass, organic_envelope


def reflections(audio, settings):
    """Quiet early reflections, without a feedback loop or long ringing tail."""
    result = audio.copy()
    for seconds, gain in settings.get('reflections', []):
        delay = max(1, round(seconds * SAMPLE_RATE))
        if delay < len(audio):
            result[delay:] += audio[:-delay, ::-1] * gain
    return result

def apply(audio, settings):
    filtered = lowpass(audio, settings['cutoff'])*settings['gain']
    return reflections(filtered, settings) if settings.get('reflections') else filtered


def room(audio, settings):
    return reflections(lowpass(audio, settings.get('interior_cutoff', 9000)), settings)


def ambience(rng, samples, settings):
    gain = settings.get('room_tone', 0)
    if not gain:
        return np.zeros((samples, 2))
    noise = highpass(lowpass(rng.normal(size=(samples, 2)), 480), 90)
    noise = .25 * noise + .75 * noise.mean(axis=1, keepdims=True)
    return noise * organic_envelope(rng, samples, seconds=25, depth=.08)[:, None] * gain
