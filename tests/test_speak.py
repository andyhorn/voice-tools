import os

import pytest

from conftest import make_voice, no_scratch_left


@pytest.fixture
def smoke(work):
    return make_voice(work / "smoke", transcript="  Hi, this is a smoke test.\n")


def speak(voice, *extra, out="hello.wav", text="Hello there!"):
    return voice("speak", "--voice", "smoke", "--text", text, "--out", out, *extra)


def test_speak_writes_a_new_output(voice, work, smoke):
    result = speak(voice)
    assert result.returncode == 0, result.stderr
    assert (work / "hello.wav").read_text() == "new-audio"
    assert no_scratch_left(work)


def test_speak_passes_the_reference_clip_and_base_model(voice, fake, smoke):
    speak(voice)
    (argv,) = fake.calls
    assert "--model=mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16" in argv
    assert "--temperature=0.5" in argv
    assert "--top_p=0.85" in argv
    assert "--ref_audio=smoke/audio.wav" in argv
    assert "--ref_text=Hi, this is a smoke test." in argv
    assert "--text=Hello there!" in argv
    assert "--play" not in argv


def test_speak_play_passes_play_to_the_generator(voice, fake, smoke):
    speak(voice, "--play")
    (argv,) = fake.calls
    assert "--play" in argv


def test_dash_text_reaches_the_generator_as_one_argument(voice, fake, smoke):
    result = voice("speak", "--voice", "smoke", "--text=-n", "--out", "dash.wav")
    assert result.returncode == 0, result.stderr
    (argv,) = fake.calls
    assert "--text=-n" in argv


def test_speak_creates_the_output_parent(voice, work, smoke):
    result = speak(voice, out="lines/today/hello.wav")
    assert result.returncode == 0, result.stderr
    assert (work / "lines" / "today" / "hello.wav").exists()


def test_speak_refuses_an_existing_output_before_generating(voice, fake, work, smoke):
    (work / "hello.wav").write_text("old-output")
    result = speak(voice)
    assert result.returncode == 1
    assert "hello.wav" in result.stderr
    assert "-f" in result.stderr
    assert fake.calls == []
    assert (work / "hello.wav").read_text() == "old-output"


def test_speak_force_replaces_the_output(voice, work, smoke):
    (work / "hello.wav").write_text("old-output")
    result = speak(voice, "-f")
    assert result.returncode == 0, result.stderr
    assert (work / "hello.wav").read_text() == "new-audio"


@pytest.mark.parametrize(
    "setup",
    [
        pytest.param(lambda v: (v / "audio.wav").unlink(), id="missing-audio"),
        pytest.param(lambda v: (v / "audio.wav").write_text(""), id="empty-audio"),
        pytest.param(lambda v: (v / "transcript.txt").unlink(), id="missing-transcript"),
        pytest.param(lambda v: (v / "transcript.txt").write_text(" \n"), id="blank-transcript"),
    ],
)
def test_speak_needs_a_complete_reference_clip(voice, fake, work, smoke, setup):
    setup(smoke)
    result = speak(voice)
    assert result.returncode == 1
    assert "smoke" in result.stderr
    assert fake.calls == []
    assert not (work / "hello.wav").exists()


def test_speak_with_a_missing_voice_exits_1(voice, fake):
    result = speak(voice)
    assert result.returncode == 1
    assert fake.calls == []


@pytest.mark.parametrize(
    "out",
    ["smoke/audio.wav", "smoke/transcript.txt", "smoke/voice.txt", "smoke/new.wav", "./smoke/../smoke/x.wav", "SMOKE/new.wav"],
)
def test_speak_refuses_output_inside_the_voice_even_with_force(voice, fake, work, smoke, out):
    if not (work / out).parent.exists():
        pytest.skip("case-sensitive filesystem")
    before = {p.name: p.read_bytes() for p in smoke.iterdir()}
    result = speak(voice, "-f", out=out)
    assert result.returncode == 1
    assert "voice" in result.stderr
    assert fake.calls == []
    assert {p.name: p.read_bytes() for p in smoke.iterdir()} == before


def test_speak_allows_output_in_a_folder_below_the_voice(voice, work, smoke):
    result = speak(voice, out="smoke/takes/hello.wav")
    assert result.returncode == 0, result.stderr
    assert (work / "smoke" / "takes" / "hello.wav").exists()


@pytest.mark.skipif(os.geteuid() == 0, reason="root can write anywhere")
def test_speak_fails_early_when_the_output_parent_is_not_writable(voice, fake, work, smoke):
    locked = work / "locked"
    locked.mkdir()
    locked.chmod(0o500)
    try:
        result = speak(voice, out="locked/hello.wav")
    finally:
        locked.chmod(0o700)
    assert result.returncode == 1
    assert "locked" in result.stderr
    assert fake.calls == []


@pytest.mark.parametrize("count", [0, 2])
def test_speak_needs_exactly_one_generated_wav(voice, fake, work, smoke, count):
    fake.writes_wavs(count)
    result = speak(voice)
    assert result.returncode == 1
    assert not (work / "hello.wav").exists()
    assert no_scratch_left(work)


def test_speak_reports_generator_failure_and_keeps_old_output(voice, fake, work, smoke):
    (work / "hello.wav").write_text("old-output")
    fake.exits_with(1)
    result = speak(voice, "-f")
    assert result.returncode == 1
    assert (work / "hello.wav").read_text() == "old-output"
    assert no_scratch_left(work)


def test_speak_with_an_undecodable_transcript_exits_1_with_a_message(voice, fake, smoke):
    (smoke / "transcript.txt").write_bytes(b"\xff\xfe\xfa not utf-8")
    result = speak(voice)
    assert result.returncode == 1
    assert "voice: error:" in result.stderr
    assert "Traceback" not in result.stderr
    assert fake.calls == []
