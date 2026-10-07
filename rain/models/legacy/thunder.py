"""V2 rolling noise-envelope thunder."""
import numpy as np
from ... import SAMPLE_RATE
from ...filters import lowpass, highpass, bandpass, organic_envelope
from ...events import THUNDER_MODES as MODES

def synthesize(rng, mode, metadata=None):
    if mode not in MODES or mode == 'none':
        raise ValueError('Synthesis requires a thunder mode other than none')
    distant = mode == 'distant'
    style = str(rng.choice(['rolling', 'layered', 'rumble']))
    duration = rng.uniform(10, 19) if distant else rng.uniform(7.5, 16)
    t = np.arange(int(duration*SAMPLE_RATE))/SAMPLE_RATE
    body_cutoff = rng.uniform(220, 380) if distant else rng.uniform(450, 900)
    rumble = highpass(lowpass(rng.normal(size=len(t)), body_cutoff), 35)
    definition_range = {'distant': (650, 1100), 'moderate': (1200, 2500), 'storm': (1800, 3800)}
    definition = bandpass(rng.normal(size=len(t)), 160, rng.uniform(*definition_range[mode]))
    rumble /= max(np.std(rumble), 1e-12)
    definition /= max(np.std(definition), 1e-12)
    envelope = np.zeros(len(t))
    articulation = np.zeros(len(t))
    pulse_ranges = {'rumble': (3, 6), 'rolling': (5, 9), 'layered': (6, 11)}
    pulse_count = int(rng.integers(*pulse_ranges[style]))
    clusters = rng.uniform(.2, duration * .35, 3) if style == 'layered' else None
    for index in range(pulse_count):
        if index == 0:
            onset = 0
        elif style == 'layered':
            onset = clusters[index % 3] + rng.uniform(0, .6)
        else:
            onset = rng.uniform(.3, duration * (.55 if style == 'rolling' else .35))
        age = np.maximum(t-onset, 0)
        attack_range = {'distant': (.35, .85), 'moderate': (.08, .20), 'storm': (.04, .12)}
        attack = rng.uniform(*attack_range[mode])
        if style == 'rumble':
            attack *= 1.5
            decay = rng.uniform(3, 5)
        else:
            decay = rng.uniform(1.8, 4.5) if style == 'rolling' else rng.uniform(1.2, 3.2)
        weight = rng.uniform(.4, 1)
        envelope += weight * (1-np.exp(-age/attack))*np.exp(-age/decay)
        articulation += weight * (1-np.exp(-age/(attack*.8)))*np.exp(-age/(decay*.25))
    detail_gain = rng.uniform(.08, .18) if distant else rng.uniform(.25, .5)
    if style == 'rumble':
        detail_gain *= .5
    event = rumble*envelope + definition*articulation*detail_gain
    event *= organic_envelope(rng, len(t), seconds=1.5, depth=.25)
    # Irregular, progressively darker reflections extend the rolling body.
    reflected = event.copy()
    for delay, gain in zip(rng.uniform(.17, 1.1, 4), [.20, .14, .09, .06]):
        offset = int(delay*SAMPLE_RATE)
        tail = lowpass(event, rng.uniform(180, 550))
        reflected[offset:] += tail[:-offset]*gain
    event = reflected
    peak = np.max(np.abs(event))
    if peak:
        event *= MODES[mode][1]*rng.uniform(.6, 1)/peak
    event *= np.minimum(1, (duration-t)/2) ** 2
    if metadata is not None:
        metadata.update(style=style, duration=duration, pulses=pulse_count, body_cutoff=body_cutoff)
    return event
