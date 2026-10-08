"""Original classic and v2 detailed rain. Kept for reproducibility."""
import numpy as np
from ... import SAMPLE_RATE
from ...filters import lowpass, highpass, slow_envelope, organic_envelope

def classic(rng, samples, settings):
    channels = []
    for _ in range(2):
        base = highpass(lowpass(rng.normal(size=samples), 5000+6000*settings['brightness']), 180)
        detail = lowpass(highpass(rng.normal(size=samples), 4000), 14000)
        distant = highpass(lowpass(rng.normal(size=samples), 2500), 80)
        audio = .62*base + .36*settings['brightness']*detail + .20*distant
        channels.append(audio*slow_envelope(rng, samples, depth=settings['variation']))
    audio = np.column_stack(channels)
    return (.75*audio+.25*audio.mean(axis=1, keepdims=True))*settings['gain']

def generate(rng, samples, settings):
    if settings.get('texture', 'classic') == 'classic':
        return classic(rng, samples, settings)
    brightness = settings['brightness']
    channels = []
    for _ in range(2):
        base = highpass(lowpass(rng.normal(size=samples), 4200 + 6000 * brightness), 220)
        distant = highpass(lowpass(rng.normal(size=samples), 2000), 100)
        detail = lowpass(highpass(rng.normal(size=samples), 2900), 12500)
        base *= organic_envelope(rng, samples, seconds=11, depth=settings['variation'])
        detail *= organic_envelope(rng, samples, seconds=3.5, depth=.20)
        channels.append(.52 * base + .24 * distant + .13 * brightness * detail)
    audio = np.column_stack(channels)
    audio = .72 * audio + .28 * audio.mean(axis=1, keepdims=True)
    # Many tiny non-tonal splashes break up the uniform noise bed.
    time = rng.exponential(1 / settings.get('micro_rate', 100))
    rate = settings.get('micro_rate', 100)
    while time * SAMPLE_RATE < samples:
        length = int(rng.uniform(.003, .016) * SAMPLE_RATE)
        t = np.arange(length) / SAMPLE_RATE
        burst = highpass(lowpass(rng.normal(size=length), rng.uniform(5000, 12000)), 1300)
        burst *= np.sin(np.pi * np.arange(length) / length) ** 2 * np.exp(-t / .008)
        start = int(time * SAMPLE_RATE)
        count = min(length, samples-start)
        pan = rng.uniform(-.65, .65)
        audio[start:start+count] += burst[:count, None] * np.sqrt([(1-pan)/2, (1+pan)/2]) * rng.uniform(.12, .30)
        time += rng.exponential(1 / rate)
    return audio * settings['gain']
