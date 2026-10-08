"""Explicit small listening pair: original crossfades versus persistent scene."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np
import soundfile as sf

from production.quality import validate_wav
from production.spec import make_production
from production.stream import write_stream
from rain import SAMPLE_RATE


def main():
    folder = ROOT/'output'/'comparisons'/'continuity_v1'
    folder.mkdir(parents=True, exist_ok=True)
    signals, timelines, recipes, qualities, staged = {}, {}, {}, {}, {}
    for mode in ('crossfade', 'continuous'):
        spec = make_production('forest', 'windy', 42, ['60s'], continuity=mode)
        partial = folder/f'{mode}.partial.wav'
        staged[mode] = partial
        timelines[mode] = write_stream(partial, spec, spec.maximum_frames, progress=print)
        recipes[mode] = spec.to_dict()
        qualities[mode] = validate_wav(partial, spec.maximum_frames)
        signals[mode], _ = sf.read(partial)
    gains = {mode: .025/max(qualities[mode]['rms'], 1e-12) for mode in signals}
    peak = max(qualities[mode]['peak']*gains[mode] for mode in signals)
    attenuation = min(1., .3/max(peak, 1e-12))
    report = {'seed': 42, 'preset': 'forest', 'variation': 'windy', 'duration_seconds': 60,
              'status': 'listening review of continuous production', 'files': {}}
    for mode, letter in (('crossfade', 'A'), ('continuous', 'B')):
        name = f'{letter}_{mode}_forest_60s.wav'
        final, partial = folder/name, staged[mode]
        gain = gains[mode]*attenuation
        sf.write(partial, signals[mode]*gain, SAMPLE_RATE, subtype='PCM_24')
        quality = validate_wav(partial, 60*SAMPLE_RATE)
        partial.replace(final)
        timeline_name = f'{mode}_timeline.json'
        (folder/timeline_name).write_text(json.dumps(timelines[mode], indent=2)+'\n', encoding='utf-8')
        report['files'][name] = dict(recipe=recipes[mode], fixed_audition_gain=gain,
                                     original_quality=qualities[mode], quality=quality, timeline=timeline_name)
        print(final)
    (folder/'validation.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    (folder/'LISTEN.md').write_text(
        '# Continuidade da chuva e do vento\n\n'
        '- [A — crossfade anterior](A_crossfade_forest_60s.wav)\n'
        '- [B — cena contínua](B_continuous_forest_60s.wav)\n\n'
        'Ambos: floresta/windy, seed principal 42, stereo 48 kHz/24 bits, 60 segundos. '
        'Os fluxos aleatórios são diferentes nos dois modos; os timbres de contato são compartilhados. '
        'Um ganho fixo aproxima o RMS para audição e não altera os masters.\n\n'
        'Ouça especialmente os trechos ao redor de 20 s e 40 s. No modo contínuo, filtros, envelopes, '
        'ruídos, microimpactos e reflexões seguem com os mesmos estados; não há troca de fonte por segmento. '
        'Essa avaliação não pressupõe que o caminho anterior tenha um defeito audível.\n', encoding='utf-8')


if __name__ == '__main__':
    main()
