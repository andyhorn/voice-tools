import shlex

import pytest

from conftest import make_voice, retry_command, spoken_line, write_wav

LINE = "START - Up! Down! END"


@pytest.fixture
def smoke(work):
    return make_voice(work / "smoke", transcript="Hi, this is a smoke test.")


@pytest.fixture
def four_words(fake, tmp_path):
    fake.copies(write_wav(tmp_path / "generated.wav", spoken_line([0.5] * 4)))


def speak_split(voice, *extra, text=LINE, out="all.wav", split_to="words"):
    return voice("speak", "--voice", "smoke", "--text", text, "--out", out, "--split-to", split_to, *extra)


def test_speak_split_to_keeps_the_recording_and_writes_word_clips(voice, work, smoke, four_words):
    result = speak_split(voice)
    assert result.returncode == 0, result.stderr
    assert (work / "all.wav").exists()
    assert sorted(p.name for p in (work / "words").iterdir()) == ["down.wav", "up.wav"]


def test_speak_split_to_passes_the_line_with_markers_to_the_generator(voice, fake, smoke, four_words):
    speak_split(voice)
    (argv,) = fake.calls
    assert f"--text={LINE}" in argv


def test_speak_split_to_uses_min_gap(voice, work, fake, smoke, tmp_path):
    fake.copies(write_wav(tmp_path / "generated.wav", spoken_line([0.5] * 4, gap=0.15)))
    assert speak_split(voice, "--min-gap", "0.1").returncode == 0
    result = speak_split(voice, "--min-gap", "0.2", "-f")
    assert result.returncode == 1
    assert "found 1" in result.stderr


def test_speak_split_to_mismatch_keeps_the_recording_and_prints_a_runnable_retry(voice, work, smoke, four_words):
    text = "START don't stop me now END"
    result = speak_split(voice, text=text)
    assert result.returncode == 1
    assert (work / "all.wav").exists()
    assert not (work / "words").exists()
    assert "expected 6" in result.stderr
    assert "0.20-0.40s" in result.stderr
    argv = shlex.split(retry_command(result.stderr))
    assert argv == ["voice", "split", "all.wav", "--out=words", f"--text={text}", "--min-gap=0.12"]
    retry = voice(*argv[1:])
    assert retry.returncode == 1
    assert "expected 6" in retry.stderr


def test_speak_split_to_retry_keeps_force(voice, work, smoke, four_words):
    (work / "words").mkdir()
    (work / "words" / "stop.wav").write_text("old clip")
    result = speak_split(voice, "-f", text="START stop me now END")
    assert result.returncode == 1
    assert shlex.split(retry_command(result.stderr))[-1] == "-f"


def test_speak_split_to_refuses_existing_clips_before_generating(voice, fake, work, smoke, four_words):
    (work / "words").mkdir()
    (work / "words" / "up.wav").write_text("old clip")
    result = speak_split(voice)
    assert result.returncode == 1
    assert "up.wav" in result.stderr
    assert fake.calls == []
    assert not (work / "all.wav").exists()
    assert (work / "words" / "up.wav").read_text() == "old clip"


def test_speak_split_to_force_replaces_existing_clips(voice, work, smoke, four_words):
    (work / "words").mkdir()
    (work / "words" / "up.wav").write_text("old clip")
    result = speak_split(voice, "-f")
    assert result.returncode == 0, result.stderr
    assert (work / "words" / "up.wav").read_bytes()[:4] == b"RIFF"


def test_speak_split_to_refuses_a_clip_that_is_the_recording_even_with_force(voice, fake, work, smoke, four_words):
    result = speak_split(voice, "-f", out="words/up.wav")
    assert result.returncode == 1
    assert "recording" in result.stderr
    assert fake.calls == []


@pytest.mark.parametrize("split_to", ["smoke", "./smoke"])
def test_speak_split_to_refuses_clips_inside_the_voice_even_with_force(voice, fake, work, smoke, four_words, split_to):
    before = {p.name: p.read_bytes() for p in smoke.iterdir()}
    result = speak_split(voice, "-f", text="START audio transcript END", split_to=split_to)
    assert result.returncode == 1
    assert "voice" in result.stderr
    assert fake.calls == []
    assert {p.name: p.read_bytes() for p in smoke.iterdir()} == before


def test_speak_split_to_allows_a_folder_below_the_voice(voice, work, smoke, four_words):
    result = speak_split(voice, split_to="smoke/words")
    assert result.returncode == 0, result.stderr
    assert sorted(p.name for p in (work / "smoke" / "words").iterdir()) == ["down.wav", "up.wav"]


def test_speak_split_to_warns_about_risky_tokens(voice, smoke, four_words):
    result = speak_split(voice, text="START well-known 3.5 END")
    assert "'well-known'" in result.stderr
    assert "'3.5'" in result.stderr


def test_speak_split_to_refuses_a_clip_symlinked_into_the_voice(voice, fake, work, smoke, four_words):
    (work / "words").mkdir()
    (work / "words" / "up.wav").symlink_to("../smoke/transcript.txt")
    before = (smoke / "transcript.txt").read_bytes()
    result = speak_split(voice, "-f")
    assert result.returncode == 1
    assert "voice" in result.stderr
    assert fake.calls == []
    assert (smoke / "transcript.txt").read_bytes() == before


def test_speak_split_to_retry_runs_when_paths_start_with_a_dash(voice, work, smoke, four_words):
    result = voice("speak", "--voice", "smoke", "--text", "START up down left END", "--out=-all.wav", "--split-to=-words")
    assert result.returncode == 1
    retry = voice(*shlex.split(retry_command(result.stderr))[1:])
    assert retry.returncode == 1
    assert "expected 5" in retry.stderr


def test_speak_split_to_refuses_a_clip_that_is_a_case_variant_of_the_recording(voice, fake, work, smoke, tmp_path):
    (work / "probe").write_text("")
    if not (work / "PROBE").exists():
        pytest.skip("case-sensitive filesystem")
    fake.copies(write_wav(tmp_path / "generated.wav", spoken_line([0.5] * 3)))
    result = speak_split(voice, text="START up END", out="words/Up.wav")
    assert result.returncode == 1
    assert "recording" in result.stderr
    assert (work / "words" / "Up.wav").read_bytes() == (tmp_path / "generated.wav").read_bytes()
