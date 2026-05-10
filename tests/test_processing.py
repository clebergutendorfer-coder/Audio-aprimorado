from __future__ import annotations

import math
import wave

from audio_aprimorado.processing import (
    PRESETS,
    AudioData,
    default_output_path,
    enhance_audio,
    enhance_file,
)


def test_default_output_path_adds_suffix() -> None:
    assert default_output_path("voz.wav").name == "voz_aprimorado.wav"


def test_enhance_audio_preserves_shape_and_limits_peak() -> None:
    sample_rate = 16_000
    samples = [0.2 * math.sin(2 * math.pi * 220 * n / sample_rate) for n in range(sample_rate)]
    audio = AudioData(samples=samples, sample_rate=sample_rate, channels=1)

    enhanced = enhance_audio(audio, PRESETS["podcast"])

    assert enhanced.sample_rate == sample_rate
    assert enhanced.channels == 1
    assert len(enhanced.samples) == len(samples)
    assert max(abs(sample) for sample in enhanced.samples) <= 0.99


def test_enhance_file_writes_wav(tmp_path) -> None:
    input_path = tmp_path / "entrada.wav"
    output_path = tmp_path / "saida.wav"
    sample_rate = 8_000
    frames = bytearray()
    for n in range(sample_rate // 4):
        value = int(9000 * math.sin(2 * math.pi * 330 * n / sample_rate))
        frames.extend(value.to_bytes(2, "little", signed=True))

    with wave.open(str(input_path), "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(sample_rate)
        writer.writeframes(bytes(frames))

    enhance_file(input_path, output_path, PRESETS["leve"])

    with wave.open(str(output_path), "rb") as reader:
        assert reader.getnchannels() == 1
        assert reader.getframerate() == sample_rate
        assert reader.getnframes() > 0
