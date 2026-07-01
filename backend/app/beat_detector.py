import subprocess
from pathlib import Path

import imageio_ffmpeg
import librosa
import numpy as np


def extract_audio(video_path: Path, audio_path: Path) -> None:
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    command = [
        ffmpeg,
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "22050",
        str(audio_path),
    ]
    subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def detect_beats(audio_path: Path) -> tuple[float, list[float]]:
    y, sr = librosa.load(str(audio_path), sr=22050, mono=True)
    if y.size == 0:
        return 120.0, []

    tempo, beat_times = librosa.beat.beat_track(y=y, sr=sr, units="time", trim=False)
    tempo_value = float(np.asarray(tempo).reshape(-1)[0])
    beats = [float(time) for time in np.asarray(beat_times).reshape(-1)]
    return tempo_value, beats


def fallback_beats(duration: float, step: float = 0.5) -> list[float]:
    if duration <= 0:
        return [0.0]
    beat_count = max(1, int(duration / step))
    return [round(index * step, 3) for index in range(beat_count) if index * step < duration]

