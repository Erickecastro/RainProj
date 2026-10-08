import numpy as np
from . import SAMPLE_RATE

def finish(audio, apply_fades=True):
    if not np.isfinite(audio).all():
        raise ValueError('Audio contains NaN or Inf')
    peak = np.max(np.abs(audio))
    if peak > .8:
        audio *= .8/peak
    fade = min(int(.5*SAMPLE_RATE), len(audio)//2) if apply_fades else 0
    if fade:
        ramp = np.linspace(0, 1, fade)
        audio[:fade] *= ramp[:, None]
        audio[-fade:] *= ramp[::-1, None]
    return audio
