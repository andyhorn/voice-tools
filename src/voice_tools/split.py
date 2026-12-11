"""Split a recording of a line into one clip per word.

Detection, padding, fade and gain are ported unchanged from the old split-words.py.
"""

import wave
from pathlib import Path

import numpy as np

from voice_tools import VoiceToolsError
from voice_tools.tokens import SplitLine
from voice_tools.voice import same_location

FRAME_SECONDS = 0.01
VOICED_FRACTION_OF_PEAK = 0.06
VOICED_FLOOR = 1e-4
MIN_SEGMENT_SECONDS = 0.08
PAD_SECONDS = 0.05
FADE_SECONDS = 0.01


class SegmentMismatch(VoiceToolsError):
    """The recording's segment count differs from the line's token count."""

    def __init__(self, expected: int, segments: list[tuple[int, int]], sample_rate: int):
        self.timings = format_timings(segments, sample_rate)
        super().__init__(
            f"expected {expected} segments (2 markers and {expected - 2} words), "
            f"found {len(segments)}: {self.timings or 'none'}"
        )


def format_timings(segments: list[tuple[int, int]], sample_rate: int) -> str:
    """Render segments as `0.20-0.40s, ...`."""
    return ", ".join(f"{start / sample_rate:.2f}-{end / sample_rate:.2f}s" for start, end in segments)


def clip_paths(out_dir: Path, line: SplitLine) -> list[Path]:
    """The file each word of `line` is written to."""
    return [out_dir / f"{name}.wav" for name in line.clip_names]


def check_clip_targets(clips: list[Path], *, force: bool, inputs: list[Path], protect=None) -> None:
    """Refuse clips that resolve to an input or a protected location (even with `force`), or that exist (without it).

    `protect`, when given, is a predicate for paths that may never be written, such as files in a voice.
    """
    for clip in clips:
        for source in inputs:
            if same_location(clip, source):
                raise VoiceToolsError(f"clip {clip} would overwrite the recording {source}")
        if protect is not None and protect(clip):
            raise VoiceToolsError(f"clip {clip} would write into the voice being used")
    existing = [str(clip) for clip in clips if clip.exists()]
    if existing and not force:
        raise VoiceToolsError(f"clips already exist: {', '.join(existing)} (use -f to overwrite)")


def read_recording(path: Path) -> tuple[np.ndarray, int]:
    """Read a mono 16-bit WAV as float samples in [-1, 1] and its sample rate."""
    try:
        with wave.open(str(path), "rb") as recording:
            channels = recording.getnchannels()
            sample_width = recording.getsampwidth()
            if channels != 1 or sample_width != 2:
                raise VoiceToolsError(
                    f"{path} is {channels}-channel {8 * sample_width}-bit; split needs mono 16-bit"
                )
            sample_rate = recording.getframerate()
            data = recording.readframes(recording.getnframes())
    except (wave.Error, EOFError) as error:
        raise VoiceToolsError(f"{path} is not a readable WAV: {error}") from error
    except OSError as error:
        raise VoiceToolsError(f"cannot read recording {path}: {error.strerror}") from error
    audio = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32767
    return audio, sample_rate


def find_segments(audio: np.ndarray, sample_rate: int, min_gap: float) -> list[tuple[int, int]]:
    """Find voiced stretches separated by at least `min_gap` seconds of quiet, as sample ranges."""
    frame = int(sample_rate * FRAME_SECONDS)
    frames = len(audio) // frame if frame else 0
    if frames == 0:
        raise VoiceToolsError("the recording has no complete 10 ms frame")
    rms = np.sqrt((audio[: frames * frame].reshape(frames, frame) ** 2).mean(axis=1))
    voiced = rms > max(rms.max() * VOICED_FRACTION_OF_PEAK, VOICED_FLOOR)

    segments = []
    start = None
    silent = 0
    for index, is_voiced in enumerate(voiced):
        if is_voiced:
            if start is None:
                start = index
            silent = 0
        elif start is not None:
            silent += 1
            if silent * FRAME_SECONDS >= min_gap:
                segments.append((start * frame, (index - silent + 1) * frame))
                start, silent = None, 0
    if start is not None:
        segments.append((start * frame, frames * frame))
    return [(a, b) for a, b in segments if (b - a) / sample_rate > MIN_SEGMENT_SECONDS]


def _rms(samples: np.ndarray) -> float:
    return float(np.sqrt((samples**2).mean()))


def normalise(clips: list[np.ndarray]) -> list[np.ndarray]:
    """Scale each clip to the mean RMS of all of them; a clip with zero RMS is left as it is."""
    target = np.mean([_rms(clip) for clip in clips])
    return [clip * (target / level) if (level := _rms(clip)) > 0 else clip.copy() for clip in clips]


def _fade(clip: np.ndarray, sample_rate: int) -> np.ndarray:
    faded = clip.copy()
    fade = min(int(FADE_SECONDS * sample_rate), len(faded))
    if fade:
        faded[:fade] *= np.linspace(0, 1, fade)
        faded[-fade:] *= np.linspace(1, 0, fade)
    return faded


def _write_clip(path: Path, clip: np.ndarray, sample_rate: int) -> None:
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(sample_rate)
        out.writeframes((np.clip(clip, -1, 1) * 32767).astype(np.int16).tobytes())


def split_recording(recording: Path, line: SplitLine, out_dir: Path, min_gap: float) -> None:
    """Write one clip per word of `line` into `out_dir`, computing every clip before writing any.

    Raises SegmentMismatch if the recording's segments do not match the line's tokens.
    """
    audio, sample_rate = read_recording(recording)
    segments = find_segments(audio, sample_rate, min_gap)
    print(f"{len(segments)} segments: {format_timings(segments, sample_rate)}")
    if len(segments) != len(line.tokens):
        raise SegmentMismatch(len(line.tokens), segments, sample_rate)

    pad = int(PAD_SECONDS * sample_rate)
    padded = [audio[max(0, a - pad) : b + pad] for a, b in segments[1:-1]]
    clips = [_fade(clip, sample_rate) for clip in normalise(padded)]
    paths = clip_paths(out_dir, line)

    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        for path, clip in zip(paths, clips):
            _write_clip(path, clip, sample_rate)
            print(f"{path.name} {len(clip) / sample_rate:.2f}s")
    except OSError as error:
        raise VoiceToolsError(f"cannot write clips to {out_dir}: {error}") from error
