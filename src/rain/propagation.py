"""Small procedural propagation approximations, without recorded responses."""
import numpy as np
from scipy import signal

from . import SAMPLE_RATE
from .filters import lowpass


def diffuse_tail(rng, audio, decay=.45, wet=.18):
    """Irregular dense reflections; no repeating delay feedback."""
    length = max(2, int(decay * 5 * SAMPLE_RATE))
    response = np.zeros(length)
    count = int(120 * decay + 30)
    arrivals = rng.uniform(.035, length / SAMPLE_RATE, count)
    indices = (arrivals * SAMPLE_RATE).astype(int)
    weights = rng.normal(size=count) * np.exp(-arrivals / decay)
    np.add.at(response, indices, weights)
    response /= max(np.sqrt(np.sum(response ** 2)), 1e-12)
    tail = signal.fftconvolve(lowpass(audio, 1800), response)[:len(audio)]
    return audio + tail * wet


def place(target, event, start, pan):
    """Coherent direct signal plus a sub-millisecond interchannel delay."""
    gains = np.sqrt([(1-pan)/2, (1+pan)/2])
    delay = round(abs(pan) * .00055 * SAMPLE_RATE)
    for channel, offset in enumerate((delay if pan > 0 else 0, delay if pan < 0 else 0)):
        position = start + offset
        count = min(len(event), len(target)-position)
        if count > 0:
            target[position:position+count, channel] += event[:count] * gains[channel]
