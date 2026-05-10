"""DSP utilities for local voice enhancement.

The processing chain intentionally uses only the Python standard library so the
application can run on a fresh desktop Python install. It is not a replacement
for cloud AI enhancement, but it gives podcast-style polish to clean voice WAVs.
"""

from __future__ import annotations

from array import array
from dataclasses import dataclass
import math
from pathlib import Path
import wave


SUPPORTED_SAMPLE_WIDTHS = {1, 2, 3, 4}


@dataclass(frozen=True)
class EnhancementSettings:
    """Configuration for the voice enhancement chain."""

    noise_reduction: float = 0.55
    compression: float = 0.55
    presence: float = 0.45
    de_esser: float = 0.35
    target_dbfs: float = -16.0


PRESETS: dict[str, EnhancementSettings] = {
    "leve": EnhancementSettings(
        noise_reduction=0.35,
        compression=0.35,
        presence=0.25,
        de_esser=0.2,
        target_dbfs=-18.0,
    ),
    "podcast": EnhancementSettings(),
    "forte": EnhancementSettings(
        noise_reduction=0.75,
        compression=0.75,
        presence=0.65,
        de_esser=0.55,
        target_dbfs=-15.0,
    ),
}


@dataclass(frozen=True)
class AudioData:
    """Floating-point audio data in interleaved channel order."""

    samples: list[float]
    sample_rate: int
    channels: int


def read_wav(path: str | Path) -> AudioData:
    """Read a PCM WAV file and return normalized float samples."""

    wav_path = Path(path)
    with wave.open(str(wav_path), "rb") as reader:
        channels = reader.getnchannels()
        sample_width = reader.getsampwidth()
        sample_rate = reader.getframerate()
        frames = reader.readframes(reader.getnframes())

    if channels < 1:
        raise ValueError("O arquivo WAV não possui canais de áudio válidos.")
    if sample_width not in SUPPORTED_SAMPLE_WIDTHS:
        raise ValueError(
            f"Largura de amostra não suportada: {sample_width} byte(s)."
        )

    return AudioData(
        samples=_bytes_to_floats(frames, sample_width),
        sample_rate=sample_rate,
        channels=channels,
    )


def write_wav(path: str | Path, audio: AudioData, sample_width: int = 2) -> None:
    """Write normalized float samples to a PCM WAV file."""

    if sample_width not in SUPPORTED_SAMPLE_WIDTHS:
        raise ValueError("sample_width deve ser 1, 2, 3 ou 4 bytes.")

    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    data = _floats_to_bytes(audio.samples, sample_width)
    with wave.open(str(out_path), "wb") as writer:
        writer.setnchannels(audio.channels)
        writer.setsampwidth(sample_width)
        writer.setframerate(audio.sample_rate)
        writer.writeframes(data)


def enhance_file(
    input_path: str | Path,
    output_path: str | Path,
    settings: EnhancementSettings | None = None,
) -> Path:
    """Enhance a WAV file and write the processed result."""

    audio = read_wav(input_path)
    enhanced = enhance_audio(audio, settings or PRESETS["podcast"])
    write_wav(output_path, enhanced)
    return Path(output_path)


def enhance_audio(audio: AudioData, settings: EnhancementSettings) -> AudioData:
    """Apply a podcast-oriented voice enhancement chain."""

    if not audio.samples:
        return audio

    samples = list(audio.samples)
    samples = _soft_noise_reduction(
        samples, audio.channels, audio.sample_rate, settings.noise_reduction
    )
    samples = _high_pass(samples, audio.channels, audio.sample_rate, cutoff_hz=80.0)
    samples = _compress(samples, settings.compression)
    samples = _de_ess(samples, audio.channels, audio.sample_rate, settings.de_esser)
    samples = _presence_boost(samples, audio.channels, audio.sample_rate, settings.presence)
    samples = _limiter(samples, ceiling=0.97)
    samples = _normalize_dbfs(samples, settings.target_dbfs)
    samples = _limiter(samples, ceiling=0.99)
    return AudioData(samples=samples, sample_rate=audio.sample_rate, channels=audio.channels)


def default_output_path(input_path: str | Path) -> Path:
    """Return a friendly output filename beside the source audio."""

    source = Path(input_path)
    return source.with_name(f"{source.stem}_aprimorado.wav")


def _bytes_to_floats(data: bytes, sample_width: int) -> list[float]:
    if sample_width == 1:
        return [(byte - 128) / 128.0 for byte in data]
    if sample_width == 2:
        ints = array("h")
        ints.frombytes(data)
        if _needs_byteswap():
            ints.byteswap()
        return [max(-1.0, value / 32768.0) for value in ints]

    samples: list[float] = []
    if sample_width == 3:
        max_int = float(1 << 23)
        for index in range(0, len(data), 3):
            raw = int.from_bytes(data[index : index + 3], "little", signed=False)
            if raw & 0x800000:
                raw -= 0x1000000
            samples.append(max(-1.0, raw / max_int))
        return samples

    ints32 = array("i")
    ints32.frombytes(data)
    if _needs_byteswap():
        ints32.byteswap()
    return [max(-1.0, value / 2147483648.0) for value in ints32]


def _floats_to_bytes(samples: list[float], sample_width: int) -> bytes:
    clipped = [max(-1.0, min(1.0, sample)) for sample in samples]
    if sample_width == 1:
        return bytes(int((sample + 1.0) * 127.5) for sample in clipped)
    if sample_width == 2:
        ints = array("h", [int(round(sample * 32767.0)) for sample in clipped])
        if _needs_byteswap():
            ints.byteswap()
        return ints.tobytes()
    if sample_width == 3:
        out = bytearray()
        for sample in clipped:
            value = int(round(sample * 8388607.0))
            out.extend(value.to_bytes(3, "little", signed=True))
        return bytes(out)

    ints32 = array("i", [int(round(sample * 2147483647.0)) for sample in clipped])
    if _needs_byteswap():
        ints32.byteswap()
    return ints32.tobytes()


def _needs_byteswap() -> bool:
    return array("h", [1]).tobytes() != b"\x01\x00"


def _soft_noise_reduction(
    samples: list[float], channels: int, sample_rate: int, amount: float
) -> list[float]:
    amount = _clamp01(amount)
    if amount <= 0:
        return samples

    frame_count = len(samples) // channels
    window = max(1, int(sample_rate * 0.02))
    rms_values = []
    for start in range(0, frame_count, window):
        end = min(frame_count, start + window)
        rms_values.append(_window_rms(samples, channels, start, end))

    if not rms_values:
        return samples

    ordered = sorted(rms_values)
    floor_index = max(0, min(len(ordered) - 1, int(len(ordered) * 0.2)))
    noise_floor = ordered[floor_index]
    threshold = noise_floor * (1.8 + amount * 2.2) + 0.002
    attenuation = 1.0 - (0.65 * amount)

    output = samples[:]
    envelope = 1.0
    attack = 0.25
    release = 0.015
    for frame in range(frame_count):
        mono = 0.0
        for channel in range(channels):
            mono += abs(samples[frame * channels + channel])
        mono /= channels
        target = attenuation if mono < threshold else 1.0
        speed = attack if target < envelope else release
        envelope = envelope + (target - envelope) * speed
        for channel in range(channels):
            output[frame * channels + channel] *= envelope
    return output


def _window_rms(samples: list[float], channels: int, start: int, end: int) -> float:
    total = 0.0
    count = max(1, (end - start) * channels)
    for frame in range(start, end):
        for channel in range(channels):
            value = samples[frame * channels + channel]
            total += value * value
    return math.sqrt(total / count)


def _high_pass(
    samples: list[float], channels: int, sample_rate: int, cutoff_hz: float
) -> list[float]:
    rc = 1.0 / (2.0 * math.pi * cutoff_hz)
    dt = 1.0 / sample_rate
    alpha = rc / (rc + dt)
    output = samples[:]
    previous_input = [0.0] * channels
    previous_output = [0.0] * channels
    for index, sample in enumerate(samples):
        channel = index % channels
        filtered = alpha * (previous_output[channel] + sample - previous_input[channel])
        output[index] = filtered
        previous_input[channel] = sample
        previous_output[channel] = filtered
    return output


def _compress(samples: list[float], amount: float) -> list[float]:
    amount = _clamp01(amount)
    if amount <= 0:
        return samples

    threshold = 10 ** ((-24.0 + amount * 6.0) / 20.0)
    ratio = 2.0 + amount * 4.0
    makeup = 1.0 + amount * 0.8
    output = []
    for sample in samples:
        sign = -1.0 if sample < 0 else 1.0
        magnitude = abs(sample)
        if magnitude > threshold:
            compressed = threshold + (magnitude - threshold) / ratio
        else:
            compressed = magnitude
        output.append(sign * compressed * makeup)
    return output


def _de_ess(
    samples: list[float], channels: int, sample_rate: int, amount: float
) -> list[float]:
    amount = _clamp01(amount)
    if amount <= 0:
        return samples

    high = _high_pass(samples, channels, sample_rate, cutoff_hz=4500.0)
    output = samples[:]
    threshold = 0.04 - amount * 0.015
    reduction = 0.25 + amount * 0.45
    for index, sample in enumerate(samples):
        sibilance = abs(high[index])
        if sibilance > threshold:
            output[index] = sample - high[index] * reduction
    return output


def _presence_boost(
    samples: list[float], channels: int, sample_rate: int, amount: float
) -> list[float]:
    amount = _clamp01(amount)
    if amount <= 0:
        return samples

    low_cut = _high_pass(samples, channels, sample_rate, cutoff_hz=1800.0)
    presence_band = _low_pass(low_cut, channels, sample_rate, cutoff_hz=4200.0)
    gain = 0.18 + amount * 0.35
    return [sample + band * gain for sample, band in zip(samples, presence_band)]


def _low_pass(
    samples: list[float], channels: int, sample_rate: int, cutoff_hz: float
) -> list[float]:
    rc = 1.0 / (2.0 * math.pi * cutoff_hz)
    dt = 1.0 / sample_rate
    alpha = dt / (rc + dt)
    output = samples[:]
    previous = [0.0] * channels
    for index, sample in enumerate(samples):
        channel = index % channels
        previous[channel] = previous[channel] + alpha * (sample - previous[channel])
        output[index] = previous[channel]
    return output


def _limiter(samples: list[float], ceiling: float) -> list[float]:
    peak = max(abs(sample) for sample in samples) or 1.0
    if peak <= ceiling:
        return samples
    gain = ceiling / peak
    return [sample * gain for sample in samples]


def _normalize_dbfs(samples: list[float], target_dbfs: float) -> list[float]:
    rms = math.sqrt(sum(sample * sample for sample in samples) / max(1, len(samples)))
    if rms <= 0.000001:
        return samples
    target = 10 ** (target_dbfs / 20.0)
    gain = min(12.0, target / rms)
    return [sample * gain for sample in samples]


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))
