"""Bounded-memory composition above the existing procedural engine.

Modern rain/wind/acoustics/events have lifetime states. The original crossfade
path remains selectable. Thunder and slow weather use a global sample timeline.
"""
import math

import numpy as np
import soundfile as sf

from rain import SAMPLE_RATE
from rain import engine, environments, thunder
from rain.continuous import Scene
from rain.events import add_event
from rain.filters import lowpass
from rain.propagation import place
from .quality import audio_format
from .spec import derive_seed


def make_timeline(spec):
    weather_seed = derive_seed(spec.production_seed, 'weather')
    weather_rng = np.random.default_rng(weather_seed)
    anchors = [{'frame': 0, 'gain': float(weather_rng.uniform(.9, 1.1))}]
    while anchors[-1]['frame'] < spec.maximum_frames:
        anchors.append({'frame': anchors[-1]['frame'] + round(weather_rng.uniform(45, 180)*SAMPLE_RATE),
                        'gain': float(weather_rng.uniform(.9, 1.1))})
    timing_seed = derive_seed(spec.production_seed, 'thunder-timing')
    timing_rng = np.random.default_rng(timing_seed)
    mode = spec.settings['thunder']
    rate, _ = thunder.MODES[mode]
    events = []
    if rate:
        seconds = float(timing_rng.exponential(1/rate))
        while round(seconds*SAMPLE_RATE) < spec.maximum_frames:
            events.append({'frame': round(seconds*SAMPLE_RATE), 'time_seconds': seconds,
                           'seed': derive_seed(spec.production_seed, 'thunder-event', len(events)),
                           'mode': mode})
            seconds += float(timing_rng.exponential(1/rate))
    return dict(weather_seed=weather_seed, weather_anchors=anchors,
                thunder_timing_seed=timing_seed, thunder_events=events, segments=[])


def thunder_source(spec, event):
    rng = np.random.default_rng(event['seed'])
    details = {}
    source = thunder.synthesize(rng, event['mode'], details, model=spec.synthesis)
    pan = float(rng.uniform(-.3, .3))
    delay = round(rng.uniform(.12, .4)*SAMPLE_RATE)
    # Include reflection and spatial-delay tails before applying room acoustics.
    room_tail = max([round(t*SAMPLE_RATE) for t, _ in spec.settings['environment'].get('reflections', [])] or [0])
    audio = np.zeros((len(source)+delay+room_tail+64, 2))
    spatialize = place if spec.synthesis == 'modern' else add_event
    spatialize(audio, source, 0, pan)
    add_event(audio, lowpass(source, 450)*.12, delay, -pan)
    event.update(details=details, pan=pan, reflection_delay_frames=delay, source_frames=len(audio))
    return environments.apply(audio, spec.settings['environment'])


def write_stream(path, spec, frames, timeline=None, progress=None):
    """Write PCM24 with recorded random streams; previews share the master prefix.

    A preview has its own end fade. Its preceding samples match the master.
    Only a segment, filter/delay states and audible event tails are kept in RAM.
    """
    spec.validate()
    if not 1 <= frames <= spec.maximum_frames:
        raise ValueError('Render duration exceeds the production master')
    timeline = make_timeline(spec) if timeline is None else timeline
    notify = progress or (lambda message: None)
    segment = round(spec.segment_seconds*SAMPLE_RATE)
    continuous = spec.continuity == 'continuous'
    scene_seed = derive_seed(spec.production_seed, 'continuous-scene')
    scene = Scene(spec.settings, scene_seed, spec.wind_profile) if continuous else None
    overlap = 0 if continuous else round(spec.crossfade_seconds*SAMPLE_RATE)
    if not continuous and overlap < 1:
        raise ValueError('Crossfade must contain at least one sample')
    source_frames = min(segment+overlap, spec.maximum_frames)
    if continuous:
        timeline.update(continuous_scene_seed=scene_seed, component_seeds=scene.seeds)
    # Equal-power blend keeps unrelated rain beds from dipping at transitions.
    if not continuous:
        phase = np.linspace(0, math.pi/2, overlap)[:, None]
        old_weight, new_weight = np.cos(phase), np.sin(phase)
    anchors = timeline['weather_anchors']
    weather_frames = [a['frame'] for a in anchors]
    weather_gains = [a['gain'] for a in anchors]
    events = timeline['thunder_events']
    cursor, active, previous = 0, [], None
    fade = min(round(.5*SAMPLE_RATE), frames//2)
    limited_samples = 0
    timeline['segments'] = []
    with sf.SoundFile(path, 'w', samplerate=SAMPLE_RATE, channels=2,
                      subtype='PCM_24', format=audio_format(frames)) as stream:
        for index, start in enumerate(range(0, frames, segment)):
            notify(f'Segmento {index+1}/{math.ceil(frames/segment)} ({start/SAMPLE_RATE:.1f}s)')
            count = min(segment, frames-start)
            if continuous:
                audio = scene.read(count)
                timeline['segments'].append({'index': index, 'start_frame': start, 'written_frames': count,
                                             'state_frame_start': start, 'state_frame_end': scene.position})
            else:
                seed = derive_seed(spec.production_seed, 'rain-segment', index)
                source = engine.render(spec.preset, source_frames/SAMPLE_RATE, seed,
                                       thunder_mode='none', synthesis=spec.synthesis,
                                       wind_profile=spec.wind_profile, preset_settings=spec.settings,
                                       apply_fades=False)
                audio = source[:count].copy()
                if previous is not None:
                    blend = min(overlap, count)
                    audio[:blend] = previous[:blend]*old_weight[:blend] + source[:blend]*new_weight[:blend]
                previous = source[segment:segment+overlap].copy()
                timeline['segments'].append({'index': index, 'start_frame': start, 'seed': seed,
                                             'source_frames': source_frames, 'written_frames': count})
            for offset in range(0, count, SAMPLE_RATE):
                block = audio[offset:offset+SAMPLE_RATE].copy()
                position = start+offset
                end = position+len(block)
                while cursor < len(events) and events[cursor]['frame'] < end:
                    event = events[cursor]
                    active.append((event['frame'], thunder_source(spec, event)))
                    cursor += 1
                for arrival, sound in active:
                    left, right = max(position, arrival), min(end, arrival+len(sound))
                    if right > left:
                        block[left-position:right-position] += sound[left-arrival:right-arrival]
                active = [(arrival, sound) for arrival, sound in active if arrival+len(sound) > end]
                indices = np.arange(position, end)
                block *= np.interp(indices, weather_frames, weather_gains)[:, None]*.7
                if not np.isfinite(block).all():
                    raise ValueError('Nonfinite samples before WAV encoding')
                magnitude = np.abs(block)
                affected = magnitude > .65
                limited_samples += int(np.count_nonzero(affected))
                block[affected] = np.sign(block[affected])*(.65+.15*np.tanh((magnitude[affected]-.65)/.15))
                if fade:
                    envelope = np.minimum(1., np.minimum(indices/fade, (frames-1-indices)/fade))
                    block *= envelope[:, None]
                stream.write(block)
    if continuous:
        timeline['scene'] = scene.metadata()
    timeline.update(rendered_frames=frames, segment_frames=segment, crossfade_frames=overlap,
                    continuity_mode=spec.continuity,
                    master_gain=.7, fade_frames=fade, limited_samples=limited_samples,
                    peak_safeguard={'threshold': .65, 'ceiling': .8, 'type': 'soft attenuation above threshold'},
                    continuity=('persistent rain/wind/filter/envelope/impact/reflection states; no segment crossfades'
                                if continuous else 'global thunder/weather timeline; rain/filter states bridged by equal-power crossfades'))
    return timeline
