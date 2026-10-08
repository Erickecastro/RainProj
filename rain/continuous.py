"""Persistent modern scene: changing read sizes never reseeds the sound.

Offline render() remains the approved reference. This new production path keeps
its source shapes and coefficients, with independent lifetime random streams.
"""
import copy

import numpy as np

from . import SAMPLE_RATE, drops
from .engine import validate_preset
from .events import add_event
from .models.modern.noise import micro_contact
from .propagation import place
from .state import Acoustics, Envelope, Filter


def spatial_source(event, pan, modern=True):
    audio = np.zeros((len(event)+32, 2))
    (place if modern else add_event)(audio, event, 0, pan)
    return audio


class Events:
    """A lifetime Poisson scheduler plus only the tails still to be heard."""
    def __init__(self, rng, rate, source):
        self.rng, self.rate, self.source = rng, rate, source
        self.time = float(rng.exponential(1/rate)) if rate else float('inf')
        self.position = 0
        self.tail = np.zeros((0, 2))
        self.count = 0

    def read(self, samples):
        start, end = self.position, self.position+samples
        audio = np.zeros((samples, 2))
        count = min(samples, len(self.tail))
        audio[:count] += self.tail[:count]
        self.tail = self.tail[count:].copy()
        while int(self.time*SAMPLE_RATE) < end:
            event = self.source(self.rng, self.time)
            if event is not None:
                offset = int(self.time*SAMPLE_RATE)-start
                count = min(len(event), samples-offset)
                audio[offset:offset+count] += event[:count]
                remainder = event[count:]
                if len(remainder) > len(self.tail):
                    self.tail = np.pad(self.tail, ((0, len(remainder)-len(self.tail)), (0, 0)))
                self.tail[:len(remainder)] += remainder
                self.count += 1
            self.time += float(self.rng.exponential(1/self.rate))
        self.position = end
        return audio


class Rain:
    def __init__(self, settings, rngs):
        self.settings = settings
        self.common_rng, self.diffuse_rng = rngs['rain.common'], rngs['rain.diffuse']
        brightness = settings['brightness']
        self.common_filters = [Filter(3200+3000*brightness, 'lowpass', 1), Filter(130, 'highpass', 1)]
        self.diffuse_filters = [Filter(5000+3500*brightness, 'lowpass'), Filter(200, 'highpass')]
        self.envelope = Envelope(rngs['rain.envelope'], 14, settings['variation'])
        self.events = Events(rngs['rain.events'], settings.get('micro_rate', 100)*4, self._contact)
        self.position = 0

    def _contact(self, rng, seconds):
        contact, gain = micro_contact(rng, self.settings['brightness'])
        gain *= self.current_envelope[int(seconds*SAMPLE_RATE)-self.position]
        return spatial_source(contact*gain, rng.uniform(-.8, .8))

    def read(self, samples):
        common = self.common_rng.normal(size=(samples, 1))
        diffuse = self.diffuse_rng.normal(size=(samples, 2))
        for filt in self.common_filters:
            common = filt.process(common)
        for filt in self.diffuse_filters:
            diffuse = filt.process(diffuse)
        self.current_envelope = self.envelope.read(self.position, samples)
        audio = (.22*common + .20*diffuse)*self.current_envelope[:, None]
        audio += self.events.read(samples)
        self.position += samples
        return audio*self.settings['gain']


class Wind:
    def __init__(self, rngs, gain, foliage, profile):
        self.rngs, self.gain, self.foliage, self.profile = rngs, gain, foliage, profile
        self.position = 0
        if profile == 'modern':
            self.body = Filter((65, 550), 'bandpass')
            self.air = Filter((450, 2800), 'bandpass')
            self.leaves = Filter((1500, 7200), 'bandpass')
            self.scales = [self.body.stationary_std(.75**2+.35**2),
                           self.air.stationary_std(.75**2+.35**2), self.leaves.stationary_std()]
        else:
            self.body = [Filter(550, 'lowpass'), Filter(65, 'highpass')]
            self.air = [Filter(2400, 'lowpass'), Filter(450, 'highpass')]
            self.leaves = [Filter(6500, 'lowpass'), Filter(1700, 'highpass')]
        self.swell = Envelope(rngs['wind.swell'], 24 if profile == 'modern' else 17, .65)
        self.gust = Envelope(rngs['wind.gust'], 6 if profile == 'modern' else 7, .45)
        self.motion = Envelope(rngs['wind.motion'], 11, .55)

    def read(self, samples):
        if not self.gain:
            self.position += samples
            return np.zeros((samples, 2))
        swell = self.swell.read(self.position, samples)[:, None]
        gust = self.gust.read(self.position, samples)[:, None]
        if self.profile == 'modern':
            common = self.rngs['wind.common'].normal(size=(samples, 1))
            excitation = .75*common+.35*self.rngs['wind.local'].normal(size=(samples, 2))
            body = self.body.process(excitation)/self.scales[0]
            air = self.air.process(excitation)/self.scales[1]
            audio = .14*body*swell+.08*air*swell*gust
            if self.foliage:
                rustle = self.leaves.process(self.rngs['wind.leaves'].normal(size=(samples, 2)))/self.scales[2]
                motion = self.motion.read(self.position, samples)[:, None]
                audio += rustle*swell*gust*motion*self.foliage*.16
        else:
            body = self.rngs['wind.common'].normal(size=(samples, 2))
            air = self.rngs['wind.local'].normal(size=(samples, 2))
            for filt in self.body:
                body = filt.process(body)
            for filt in self.air:
                air = filt.process(air)
            audio = body*swell+air*gust*swell*.18
            if self.foliage:
                leaves = self.rngs['wind.leaves'].normal(size=(samples, 2))
                for filt in self.leaves:
                    leaves = filt.process(leaves)
                audio += leaves*swell**2*gust*self.foliage
            audio = .60*audio+.40*audio.mean(axis=1, keepdims=True)
        self.position += samples
        return audio*self.gain


class Drops:
    def __init__(self, settings, rng):
        self.settings = settings
        self.next_anchor, self.density = 0., 1.
        self.events = Events(rng, settings['rate']*1.3, self._source)

    def _source(self, rng, seconds):
        if seconds >= self.next_anchor:
            self.density = rng.uniform(.7, 1.3)
            self.next_anchor = seconds+rng.uniform(3, 12)
        if rng.uniform() >= self.density/1.3:
            return None
        event, pan = drops.source(rng, self.settings)
        return spatial_source(event, pan, self.settings.get('model') in ('modern', 'experimental'))

    def read(self, samples):
        return self.events.read(samples)


class Scene:
    """Continuous rain/wind scene. Production adds global thunder separately."""
    def __init__(self, settings, seed, wind_profile='modern'):
        validate_preset(settings)
        if settings['rain'].get('texture') != 'field':
            raise ValueError('Continuous rendering requires the modern field rain texture; use crossfade for legacy textures')
        layers = settings['drops'] if isinstance(settings['drops'], list) else [settings['drops']]
        if any(layer.get('model') == 'classic' for layer in layers):
            raise ValueError('Continuous rendering requires surface impacts; use crossfade for classic drops')
        if wind_profile not in ('modern', 'legacy'):
            raise ValueError('Unknown wind profile')
        if not isinstance(seed, int) or isinstance(seed, bool) or seed < 0:
            raise ValueError('Seed must be a nonnegative integer')
        self.settings = copy.deepcopy(settings)
        names = ['rain.common', 'rain.diffuse', 'rain.envelope', 'rain.events',
                 'wind.common', 'wind.local', 'wind.leaves', 'wind.swell', 'wind.gust', 'wind.motion',
                 'room.noise', 'room.envelope']+[f'drops.{i}' for i in range(len(layers))]
        self.seeds = {name: int(child.generate_state(1, dtype=np.uint64)[0])
                      for name, child in zip(names, np.random.SeedSequence(seed).spawn(len(names)))}
        self.rngs = {name: np.random.default_rng(value) for name, value in self.seeds.items()}
        self.rain = Rain(self.settings['rain'], self.rngs)
        env = self.settings['environment']
        self.wind = Wind(self.rngs, self.settings['wind'], env.get('foliage', 0), wind_profile)
        self.exterior = Acoustics(env)
        self.drops = [Drops(copy.deepcopy(layer), self.rngs[f'drops.{i}']) for i, layer in enumerate(layers)]
        self.drop_acoustics = [Acoustics(env, interior=layer.get('acoustics') == 'room')
                               if layer.get('acoustics') in ('room', 'outside') else None for layer in layers]
        self.room_filters = [Filter(480, 'lowpass'), Filter(90, 'highpass')]
        self.room_envelope = Envelope(self.rngs['room.envelope'], 25, .08)
        self.position = 0

    def read(self, samples):
        if not isinstance(samples, int) or isinstance(samples, bool) or samples < 1:
            raise ValueError('Read size must be a positive integer number of frames')
        audio = self.exterior.process(self.rain.read(samples)+self.wind.read(samples))
        for layer, acoustics in zip(self.drops, self.drop_acoustics):
            impacts = layer.read(samples)
            audio += acoustics.process(impacts) if acoustics else impacts
        room_gain = self.settings['environment'].get('room_tone', 0)
        if room_gain:
            room = self.rngs['room.noise'].normal(size=(samples, 2))
            for filt in self.room_filters:
                room = filt.process(room)
            room = .25*room+.75*room.mean(axis=1, keepdims=True)
            audio += room*self.room_envelope.read(self.position, samples)[:, None]*room_gain
        self.position += samples
        return audio

    def metadata(self):
        return dict(component_seeds=self.seeds, frames_consumed=self.position,
                    micro_contacts=self.rain.events.count,
                    drop_events=[layer.events.count for layer in self.drops],
                    wind_calibration=('fixed filter impulse energy; no normalization by block'
                                      if self.wind.profile == 'modern' else 'legacy gains; persistent filters; no normalization by block'))
