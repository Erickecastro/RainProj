"""Approved v3 distributed-channel thunder."""
import numpy as np
from ... import SAMPLE_RATE
from ...filters import lowpass, highpass
from ...propagation import diffuse_tail
from ...events import THUNDER_MODES as MODES

def synthesize(rng, mode, metadata=None):
    """Approved extended source with distance-dependent arrivals and spectrum.

    This is a coarse physics-inspired approximation. It is not a numerical solution
    of lightning shock propagation. Its timbre was approved for this project.
    """
    if mode not in MODES or mode == 'none':
        raise ValueError('Synthesis requires a thunder mode other than none')
    distance_range = {'distant': (3000, 6500), 'moderate': (1000, 2600), 'storm': (500, 1800)}
    distance = rng.uniform(*distance_range[mode])
    segments = int(rng.integers(160, 260))
    z = np.linspace(100, rng.uniform(4500, 7500), segments)
    x = distance + np.cumsum(rng.normal(0, 45, segments))
    y = np.cumsum(rng.normal(0, 65, segments))
    ranges = np.sqrt(x*x + y*y + z*z)
    arrivals = (ranges-ranges.min()) / 343
    duration = float(np.max(arrivals) + 5)
    event = np.zeros(int(duration*SAMPLE_RATE))
    # Correlated source strengths along the channel, with independent local roughness.
    energy = np.exp(np.interp(np.arange(segments), np.linspace(0, segments-1, 12), rng.normal(0, .4, 12)))
    for index, (arrival, path) in enumerate(zip(arrivals, ranges)):
        decay = rng.uniform(.055, .16) + path / 60000
        length = int(7 * decay * SAMPLE_RATE)
        t = np.arange(length) / SAMPLE_RATE
        width = rng.uniform(.0015, .005)
        u = (t-4*width) / width
        pressure = -u * np.exp(-u*u/2)
        # Local bursts add roughness; a single low-passed noise bed does not dominate.
        envelope = (1-np.exp(-t/.003)) * np.exp(-t/decay)
        roughness = rng.normal(size=length) * envelope
        cutoff = float(np.clip(3000 * np.exp(-path/4300), 250, 2600))
        grain = highpass(lowpass(.5*pressure + .22*roughness, cutoff), 28)
        grain *= energy[index] * rng.lognormal(-.1, .35) * (ranges.min()/path) ** 1.25
        start = int(arrival*SAMPLE_RATE)
        count = min(length, len(event)-start)
        event[start:start+count] += grain[:count]
    event = diffuse_tail(rng, event, decay=rng.uniform(.45, .8), wet=.24)
    # Later arrivals already lose highs with distance; darken the final reflected body.
    dark = lowpass(event, 180)
    time = np.arange(len(event)) / SAMPLE_RATE
    blend = np.minimum(1, time/max(duration-3, 1)) * .55
    event = event*(1-blend) + dark*blend
    attack = .22 if mode == 'distant' else .018
    event *= np.minimum(1, time/attack) ** 2
    event *= np.minimum(1, (duration-time)/2) ** 2
    peak = np.max(np.abs(event))
    if peak:
        event *= MODES[mode][1] * rng.uniform(.65, .95) / peak
    if metadata is not None:
        metadata.update(style='distributed-channel', duration=duration, segments=segments,
                        nearest_distance_m=float(ranges.min()),
                        farthest_distance_m=float(ranges.max()),
                        arrival_span_s=float(np.max(arrivals)), model='modern')
    return event
