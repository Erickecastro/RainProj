"""Persistent DSP primitives. State advances only when samples are consumed."""
import numpy as np
from scipy import signal

from . import SAMPLE_RATE


class Filter:
    def __init__(self, cutoff, kind, channels=2):
        self.sos = signal.butter(4, cutoff, btype=kind, fs=SAMPLE_RATE, output='sos')
        self.zi = np.zeros((len(self.sos), 2, channels))

    def process(self, audio):
        result, self.zi = signal.sosfilt(self.sos, audio, axis=0, zi=self.zi)
        return result

    def stationary_std(self, variance=1.):
        """Fixed white-noise calibration, independent of render block duration."""
        impulse = np.zeros(2*SAMPLE_RATE)
        impulse[0] = 1.
        response = signal.sosfilt(self.sos, impulse)
        return float(np.sqrt(np.dot(response, response)*variance))


class Envelope:
    def __init__(self, rng, seconds, depth):
        self.rng, self.seconds, self.depth = rng, seconds, depth
        self.left = 0
        self.left_gain = float(rng.uniform(1-depth, 1+depth))
        self._advance()

    def _advance(self):
        self.right = self.left + max(1, round(self.rng.uniform(.55, 1.6)*self.seconds*SAMPLE_RATE))
        self.right_gain = float(self.rng.uniform(1-self.depth, 1+self.depth))

    def read(self, start, samples):
        """Read monotonically increasing absolute frames, keeping two anchors."""
        result = np.empty(samples)
        position, end = start, start+samples
        if start < self.left:
            raise ValueError('Envelope cannot rewind')
        while position < end:
            if position >= self.right:
                self.left, self.left_gain = self.right, self.right_gain
                self._advance()
                continue
            stop = min(end, self.right)
            fraction = (np.arange(position, stop)-self.left)/(self.right-self.left)
            fraction = fraction*fraction*(3-2*fraction)
            result[position-start:stop-start] = self.left_gain*(1-fraction)+self.right_gain*fraction
            position = stop
        return result


class Reflections:
    def __init__(self, settings):
        self.taps = [(round(seconds*SAMPLE_RATE), gain) for seconds, gain in settings.get('reflections', [])]
        self.history = np.zeros((max([delay for delay, _ in self.taps] or [0]), 2))

    def process(self, audio):
        if not self.taps:
            return audio
        length = len(self.history)
        combined = np.concatenate((self.history, audio))
        result = audio.copy()
        for delay, gain in self.taps:
            result += combined[length-delay:length-delay+len(audio), ::-1]*gain
        self.history = combined[-length:].copy()
        return result


class Acoustics:
    def __init__(self, settings, interior=False):
        self.filter = Filter(settings.get('interior_cutoff', 9000) if interior else settings['cutoff'], 'lowpass')
        self.gain = 1. if interior else settings['gain']
        self.reflections = Reflections(settings)

    def process(self, audio):
        return self.reflections.process(self.filter.process(audio)*self.gain)
