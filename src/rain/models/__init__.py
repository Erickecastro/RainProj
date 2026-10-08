"""Canonical synthesis families and aliases for existing commands."""
from .. import DEFAULT_SYNTHESIS

SYNTHESIS_MODELS = ('modern', 'legacy')
SYNTHESIS_ALIASES = {'experimental': 'modern', 'current': 'legacy'}
SYNTHESIS_VERSIONS = {'modern': 'v3', 'legacy': 'v2'}


def normalize_synthesis(value):
    canonical = SYNTHESIS_ALIASES.get(value, value)
    if canonical not in SYNTHESIS_MODELS:
        raise ValueError('Unknown synthesis model; use modern or legacy')
    return canonical
