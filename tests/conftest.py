import json
import os
import subprocess
import sys
import textwrap
from dataclasses import dataclass, field
from pathlib import Path

import pytest

FAKE_SOURCE = textwrap.dedent(
    """\
    #!{python}
    import json, os, shutil, sys
    from pathlib import Path

    args = sys.argv[1:]
    with open(os.environ["FAKE_ARGV_LOG"], "a") as log:
        log.write(json.dumps(args) + "\\n")
    out = Path(next(a.split("=", 1)[1] for a in args if a.startswith("--output_path=")))
    source = os.environ.get("FAKE_WAV_SOURCE")
    for i in range(int(os.environ.get("FAKE_WAV_COUNT", "1"))):
        target = out / ("audio.wav" if i == 0 else f"audio_{{i:03d}}.wav")
        if source:
            shutil.copyfile(source, target)
        else:
            target.write_bytes(b"new-audio")
    sys.exit(int(os.environ.get("FAKE_EXIT", "0")))
    """
)


@dataclass
class Fake:
    """A stand-in for mlx_audio.tts.generate that records its argv and writes WAVs."""

    log: Path
    env: dict = field(default_factory=dict)

    @property
    def calls(self):
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def exits_with(self, code):
        self.env["FAKE_EXIT"] = str(code)

    def writes_wavs(self, count):
        self.env["FAKE_WAV_COUNT"] = str(count)

    def copies(self, wav):
        self.env["FAKE_WAV_SOURCE"] = str(wav)


def make_voice(directory, audio="old-audio", transcript="old transcript"):
    """Create a voice directory with placeholder reference clip and description."""
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "audio.wav").write_text(audio)
    (directory / "transcript.txt").write_text(transcript)
    (directory / "voice.txt").write_text("old description")
    return directory


def no_scratch_left(directory):
    """True if no generation scratch directory remains anywhere below `directory`."""
    return not list(directory.rglob(".voice-tmp-*"))


def retry_command(stderr):
    """The `voice split ...` retry line printed after a segment-count mismatch."""
    (command,) = [line.strip() for line in stderr.splitlines() if line.strip().startswith("voice split")]
    return command


@pytest.fixture
def fake(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    executable = bin_dir / "mlx_audio.tts.generate"
    executable.write_text(FAKE_SOURCE.format(python=sys.executable))
    executable.chmod(0o755)
    return Fake(log=tmp_path / "argv.jsonl", env={"PATH": f"{bin_dir}:/usr/bin:/bin"})


@pytest.fixture
def work(tmp_path):
    directory = tmp_path / "work"
    directory.mkdir()
    return directory


@pytest.fixture
def voice(fake, work):
    """Run the real CLI in `work`, with only the fake generator reachable on PATH."""

    def run(*args):
        env = {
            **os.environ,
            "FAKE_ARGV_LOG": str(fake.log),
            **fake.env,
        }
        return subprocess.run(
            [sys.executable, "-m", "voice_tools", *args],
            cwd=work,
            env=env,
            capture_output=True,
            text=True,
        )

    return run


SAMPLE_RATE = 16000


def write_wav(path, samples, *, sample_rate=SAMPLE_RATE, channels=1, sample_width=2):
    """Write float samples in [-1, 1] as a PCM WAV, duplicated across `channels`."""
    import wave

    import numpy as np

    samples = np.asarray(samples, dtype=np.float64)
    if sample_width == 1:
        data = (samples * 127 + 128).astype(np.uint8)
    else:
        data = (samples * 32767).astype(np.int16)
    data = np.repeat(data, channels)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(channels)
        out.setsampwidth(sample_width)
        out.setframerate(sample_rate)
        out.writeframes(data.tobytes())
    return path


def spoken_line(amplitudes, *, tone=0.2, gap=0.3, edge=0.2, sample_rate=SAMPLE_RATE):
    """Samples for one tone burst per amplitude, separated by silence, like words with pauses."""
    import numpy as np

    def silence(seconds):
        return np.zeros(int(seconds * sample_rate))

    def burst(amplitude):
        t = np.arange(int(tone * sample_rate)) / sample_rate
        return amplitude * np.sin(2 * np.pi * 440 * t)

    parts = [silence(edge)]
    for index, amplitude in enumerate(amplitudes):
        if index:
            parts.append(silence(gap))
        parts.append(burst(amplitude))
    parts.append(silence(edge))
    return np.concatenate(parts)
