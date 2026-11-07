from pathlib import Path
import wave
import sounddevice as sd


def record_narration(output_path: str, duration_seconds: float = 30, sample_rate: int = 44100, channels: int = 1):
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    print(f"Recording {duration_seconds} seconds...")
    recording = sd.rec(
        int(duration_seconds * sample_rate),
        samplerate=sample_rate,
        channels=channels,
        dtype="int16",
    )
    sd.wait()

    with wave.open(str(output), "wb") as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(recording.tobytes())

    return str(output)
