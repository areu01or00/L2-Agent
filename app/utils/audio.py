import base64
import struct
from typing import Optional


def decode_mulaw(data: bytes) -> bytes:
    """Decode mu-law encoded audio to PCM."""
    decoded = []
    for byte in data:
        sign = byte & 0x80
        exponent = (byte >> 4) & 0x07
        mantissa = byte & 0x0F
        sample = (mantissa << 3) + 0x84
        sample <<= exponent
        sample -= 0x84
        if sign:
            sample = -sample
        decoded.append(sample)
    return struct.pack(f"<{len(decoded)}h", *decoded)


def encode_mulaw(pcm_data: bytes) -> bytes:
    """Encode PCM audio to mu-law."""
    samples = struct.unpack(f"<{len(pcm_data)//2}h", pcm_data)
    encoded = []
    for sample in samples:
        sign = 0x80 if sample < 0 else 0
        if sample < 0:
            sample = -sample
        sample += 0x84
        if sample > 32767:
            sample = 32767
        exponent = 7
        for exp in range(7, -1, -1):
            if sample >= (1 << (exp + 3)):
                exponent = exp
                break
        mantissa = (sample >> (exponent + 3)) & 0x0F
        encoded.append(sign | (exponent << 4) | mantissa ^ 0xFF)
    return bytes(encoded)


def base64_to_audio(base64_audio: str) -> bytes:
    """Convert base64 encoded audio to bytes."""
    return base64.b64decode(base64_audio)


def audio_to_base64(audio_bytes: bytes) -> str:
    """Convert audio bytes to base64 string."""
    return base64.b64encode(audio_bytes).decode("utf-8")


def resample_audio(
    audio_data: bytes,
    from_rate: int,
    to_rate: int,
    channels: int = 1,
    sample_width: int = 2,
) -> Optional[bytes]:
    """Simple linear resampling of audio data."""
    if from_rate == to_rate:
        return audio_data

    samples = struct.unpack(f"<{len(audio_data)//sample_width}h", audio_data)
    ratio = to_rate / from_rate
    new_length = int(len(samples) * ratio)

    resampled = []
    for i in range(new_length):
        src_idx = i / ratio
        idx = int(src_idx)
        frac = src_idx - idx

        if idx + 1 < len(samples):
            sample = int(samples[idx] * (1 - frac) + samples[idx + 1] * frac)
        else:
            sample = samples[idx] if idx < len(samples) else 0
        resampled.append(sample)

    return struct.pack(f"<{len(resampled)}h", *resampled)
