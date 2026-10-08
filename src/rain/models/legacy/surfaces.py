"""V2 modal impact timbres."""
from dataclasses import dataclass
import numpy as np
from ... import SAMPLE_RATE
from ...filters import highpass, lowpass

@dataclass(frozen=True)
class Surface:
    modes: tuple[float, ...]
    decay: float
    brightness: float
    resonance: float
    attack: float

SURFACES = {
    'generic': Surface((740, 1610, 2950), .022, 8500, .12, .0015),
    'glass': Surface((1450, 3170, 5620), .045, 10500, .40, .0012),
    'leaf': Surface((480, 1350, 2840), .018, 7500, .08, .002),
    'wood': Surface((210, 490, 1030), .060, 3600, .38, .003),
    'car-roof': Surface((150, 360, 820, 1720), .085, 4600, .48, .0025),
}

ALIASES = {'window': 'glass', 'leaves': 'leaf'}

def impact(rng: np.random.Generator, surface: str, size: float,
           velocity: float, distance: float) -> np.ndarray:
    """Return a mono impact with short noise excitation and damped modes."""
    material = SURFACES[ALIASES.get(surface, surface)]
    decay = material.decay * size ** .45 * rng.uniform(.8, 1.3)
    t = np.arange(int(7 * decay * SAMPLE_RATE)) / SAMPLE_RATE
    attack = material.attack / np.sqrt(velocity)
    onset = 1 - np.exp(-t / attack)
    cutoff = min(18000, material.brightness * (.7 + .3 * velocity))
    excitation = highpass(lowpass(rng.normal(size=len(t)), cutoff), 70)
    # Excitation decays faster than the body: glass should not become a sine beep.
    event = excitation * onset * np.exp(-t / (decay * .35))
    tuning = rng.uniform(.82, 1.18) / size ** .25
    for index, frequency in enumerate(material.modes):
        mode = np.sin(2 * np.pi * frequency * tuning * rng.uniform(.97, 1.03) * t)
        event += (material.resonance / (index + 1)) * mode * onset * np.exp(-t / (decay / (1 + .3 * index)))
    # Distant impacts lose highs and level together, independent of material.
    event = lowpass(event, 12000 / (1 + 2.8 * distance))
    event *= size ** .35 * velocity ** .4 / (1 + 1.6 * distance)
    return event
