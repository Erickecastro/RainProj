"""Approved v3 rain field."""
import numpy as np
from ... import SAMPLE_RATE
from ...filters import lowpass, highpass, organic_envelope

def micro_contact(rng, brightness):
    """Shared approved contact shape, independent of scheduling and envelopes."""
    size = np.clip(rng.lognormal(-.1, .55), .3, 2.2)
    decay = rng.uniform(.0015, .006) * np.sqrt(size)
    length = max(8, int(decay * 7 * SAMPLE_RATE))
    t = np.arange(length) / SAMPLE_RATE
    cutoff = (4800+4500*brightness) / size ** .2
    contact = highpass(lowpass(rng.normal(size=length), cutoff), 600/size)
    contact *= (1-np.exp(-t/.0004)) * np.exp(-t/decay)
    contact[-min(100, length//3):] *= np.linspace(1, 0, min(100, length//3))
    gain = rng.uniform(.14, .30) * size ** .45
    return contact, gain


def generate(rng, samples, settings):
    """Approved near impacts over a coherent, quieter distant rain field."""
    from ...propagation import place

    brightness = settings['brightness']
    common = highpass(lowpass(rng.normal(size=samples), 3200+3000*brightness), 130)
    diffuse = highpass(lowpass(rng.normal(size=(samples, 2)), 5000+3500*brightness), 200)
    envelope = organic_envelope(rng, samples, seconds=14, depth=settings['variation'])
    audio = (.22*common[:, None] + .20*diffuse) * envelope[:, None]
    # Much denser, quieter contacts, with size-dependent spectral shape.
    rate = settings.get('micro_rate', 100) * 4
    time = rng.exponential(1/rate)
    while time*SAMPLE_RATE < samples:
        contact, gain = micro_contact(rng, brightness)
        gain *= envelope[min(int(time*SAMPLE_RATE), samples-1)]
        place(audio, contact*gain, int(time*SAMPLE_RATE), rng.uniform(-.8, .8))
        time += rng.exponential(1/rate)
    return audio * settings['gain']
