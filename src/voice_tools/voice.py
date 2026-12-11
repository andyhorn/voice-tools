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
    def audio_path(self) -> Path:
        """The reference clip's audio."""
        return self.directory / "audio.wav"

    @property
    def transcript_path(self) -> Path:
        """The reference clip's exact transcript."""
        return self.directory / "transcript.txt"

    @property
    def description_path(self) -> Path:
        """The voice description the voice was designed from."""
        return self.directory / "voice.txt"

    def exists(self) -> bool:
        """True if the directory holds a voice, which is decided by `audio.wav` alone."""
        return self.audio_path.exists()

    def contains(self, path: Path) -> bool:
        """True if writing to `path` would write a file directly inside this voice's directory.

        `path` is resolved first so a symlink pointing into the voice is caught.
        """
        return same_location(path.resolve().parent, self.directory)

    def read_transcript(self) -> str:
        """Return the stripped transcript, refusing if the reference clip is missing or empty."""
        if not self.audio_path.is_file() or self.audio_path.stat().st_size == 0:
            raise VoiceToolsError(f"{self.audio_path} is missing or empty")
        try:
            text = self.transcript_path.read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            text = ""
        except (OSError, UnicodeDecodeError) as error:
            raise VoiceToolsError(f"cannot read {self.transcript_path}: {error}") from error
        if not text:
            raise VoiceToolsError(f"{self.transcript_path} is missing or empty")
        return text

    def save(self, generated_audio: Path, transcript: str, description: str) -> None:
        """Write the voice so a crash part-way leaves a directory that is not a voice.

        Any old audio goes first and the new audio is moved in last, because `audio.wav`
        is what makes the directory a voice.
        """
        try:
            self.directory.mkdir(exist_ok=True)
            self.audio_path.unlink(missing_ok=True)
            self.transcript_path.write_text(transcript + "\n", encoding="utf-8")
            self.description_path.write_text(description + "\n", encoding="utf-8")
            os.replace(generated_audio, self.audio_path)
        except OSError as error:
            raise VoiceToolsError(f"cannot write voice to {self.directory}: {error}") from error
