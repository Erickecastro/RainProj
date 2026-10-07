from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal


SAMPLE_RATE = 48_000
DURATION = 60
SEED = 42


def normalize(audio: np.ndarray, peak: float = 0.85) -> np.ndarray:
    maximum = np.max(np.abs(audio))

    if maximum == 0:
        return audio

    return audio / maximum * peak


def lowpass(audio: np.ndarray, cutoff: float) -> np.ndarray:
    sos = signal.butter(
        4,
        cutoff,
        btype="lowpass",
        fs=SAMPLE_RATE,
        output="sos",
    )

    return signal.sosfilt(sos, audio)


def highpass(audio: np.ndarray, cutoff: float) -> np.ndarray:
    sos = signal.butter(
        4,
        cutoff,
        btype="highpass",
        fs=SAMPLE_RATE,
        output="sos",
    )

    return signal.sosfilt(sos, audio)


def create_intensity_envelope(
    rng: np.random.Generator,
    samples: int,
) -> np.ndarray:

    control_rate = 2
    control_points = int(DURATION * control_rate) + 2

    values = rng.uniform(0.70, 1.0, control_points)

    x_control = np.linspace(0, samples - 1, control_points)
    x_audio = np.arange(samples)

    envelope = np.interp(x_audio, x_control, values)

    envelope = lowpass(envelope, 0.35)

    return envelope


def create_rain_channel(
    rng: np.random.Generator,
    samples: int,
) -> np.ndarray:

    # Corpo principal da chuva
    base_noise = rng.normal(0, 1, samples)

    base = lowpass(base_noise, 8_000)
    base = highpass(base, 180)

    # Detalhes mais agudos
    detail_noise = rng.normal(0, 1, samples)

    detail = highpass(detail_noise, 4_000)
    detail = lowpass(detail, 14_000)

    # Chuva distante
    distant_noise = rng.normal(0, 1, samples)

    distant = lowpass(distant_noise, 2_500)
    distant = highpass(distant, 80)

    # Mixagem
    rain = (
        base * 0.62
        + detail * 0.18
        + distant * 0.20
    )

    envelope = create_intensity_envelope(rng, samples)

    rain *= envelope

    return rain


def generate_rain() -> np.ndarray:

    samples = SAMPLE_RATE * DURATION

    left_rng = np.random.default_rng(SEED)
    right_rng = np.random.default_rng(SEED + 1)

    print("Gerando canal esquerdo...")
    left = create_rain_channel(left_rng, samples)

    print("Gerando canal direito...")
    right = create_rain_channel(right_rng, samples)

    # Faz os dois canais compartilharem parte do sinal,
    # evitando um estéreo artificial demais.
    center = (left + right) * 0.5

    left = left * 0.75 + center * 0.25
    right = right * 0.75 + center * 0.25

    stereo = np.column_stack((left, right))

    return normalize(stereo)


def main():

    print()
    print("========================================")
    print(" RAIN GENERATOR")
    print("========================================")
    print(f"Duracao:     {DURATION} segundos")
    print(f"Sample rate: {SAMPLE_RATE} Hz")
    print("Formato:     WAV 24-bit")
    print("Canais:      Stereo")
    print()

    audio = generate_rain()

    project_root = Path(__file__).resolve().parent
    output_directory = project_root / "output" / "legacy" / "baseline"

    output_directory.mkdir(parents=True, exist_ok=True)

    output_file = output_directory / "rain_test_60s.wav"

    print("Salvando arquivo...")

    sf.write(
        output_file,
        audio,
        SAMPLE_RATE,
        subtype="PCM_24",
    )

    print()
    print("========================================")
    print(" CONCLUIDO")
    print("========================================")
    print(f"Arquivo: {output_file}")


if __name__ == "__main__":
    main()
