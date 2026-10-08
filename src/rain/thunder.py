"""Shared thunder scheduling; source models live in separate version folders."""
import numpy as np
from . import SAMPLE_RATE, DEFAULT_SYNTHESIS
from .filters import lowpass
from .events import THUNDER_MODES as MODES, add_event
from .propagation import place
from .models import normalize_synthesis
from .models.legacy.thunder import synthesize as legacy_event
from .models.modern.thunder import synthesize as channel_event


def synthesize(rng, mode, metadata=None, model=DEFAULT_SYNTHESIS):
    family = normalize_synthesis(model)
    source = channel_event if family == 'modern' else legacy_event
    return source(rng, mode, metadata)


def generate(rng, samples, mode, metadata=None, model=DEFAULT_SYNTHESIS):
    model = normalize_synthesis(model)
    audio = np.zeros((samples, 2))
    rate, _ = MODES[mode]
    if not rate:
        return audio
    time = rng.exponential(1/rate)
    while time*SAMPLE_RATE < samples:
        details = {'time': time, 'mode': mode}
        event = synthesize(rng, mode, details, model=model)
        pan = rng.uniform(-.3, .3)
        spatialize = place if model == 'modern' else add_event
        spatialize(audio, event, int(time*SAMPLE_RATE), pan)
        # A weak opposite reflection gives width without a second loud strike.
        reflection = lowpass(event, 450)
        add_event(audio, reflection*.12, int((time+rng.uniform(.12, .4))*SAMPLE_RATE), -pan)
        if metadata is not None:
            metadata.append(details)
        time += rng.exponential(1/rate)
    return audio
