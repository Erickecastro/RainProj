import numpy as np
from scipy import signal
from . import SAMPLE_RATE

def filtered(audio, cutoff, kind):
    sos = signal.butter(4, cutoff, btype=kind, fs=SAMPLE_RATE, output="sos")
    return signal.sosfilt(sos, audio, axis=0)

def lowpass(audio, cutoff):
    return filtered(audio, cutoff, "lowpass")

def highpass(audio, cutoff):
    return filtered(audio, cutoff, "highpass")

def bandpass(audio, low, high):
    return filtered(audio, (low, high), "bandpass")

def slow_envelope(rng, samples, seconds=8, depth=.15):
    points = max(3, int(samples / SAMPLE_RATE / seconds) + 2)
    values = rng.uniform(1-depth, 1+depth, points)
    phase = np.linspace(0, points-1, samples)
    index = np.minimum(phase.astype(int), points-2)
    fraction = phase-index
    fraction = fraction*fraction*(3-2*fraction)
    return values[index]*(1-fraction)+values[index+1]*fraction

def organic_envelope(rng, samples, seconds=8, depth=.15):
    """Smooth random anchors at irregular times, bounded around unity."""
    times = [0.0]
    duration = samples / SAMPLE_RATE
    while times[-1] < duration:
        times.append(times[-1] + rng.uniform(.55, 1.6) * seconds)
    values = rng.uniform(1-depth, 1+depth, len(times))
    phase = np.arange(samples) / SAMPLE_RATE
    index = np.searchsorted(times, phase, side='right') - 1
    times = np.asarray(times)
    fraction = (phase-times[index]) / (times[index+1]-times[index])
    fraction = fraction*fraction*(3-2*fraction)
    return values[index]*(1-fraction)+values[index+1]*fraction
