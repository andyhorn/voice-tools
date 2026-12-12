"""Run mlx-audio's generator in a private scratch directory."""

import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from voice_tools import VoiceToolsError

EXECUTABLE = "mlx_audio.tts.generate"
DESIGN_MODEL = "mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-bf16"
SPEAK_MODEL = "mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16"


@contextmanager
def generated_audio(
    scratch_parent: Path,
    *,
    model: str,
    line: str,
    temperature: float,
    top_p: float,
    play: bool,
    options: dict[str, str],
) -> Iterator[Path]:
    """Generate `line` and yield the one WAV produced; the scratch directory is removed on exit.

    The scratch directory sits in `scratch_parent` so the caller's final move is a
    same-filesystem rename. Every value is passed as `--opt=VALUE` so a value starting
    with `-` is not parsed as a flag.
    """
    executable = shutil.which(EXECUTABLE)
    if executable is None:
        raise VoiceToolsError(f"{EXECUTABLE} is not on PATH (install mlx-audio with `uv tool install --python 3.12 mlx-audio`)")
    try:
        scratch = Path(tempfile.mkdtemp(prefix=".voice-tmp-", dir=scratch_parent)).resolve()
    except OSError as error:
        raise VoiceToolsError(f"cannot create a scratch directory in {scratch_parent}: {error.strerror}") from error
    try:
        argv = [
            executable,
            f"--model={model}",
            "--lang_code=English",
            "--join_audio",
            f"--output_path={scratch}",
            f"--temperature={temperature}",
            f"--top_p={top_p}",
            *(f"--{name}={value}" for name, value in options.items()),
            *(["--play"] if play else []),
            f"--text={line}",
        ]
        try:
            result = subprocess.run(argv)
        except OSError as error:
            raise VoiceToolsError(f"cannot run {executable}: {error}") from error
        if result.returncode != 0:
            raise VoiceToolsError(f"{EXECUTABLE} failed with exit status {result.returncode}")
        wavs = sorted(scratch.glob("*.wav"))
        if len(wavs) != 1:
            raise VoiceToolsError(f"{EXECUTABLE} produced {len(wavs)} WAV files, expected exactly 1")
        yield wavs[0]
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
