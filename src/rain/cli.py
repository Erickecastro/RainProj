import argparse
import json
from pathlib import Path
import secrets
import soundfile as sf
from rain import SAMPLE_RATE, DEFAULT_SYNTHESIS
from rain.paths import RENDER_DIR
from rain.engine import PRESETS, INTENSITIES, TEXTURES, SYNTHESIS_MODELS, render
from rain.thunder import MODES
from rain.wind import MODES as WIND_MODES, PROFILES as WIND_PROFILES
from rain.models import normalize_synthesis, SYNTHESIS_VERSIONS

def main():
    parser = argparse.ArgumentParser(description='Ambientes de chuva inteiramente procedurais.')
    parser.add_argument('--preset', choices=PRESETS, default='gentle-rain')
    parser.add_argument('--duration', type=float, default=60, help='Duracao em segundos')
    parser.add_argument('--intensity', choices=INTENSITIES)
    parser.add_argument('--thunder', choices=MODES)
    parser.add_argument('--wind', choices=WIND_MODES, help='Intensidade do vento; padrao do preset')
    parser.add_argument('--wind-profile', choices=WIND_PROFILES, default='legacy',
                        help='Perfil do vento; modern e o novo candidato; legacy preserva os renders anteriores')
    parser.add_argument('--texture', choices=TEXTURES, help='Textura da chuva continua; padrao do preset')
    parser.add_argument('--synthesis', type=normalize_synthesis, choices=SYNTHESIS_MODELS,
                        default=DEFAULT_SYNTHESIS,
                        help='modern: aprovado v3 (padrao); legacy: anterior v2. Aliases: experimental/current')
    parser.add_argument('--seed', type=int)
    parser.add_argument('--output', type=Path, help='Arquivo WAV de destino')
    args = parser.parse_args()
    seed = args.seed if args.seed is not None else secrets.randbits(32)
    modifiers = '_'.join(value for value in (args.intensity, args.thunder, args.wind, args.texture,
                                           args.synthesis,
                                           f'wind-{args.wind_profile}' if args.wind_profile != 'legacy' else None) if value)
    suffix = f'_{modifiers}' if modifiers else ''
    output = args.output or RENDER_DIR/args.synthesis/f'{args.preset}{suffix}_{args.duration:g}s_{seed}.wav'
    if output.suffix.lower() != '.wav':
        parser.error('--output deve terminar em .wav')
    print(f'RAIN GENERATOR\nPreset: {args.preset}\nModelo: {args.synthesis} ({SYNTHESIS_VERSIONS[args.synthesis]})\nDuracao: {args.duration:g} s\nSample rate: {SAMPLE_RATE} Hz\nSeed: {seed}')
    metadata = {}
    try:
        audio = render(args.preset, args.duration, seed, args.intensity, args.thunder,
                       args.wind, args.texture, metadata=metadata, progress=print, synthesis=args.synthesis,
                       wind_profile=args.wind_profile)
    except ValueError as error:
        parser.error(str(error))
    output.parent.mkdir(parents=True, exist_ok=True)
    sf.write(output, audio, SAMPLE_RATE, subtype='PCM_24', format='WAV')
    output.with_suffix('.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
    print(f"Trovoes: {len(metadata['thunder_events'])}; pico: {metadata['peak']:.3f}")
    print(f'Concluido: {output}')

if __name__ == '__main__':
    main()
