"""Render review files and validate the actual decoded PCM, not just float arrays."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from rain import SAMPLE_RATE
from rain.engine import render
from rain.thunder import synthesize
from rain.mixer import finish


def save(path, audio, metadata):
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, audio, SAMPLE_RATE, subtype='PCM_24')
    info = sf.info(path)
    decoded, rate = sf.read(path)
    assert (rate, info.channels, info.subtype, info.frames) == (48000, 2, 'PCM_24', len(audio))
    assert np.isfinite(decoded).all() and np.max(np.abs(decoded)) < .81
    assert not np.array_equal(decoded[:, 0], decoded[:, 1])
    rms = float(np.sqrt(np.einsum('ij,ij->', decoded, decoded) / decoded.size))
    stats = dict(file=str(path.relative_to(ROOT)), frames=info.frames, duration=info.duration,
                 sample_rate=rate, channels=info.channels, subtype=info.subtype,
                 peak=float(np.max(np.abs(decoded))), rms=rms,
                 channel_correlation=float(np.corrcoef(decoded.T)[0, 1]))
    metadata['decoded_wav'] = stats
    path.with_suffix('.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
    return stats


def thunder_seed():
    # Pick a reproducible audition seed with a natural event early in a short clip.
    # Production scheduling remains exponentially distributed.
    for seed in range(10000):
        rng = np.random.default_rng(np.random.SeedSequence(seed).spawn(5)[2])
        if 8 < rng.exponential(140) < 15:
            return seed
    raise RuntimeError('Could not find audition seed')


def match_pair(before, after, first, second, report):
    a, _ = sf.read(before)
    b, _ = sf.read(after)
    if a.shape != b.shape:
        return
    rms_a = np.sqrt(np.einsum('ij,ij->', a, a) / a.size)
    rms_b = np.sqrt(np.einsum('ij,ij->', b, b) / b.size)
    target = min(rms_a, rms_b) * .95
    for source, audio, rms, path in ((before, a, rms_a, first), (after, b, rms_b, second)):
        gain = target / max(rms, 1e-12)
        metadata = {'source': str(source.relative_to(ROOT)), 'comparison_gain': float(gain),
                    'note': 'RMS matched for audition only; production does not normalize loudness.'}
        report.append(save(path, audio * gain, metadata))


def thunder_montage(out, mode, duration):
    rng = np.random.default_rng(456)
    audio = np.zeros((round(duration*SAMPLE_RATE), 2))
    events = []
    for time in (2, 16, 30):
        details = {'time': time}
        event = synthesize(rng, mode, details, model='legacy')
        count = min(len(event), len(audio)-time*SAMPLE_RATE)
        if count <= 0:
            continue
        pan = rng.uniform(-.3, .3)
        audio[time*SAMPLE_RATE:time*SAMPLE_RATE+count] += event[:count, None]*np.sqrt([(1-pan)/2, (1+pan)/2])
        events.append(details)
    return save(out/f'thunder_{mode}_variations.wav', finish(audio),
                {'seed': 456, 'events': events,
                 'note': 'Isolated audition montage; fixed starts are for comparison only.'})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--duration', type=float, default=45)
    args = parser.parse_args()
    if not np.isfinite(args.duration) or not 30 <= args.duration <= 60:
        parser.error('Use 30 to 60 seconds for these comparisons')
    out = ROOT / 'output' / 'comparisons' / 'v2'
    seed = thunder_seed()
    jobs = [
        ('01_gentle_rain', 'gentle-rain', 123, {}),
        ('02_rain_window', 'rain-window', 123, {}),
        ('03_cozy_bedroom', 'cozy-bedroom', seed, {'thunder_mode': 'none'}),
        ('04_forest_rain', 'forest-rain', 123, {}),
        ('05_car_rain', 'car-rain', 123, {}),
        ('06_wooden_cabin', 'wooden-cabin', 123, {}),
        ('07_cozy_bedroom_distant_thunder', 'cozy-bedroom', seed, {'thunder_mode': 'distant'}),
        ('08_forest_gentle', 'forest-rain', 123, {'intensity': 'gentle'}),
        ('09_forest_heavy', 'forest-rain', 123, {'intensity': 'heavy'}),
        ('10_gentle_rain_detailed', 'gentle-rain', 123, {'texture': 'detailed'}),
    ]
    report = []
    for name, preset, seed_value, overrides in jobs:
        print(f'Renderizando {name}; seed={seed_value}', flush=True)
        metadata = {}
        audio = render(preset, args.duration, seed_value, metadata=metadata,
                       synthesis='legacy', **overrides)
        if '07_' in name:
            assert metadata['thunder_events'], 'Thunder comparison must contain an event'
        report.append(save(out / f'{name}.wav', audio, metadata))
        del audio
    for mode in ('distant', 'moderate', 'storm'):
        print(f'Trovoes isolados: {mode}', flush=True)
        report.append(thunder_montage(out, mode, args.duration))
    reference = ROOT/'output'/'legacy'/'reference_v1'
    for name, old, new in (('window', reference/'window_45s_seed123.wav', out/'02_rain_window.wav'),
                           ('forest', reference/'forest_45s_seed123.wav', out/'04_forest_rain.wav'),
                           ('rain_texture', out/'01_gentle_rain.wav', out/'10_gentle_rain_detailed.wav'),
                           ('forest_intensity', out/'08_forest_gentle.wav', out/'09_forest_heavy.wav')):
        if old.exists():
            match_pair(old, new, out/'ab'/f'{name}_before.wav', out/'ab'/f'{name}_after.wav', report)
    (out/'validation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(f'Concluido: {len(report)} WAVs validados em {out}', flush=True)


if __name__ == '__main__':
    main()
