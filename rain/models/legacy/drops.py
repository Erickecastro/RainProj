"""Original sparse drop generator for the gentle-rain baseline."""
import numpy as np
from ... import SAMPLE_RATE
from ...filters import lowpass
from ...events import add_event

SURFACES = {'generic': (1300, .025, .15), 'window': (2600, .04, .55), 'leaves': (900, .018, .08)}

def generate(rng, samples, settings):
    audio = np.zeros((samples, 2))
    rate = settings['rate']
    if rate <= 0:
        return audio
    frequency, decay, tone = SURFACES[settings['surface']]
    time = rng.exponential(1/rate)
    while time*SAMPLE_RATE < samples:
        distance = rng.uniform(.3, 1)
        duration = decay*rng.uniform(.6, 2)
        t = np.arange(int(duration*7*SAMPLE_RATE))/SAMPLE_RATE
        envelope = (1-np.exp(-t/.0015))*np.exp(-t/duration)
        event = lowpass(rng.normal(size=len(t)), 3500+7000*distance)*(1-tone)
        event += np.sin(2*np.pi*frequency*rng.uniform(.65, 1.5)*t)*tone
        event *= envelope*settings['gain']*rng.uniform(.3, 1)*distance
        add_event(audio, event, int(time*SAMPLE_RATE), rng.uniform(-.75, .75))
        time += rng.exponential(1/rate)
    return audio
