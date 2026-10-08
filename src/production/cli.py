"""Preview-first, local MizuDrop audio production CLI."""
import argparse
import json
from pathlib import Path
import secrets

from production.package import create_package, load_package, render_package
from production.spec import CONTINUITY_MODES, VARIATIONS, Production, make_production, parse_duration
from rain.engine import PRESETS
from rain.paths import PRODUCTION_DIR
from rain.models import SYNTHESIS_MODELS
from rain.wind import PROFILES


def parser():
    cli = argparse.ArgumentParser(description='MizuDrop: reproducible local audio packages. Defaults to previews.')
    inputs = cli.add_mutually_exclusive_group()
    inputs.add_argument('--production', type=Path, help='Existing package directory or ID under --output-root')
    inputs.add_argument('--recipe', type=Path, help='Saved resolved recipe JSON; creation controls do not override it')
    cli.add_argument('--preset', choices=PRESETS, default='bedroom')
    cli.add_argument('--variation', '--variations', dest='variations', choices=tuple(VARIATIONS), nargs='+', default=['gentle'])
    cli.add_argument('--durations', nargs='+', default=['1h'], help='e.g. 1h 3h 8h 10h, 30s or 3m')
    cli.add_argument('--seed', type=int, help='Nonnegative root seed; generated and recorded if omitted')
    cli.add_argument('--preview-duration', default='180s', type=parse_duration)
    cli.add_argument('--segment-duration', default='20s', type=parse_duration)
    cli.add_argument('--crossfade', default='2s', type=parse_duration)
    cli.add_argument('--continuity', choices=CONTINUITY_MODES,
                     help='Defaults to continuous for modern, crossfade for legacy. Crossfade duration is unused in continuous mode.')
    cli.add_argument('--synthesis', choices=SYNTHESIS_MODELS, default='modern')
    cli.add_argument('--wind-profile', choices=PROFILES, default='modern')
    cli.add_argument('--output-root', type=Path, default=PRODUCTION_DIR)
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument('--preview', action='store_true', help='Generate only the audition preview (default)')
    modes.add_argument('--render', action='store_true', help='Render one longest master, with shorter edition cues')
    modes.add_argument('--plan', action='store_true', help='Create the package definition without rendering')
    cli.add_argument('--approve-preview', action='store_true', help='Confirm you listened to the saved preview before a multi-hour master')
    return cli


def main(argv=None):
    cli = parser()
    args = cli.parse_args(argv)
    if args.approve_preview and (not args.render or args.production is None):
        cli.error('--approve-preview requires --render --production <existing package>')
    try:
        if args.production:
            directory = args.production if args.production.is_dir() else args.output_root/args.production
            spec, _ = load_package(directory)
            packages = [(directory, spec)]
        elif args.recipe:
            spec = Production.from_dict(json.loads(args.recipe.read_text(encoding='utf-8')))
            directory, _ = create_package(spec, args.output_root)
            packages = [(directory, spec)]
        else:
            seed = args.seed if args.seed is not None else secrets.randbits(32)
            packages = []
            for variation in dict.fromkeys(args.variations):
                spec = make_production(args.preset, variation, seed, args.durations,
                                       args.preview_duration, args.segment_duration, args.crossfade,
                                       args.synthesis, args.wind_profile, args.continuity)
                directory, _ = create_package(spec, args.output_root)
                packages.append((directory, spec))
        for directory, spec in packages:
            print(f'Production: {directory}\nSeed: {spec.seed} | {spec.variation} | Master: {max(spec.durations):g}s')
            print(f'PCM24 master estimate: {spec.maximum_frames*6/1e9:.3f} GB; only one master per variation.')
            if not args.plan:
                path = render_package(directory, preview=not args.render,
                                      approve_preview=args.approve_preview, progress=print)
                print(f'Validated audio: {path}')
            print(f'Manifest: {directory / "manifest.json"}')
    except (ValueError, OSError, KeyError, TypeError) as error:
        cli.error(str(error))


if __name__ == '__main__':
    main()
