"""Shared event mixing and thunder scheduling parameters."""
import numpy as np

THUNDER_MODES = {'none': (0, 0), 'distant': (1/140, .12), 'moderate': (1/80, .20), 'storm': (1/35, .28)}

def add_event(target, event, start, pan):
    length = min(len(event), len(target)-start)
    if length > 0:
        gains = np.sqrt([(1-pan)/2, (1+pan)/2])
        target[start:start+length] += event[:length, None]*gains
