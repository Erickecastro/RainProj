"""Focused component A/B review. Original presets and review WAVs stay untouched."""
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from rain import SAMPLE_RATE
from rain.engine import render, load_preset
from rain import noise
from rain.surfaces import impact, diffuse_impact
from rain.thunder import synthesize
from rain.propagation import place
from rain.mixer import finish
from tools.generate_comparisons import save

DURATION = 30
SAMPLES = DURATION*SAMPLE_RATE


def matched_pair(out, name, before, after, before_metadata, after_metadata):
    before, after = finish(before), finish(after)
    rms = [np.sqrt(np.einsum('ij,ij->', audio, audio)/audio.size) for audio in (before, after)]
    # Sparse isolated contacts need an audible review level. This fixed gain is
    # for A/B exports only: no compressor, and both sides retain peak headroom.
    peak_limits = [.3 * level / max(np.max(np.abs(audio)), 1e-12)
                   for audio, level in zip((before, after), rms)]
    target = min(.015, *peak_limits)
    results = []
    for label, audio, level, metadata in zip(('A_legacy', 'B_modern'),
                                            (before, after), rms,
                                            (before_metadata, after_metadata)):
        gain = target / max(level, 1e-12)
        metadata.update(comparison_gain=float(gain), rms_target=float(target),
                        purpose='Isolated audition, fixed gain for comparable RMS and peak <= 0.3')
        family = 'legacy' if label == 'A_legacy' else 'modern'
        results.append(save(out/family/f'{name}_{label}.wav', audio*gain, metadata))
    return results


def contacts(surface, synth):
    # The same events are reused in A/B; synthesis RNG does not affect scheduling.
    schedule = np.random.default_rng(234)
    audio = np.zeros((SAMPLES, 2))
    time = schedule.exponential(1/6)
    events = []
    index = 0
    while time < DURATION-1:
        size = float(np.clip(schedule.lognormal(-.1, .45), .35, 2.4))
        speed, distance, pan = schedule.uniform(.7, 1.4), schedule.uniform(.1, .7), schedule.uniform(-.7, .7)
        rng = np.random.default_rng(np.random.SeedSequence([123, index]))
        event = synth(rng, surface, size, speed, distance)
        place(audio, event*.09, int(time*SAMPLE_RATE), pan)
        events.append(dict(time=time, size=size, speed=speed, distance=distance, pan=pan))
        index += 1
        time += schedule.exponential(1/6)
    return audio, dict(surface=surface, seed=123, event_schedule=events)


def thunder(mode, model):
    details = dict(seed=123, mode=mode, model=model, audition_start=2)
    event = synthesize(np.random.default_rng(123), mode, details, model=model)
    audio = np.zeros((SAMPLES, 2))
    place(audio, event, 2*SAMPLE_RATE, .2)
    return audio, details


def main():
    out = ROOT/'output'/'comparisons'/'v3'
    out.mkdir(parents=True, exist_ok=True)
    report = []
    settings = load_preset('window', synthesis='legacy')['rain']
    print('Chuva isolada...', flush=True)
    before = noise.generate(np.random.default_rng(123), SAMPLES, settings)
    settings['texture'] = 'field'
    after = noise.generate(np.random.default_rng(123), SAMPLES, settings)
    report += matched_pair(out, '01_rain', before, after,
                           {'texture': 'detailed', 'seed': 123}, {'texture': 'field', 'seed': 123})
    del before, after
    for number, surface in enumerate(('glass', 'car-roof', 'wood'), start=2):
        print('Contatos:', surface, flush=True)
        before, meta_a = contacts(surface, impact)
        after, meta_b = contacts(surface, diffuse_impact)
        report += matched_pair(out, f'{number:02d}_{surface}', before, after, meta_a, meta_b)
        del before, after
    for number, mode in enumerate(('distant', 'moderate'), start=5):
        print('Trovao:', mode, flush=True)
        before, meta_a = thunder(mode, 'legacy')
        after, meta_b = thunder(mode, 'modern')
        report += matched_pair(out, f'{number:02d}_thunder_{mode}', before, after, meta_a, meta_b)
        del before, after
    for number, preset in enumerate(('rain-window', 'car-rain', 'wooden-cabin'), start=7):
        print('Ambiente:', preset, flush=True)
        metadata = {}
        audio = render(preset, DURATION, 123, synthesis='modern', metadata=metadata)
        report.append(save(ROOT/'output'/'modern'/'samples'/f'{number:02d}_{preset}_modern.wav', audio, metadata))
        del audio
    (out/'validation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    (out/'LISTEN.md').write_text('''# Comparacoes do modelo aprovado v3

Todos os arquivos tem 30 segundos, stereo, 48 kHz e PCM 24-bit.

Ouvir primeiro os pares 05 e 06 (trovoes), depois 02/03/04 (vidro/teto/madeira)
e 01 (chuva isolada). legacy/A_legacy e a versao anterior; modern/B_modern e o modelo
aprovado pelo usuario, agora selecionado por padrao na CLI e na API.
Os pares recebem ganho fixo de audicao para aproximar o RMS, com picos ate 0,3.
Nao ha compressao e o ganho de audicao nao e usado no motor. Os contatos de superficie
usam exatamente o mesmo agendamento, tamanhos, velocidades, distancias e pans em A/B.
Os trovoes entram aos 2 s apenas para esta audicao; no motor ocorrem aleatoriamente.

07/08/09 ficam em output/modern/samples e usam o modelo aprovado em janela, carro e cabana.
O baseline original permanece disponivel com gentle-rain --synthesis legacy.
Os comparativos antigos ficam em output/comparisons/v2.

Esta avaliacao foi aprovada; estes arquivos permanecem como referencia sonora.
Medicoes de formato, RMS e pico nao provam realismo. As aproximacoes nao foram calibradas com medicoes
fisicas e nao sao uma simulacao completa de captacao por microfone.
''', encoding='utf-8')
    print(f'Concluido: {len(report)} arquivos validados em {out}', flush=True)


if __name__ == '__main__':
    main()
