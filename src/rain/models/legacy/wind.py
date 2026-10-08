import numpy as np
from ...filters import lowpass, highpass, organic_envelope

MODES = {'none': 0.0, 'light': .04, 'medium': .075, 'strong': .13}

def generate(rng, samples, gain, foliage=0):
    if gain == 0:
        return np.zeros((samples, 2))
    body = highpass(lowpass(rng.normal(size=(samples, 2)), 550), 65)
    air = highpass(lowpass(rng.normal(size=(samples, 2)), 2400), 450)
    movement = organic_envelope(rng, samples, seconds=17, depth=.65)[:, None]
    spectral = organic_envelope(rng, samples, seconds=7, depth=.45)[:, None]
    audio = body * movement + air * spectral * movement * .18
    if foliage:
        leaves = highpass(lowpass(rng.normal(size=(samples, 2)), 6500), 1700)
        audio += leaves * movement**2 * spectral * foliage
    audio = .60*audio+.40*audio.mean(axis=1, keepdims=True)
    return audio*gain
