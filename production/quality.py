import hashlib
from pathlib import Path

import numpy as np
import soundfile as sf

from rain import SAMPLE_RATE


def file_hash(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            result.update(block)
    return result.hexdigest()


def audio_format(frames):
    return 'RF64' if frames*6 + 4096 >= 2**32 else 'WAV'


def validate_wav(path, expected_frames):
    """Validate decoded PCM incrementally; memory does not grow with duration."""
    path = Path(path)
    info = sf.info(path)
    if (info.samplerate, info.channels, info.frames, info.subtype, info.format) != (
            SAMPLE_RATE, 2, expected_frames, 'PCM_24', audio_format(expected_frames)):
        raise ValueError(f'Unexpected WAV format/duration: {info}')
    peak, energy, count = 0., 0., 0
    with sf.SoundFile(path) as stream:
        for block in stream.blocks(blocksize=SAMPLE_RATE, dtype='float64', always_2d=True):
            if not np.isfinite(block).all():
                raise ValueError('NaN or Inf in decoded WAV')
            peak = max(peak, float(np.max(np.abs(block))))
            energy += float(np.einsum('ij,ij->', block, block))
            count += block.size
    if peak > .800001:
        raise ValueError(f'Headroom limit exceeded: peak {peak}')
    size = path.stat().st_size
    if size < expected_frames*6:
        raise ValueError('Truncated WAV payload')
    return dict(frames=info.frames, duration_seconds=info.frames/SAMPLE_RATE,
                sample_rate=info.samplerate, channels=info.channels, subtype=info.subtype,
                format=info.format, peak=peak, rms=float(np.sqrt(energy/max(count, 1))),
                size_bytes=size, sha256=file_hash(path), finite=True, clipping=False,
                measurement='sample peak and unweighted RMS, not true peak or LUFS')
