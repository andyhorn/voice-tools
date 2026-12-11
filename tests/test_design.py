import pytest

from conftest import make_voice, no_scratch_left

DEFAULT_DESCRIPTION = "A friendly, pleasant female voice, spoken with sincerity."


def test_design_writes_a_new_voice(voice, fake, work):
    result = voice("design", "--name", "smoke", "--text", "Hi, this is a smoke test.")
    assert result.returncode == 0, result.stderr
    smoke = work / "smoke"
    assert sorted(p.name for p in smoke.iterdir()) == ["audio.wav", "transcript.txt", "voice.txt"]
    assert (smoke / "audio.wav").read_text() == "new-audio"
    assert (smoke / "transcript.txt").read_text().strip() == "Hi, this is a smoke test."
    assert (smoke / "voice.txt").read_text().strip() == DEFAULT_DESCRIPTION
    assert no_scratch_left(work)


def test_design_passes_the_design_model_and_defaults_to_the_generator(voice, fake):
    voice("design", "--name", "smoke", "--text", "hello", "--description", "A calm voice.")
    (argv,) = fake.calls
    assert "--model=mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-bf16" in argv
    assert "--lang_code=English" in argv
    assert "--join_audio" in argv
    assert "--temperature=0.9" in argv
    assert "--top_p=0.78" in argv
    assert "--instruct=A calm voice." in argv
    assert "--text=hello" in argv
    assert any(arg.startswith("--output_path=") for arg in argv)


def test_design_passes_sampling_options(voice, fake):
    voice("design", "--name", "smoke", "--text", "hello", "--temperature", "0.3", "--top-p", "1")
    (argv,) = fake.calls
    assert "--temperature=0.3" in argv
    assert "--top_p=1.0" in argv


def test_design_does_not_play_by_default(voice, fake):
    voice("design", "--name", "smoke", "--text", "hello")
    (argv,) = fake.calls
    assert "--play" not in argv


def test_design_play_passes_play_to_the_generator(voice, fake):
    voice("design", "--name", "smoke", "--text", "hello", "--play")
    (argv,) = fake.calls
    assert "--play" in argv


@pytest.mark.parametrize("flag", ["--name", "--out"])
def test_design_uses_the_directory_name_verbatim(voice, work, flag):
    result = voice("design", flag, "a b", "--text", "hello")
    assert result.returncode == 0, result.stderr
    assert (work / "a b" / "audio.wav").exists()
    assert not (work / "a_b").exists()


def test_design_out_wins_over_name_and_creates_its_parent(voice, work):
    result = voice("design", "--name", "ignored", "--out", "voices/deep/smoke", "--text", "hello")
    assert result.returncode == 0, result.stderr
    assert (work / "voices" / "deep" / "smoke" / "audio.wav").exists()
    assert not (work / "ignored").exists()


def test_design_accepts_an_absolute_out(voice, tmp_path):
    target = tmp_path / "elsewhere" / "smoke"
    result = voice("design", "--out", str(target), "--text", "hello")
    assert result.returncode == 0, result.stderr
    assert (target / "audio.wav").exists()


def test_design_refuses_an_existing_voice_before_generating(voice, fake, work):
    make_voice(work / "smoke")
    result = voice("design", "--name", "smoke", "--text", "new line")
    assert result.returncode == 1
    assert "smoke" in result.stderr
    assert "-f" in result.stderr
    assert fake.calls == []
    assert (work / "smoke" / "audio.wav").read_text() == "old-audio"
    assert (work / "smoke" / "transcript.txt").read_text() == "old transcript"


def test_design_force_replaces_the_voice(voice, work):
    make_voice(work / "smoke")
    result = voice("design", "--name", "smoke", "--text", "new line", "-f")
    assert result.returncode == 0, result.stderr
    assert (work / "smoke" / "audio.wav").read_text() == "new-audio"
    assert (work / "smoke" / "transcript.txt").read_text().strip() == "new line"


def test_design_over_a_directory_without_audio_needs_no_force(voice, work):
    (work / "smoke").mkdir()
    (work / "smoke" / "transcript.txt").write_text("leftover")
    result = voice("design", "--name", "smoke", "--text", "hello")
    assert result.returncode == 0, result.stderr
    assert (work / "smoke" / "transcript.txt").read_text().strip() == "hello"


def test_failed_forced_design_leaves_the_old_voice_untouched(voice, fake, work):
    make_voice(work / "smoke")
    fake.exits_with(1)
    result = voice("design", "--name", "smoke", "--text", "new line", "-f")
    assert result.returncode == 1
    assert (work / "smoke" / "audio.wav").read_text() == "old-audio"
    assert (work / "smoke" / "transcript.txt").read_text() == "old transcript"
    assert (work / "smoke" / "voice.txt").read_text() == "old description"
    assert no_scratch_left(work)


@pytest.mark.parametrize("count", [0, 2])
def test_design_needs_exactly_one_generated_wav(voice, fake, work, count):
    fake.writes_wavs(count)
    result = voice("design", "--name", "smoke", "--text", "hello")
    assert result.returncode == 1
    assert f"{count} WAV" in result.stderr
    assert not (work / "smoke").exists()
    assert no_scratch_left(work)


def test_design_reports_generator_failure(voice, fake, work):
    fake.exits_with(3)
    result = voice("design", "--name", "smoke", "--text", "hello")
    assert result.returncode == 1
    assert "failed" in result.stderr
    assert not (work / "smoke").exists()


def test_design_without_the_generator_on_path_exits_1(voice, fake, tmp_path, work):
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    fake.env["PATH"] = str(empty)
    result = voice("design", "--name", "smoke", "--text", "hello")
    assert result.returncode == 1
    assert "mlx_audio.tts.generate" in result.stderr
    assert "PATH" in result.stderr


@pytest.mark.parametrize("text", ["-n", "-e", "--x", "-n -e hello"])
def test_dash_text_reaches_the_generator_as_one_argument(voice, fake, work, text):
    result = voice("design", "--name", "smoke", f"--text={text}")
    assert result.returncode == 0, result.stderr
    (argv,) = fake.calls
    assert f"--text={text}" in argv
    assert (work / "smoke" / "transcript.txt").read_text().strip() == text


def test_dash_description_reaches_the_generator_as_one_argument(voice, fake):
    voice("design", "--name", "smoke", "--text", "hello", "--description=-e calm")
    (argv,) = fake.calls
    assert "--instruct=-e calm" in argv


def test_design_reports_a_generator_that_cannot_be_executed(voice, fake, tmp_path, work):
    broken = tmp_path / "broken-bin"
    broken.mkdir()
    (broken / "mlx_audio.tts.generate").write_text("not a program")
    (broken / "mlx_audio.tts.generate").chmod(0o755)
    fake.env["PATH"] = str(broken)
    result = voice("design", "--name", "smoke", "--text", "hello")
    assert result.returncode == 1
    assert "voice: error:" in result.stderr
    assert "Traceback" not in result.stderr
    assert no_scratch_left(work)
