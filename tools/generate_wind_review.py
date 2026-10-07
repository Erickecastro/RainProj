"""Explicit small audition set for the candidate modern wind; no sample downloads."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np
import soundfile as sf

from rain import SAMPLE_RATE
from rain.engine import render
from rain.mixer import finish
from rain.wind import generate
from production.quality import validate_wav


def main():
    folder = ROOT/'output'/'comparisons'/'wind_v1'
    folder.mkdir(parents=True, exist_ok=True)
    duration, seed = 30, 42
    signals = {}
    for profile in ('legacy', 'modern'):
        signals[f'{profile}_wind_only'] = generate(np.random.default_rng(seed), duration*SAMPLE_RATE,
                                                  .13, .65, profile=profile)
        signals[f'{profile}_forest_wind'] = render('forest', duration, seed, thunder_mode='none',
                                                  wind_mode='strong', wind_profile=profile)
    report = {'seed': seed, 'duration_seconds': duration,
              'status': 'candidate modern wind awaiting listening review', 'files': {}}
    for kind in ('wind_only', 'forest_wind'):
        rms = {profile: float(np.sqrt(np.mean(signals[f'{profile}_{kind}']**2))) for profile in ('legacy', 'modern')}
        gain = {profile: .045/max(level, 1e-12) for profile, level in rms.items()}
        # A shared reduction preserves RMS matching when either side needs more headroom.
        peak = max(np.max(np.abs(signals[f'{profile}_{kind}']))*gain[profile] for profile in gain)
        attenuation = min(1., .3/max(peak, 1e-12))
        for profile in gain:
            name = f'{profile}_{kind}_30s.wav'
            path = folder/name
            sf.write(path, finish(signals[f'{profile}_{kind}']*gain[profile]*attenuation),
                     SAMPLE_RATE, subtype='PCM_24')
            report['files'][name] = dict(profile=profile, fixed_audition_gain=gain[profile]*attenuation,
                                         quality=validate_wav(path, duration*SAMPLE_RATE))
            print(path)
    (folder/'validation.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    (folder/'LISTEN.md').write_text(
        '# Avaliação do vento moderno\n\n'
        'Candidato novo; a chuva, os contatos e os trovões v3 continuam aprovados.\n\n'
        '- `modern_wind_only_30s.wav`: vento e folhagem isolados.\n'
        '- `modern_forest_wind_30s.wav`: vento novo com chuva de floresta aprovada.\n'
        '- Os pares `legacy_*` usam o vento anterior, com RMS aproximado para comparação.\n\n'
        'O ganho fixo destes arquivos facilita a audição e não é usado nos masters. '
        'São sons procedurais; não são gravações de campo.\n', encoding='utf-8')


if __name__ == '__main__':
    main()
