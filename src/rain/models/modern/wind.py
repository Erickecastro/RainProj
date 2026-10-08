"""Candidate modern wind: broadband turbulence and nonperiodic gusts."""
import numpy as np

from ...filters import bandpass, organic_envelope


def generate(rng, samples, gain, foliage=0):
    if gain == 0:
        return np.zeros((samples, 2))
    # One common field plus weak local turbulence avoids two unrelated wind sources.
    common = rng.normal(size=(samples, 1))
    local = rng.normal(size=(samples, 2))
    excitation = .75 * common + .35 * local
    swell = organic_envelope(rng, samples, seconds=24, depth=.65)[:, None]
    gust = organic_envelope(rng, samples, seconds=6, depth=.45)[:, None]
    air_motion = organic_envelope(rng, samples, seconds=11, depth=.55)[:, None]
    body = bandpass(excitation, 65, 550)
    air = bandpass(excitation, 450, 2800)
    body /= max(np.std(body), 1e-12)
    air /= max(np.std(air), 1e-12)
    audio = .14 * body * swell + .08 * air * swell * gust
    if foliage:
        rustle = bandpass(rng.normal(size=(samples, 2)), 1500, 7200)
        rustle /= max(np.std(rustle), 1e-12)
        audio += rustle * swell * gust * air_motion * foliage * .16
    return audio * gain
