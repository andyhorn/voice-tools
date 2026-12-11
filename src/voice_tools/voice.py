"""The on-disk layout of a voice, and the path checks that protect it."""

import os
from pathlib import Path

from voice_tools import VoiceToolsError


def same_location(a: Path, b: Path) -> bool:
    """True if `a` and `b` name the same file: by identity when both exist, otherwise by resolved path.

    Identity matters because the filesystem may be case-insensitive.
    """
    if a.exists() and b.exists():
        return os.path.samefile(a, b)
    return a.resolve() == b.resolve()


class Voice:
    """A directory holding a reference clip (`audio.wav`, `transcript.txt`) and its voice description (`voice.txt`).

    A voice exists if and only if `audio.wav` exists.
    """

    def __init__(self, directory: Path):
        self.directory = directory

    @property
    def audio(self) -> Path:
        return self.directory / "audio.wav"

    @property
    def transcript(self) -> Path:
        return self.directory / "transcript.txt"

    @property
    def description(self) -> Path:
        return self.directory / "voice.txt"

    def exists(self) -> bool:
        return self.audio.exists()

    def contains(self, path: Path) -> bool:
        """True if `path` resolves to a file directly inside this voice's directory."""
        return same_location(path.parent, self.directory)

    def read_reference_text(self) -> str:
        """Return the stripped transcript, refusing if the reference clip is missing or empty."""
        if not self.audio.is_file() or self.audio.stat().st_size == 0:
            raise VoiceToolsError(f"{self.audio} is missing or empty")
        try:
            text = self.transcript.read_text().strip()
        except OSError as error:
            raise VoiceToolsError(f"cannot read {self.transcript}: {error.strerror}") from error
        if not text:
            raise VoiceToolsError(f"{self.transcript} is missing or empty")
        return text

    def save(self, generated_audio: Path, transcript: str, description: str) -> None:
        """Write the voice so a crash part-way leaves a directory that is not a voice.

        Any old audio goes first and the new audio is moved in last, because `audio.wav`
        is what makes the directory a voice.
        """
        try:
            self.directory.mkdir(exist_ok=True)
            self.audio.unlink(missing_ok=True)
            self.transcript.write_text(transcript + "\n")
            self.description.write_text(description + "\n")
            os.replace(generated_audio, self.audio)
        except OSError as error:
            raise VoiceToolsError(f"cannot write voice to {self.directory}: {error}") from error
