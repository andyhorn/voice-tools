import wave

import numpy as np
import pytest

from conftest import SAMPLE_RATE, spoken_line, write_wav
from voice_tools.split import normalise

LINE = "START - Up! Down! END"


def wav_files(directory):
    return sorted(p.name for p in directory.iterdir())


def read_samples(path):
    with wave.open(str(path)) as clip:
        assert clip.getnchannels() == 1
        assert clip.getsampwidth() == 2
        assert clip.getframerate() == SAMPLE_RATE
        return np.frombuffer(clip.readframes(clip.getnframes()), dtype=np.int16).astype(np.float64) / 32767


def rms(samples):
    return float(np.sqrt((samples**2).mean()))


@pytest.fixture
def recording(work):
    return write_wav(work / "rec.wav", spoken_line([0.5, 0.5, 0.5, 0.5]))


def test_split_writes_one_clip_per_word_and_discards_markers(voice, work, recording):
    result = voice("split", "rec.wav", "--out", "words", "--text", LINE)
    assert result.returncode == 0, result.stderr
    assert wav_files(work / "words") == ["down.wav", "up.wav"]
    assert "4 segments" in result.stdout


def test_split_clip_is_the_padded_word_with_faded_edges(voice, work, recording):
    voice("split", "rec.wav", "--out", "words", "--text", LINE)
    clip = read_samples(work / "words" / "up.wav")
    assert len(clip) / SAMPLE_RATE == pytest.approx(0.2 + 2 * 0.05, abs=0.02)
    assert clip[0] == 0
    assert clip[-1] == 0


def test_split_matches_word_loudness(voice, work):
    write_wav(work / "rec.wav", spoken_line([0.9, 0.2, 0.6, 0.9]))
    result = voice("split", "rec.wav", "--out", "words", "--text", LINE)
    assert result.returncode == 0, result.stderr
    up = read_samples(work / "words" / "up.wav")
    down = read_samples(work / "words" / "down.wav")
    assert rms(up) == pytest.approx(rms(down), rel=0.05)


def test_split_creates_missing_nested_output_directory(voice, work, recording):
    result = voice("split", "rec.wav", "--out", "a/b/words", "--text", LINE)
    assert result.returncode == 0, result.stderr
    assert wav_files(work / "a" / "b" / "words") == ["down.wav", "up.wav"]


def test_split_numbers_duplicate_words(voice, work):
    write_wav(work / "rec.wav", spoken_line([0.5] * 5))
    result = voice("split", "rec.wav", "--out", "words", "--text", "START left Left! right END")
    assert result.returncode == 0, result.stderr
    assert wav_files(work / "words") == ["left.wav", "left_02.wav", "right.wav"]


def test_split_reports_segment_count_mismatch(voice, work, recording):
    result = voice("split", "rec.wav", "--out", "words", "--text", "START up down left END")
    assert result.returncode == 1
    assert "expected 5" in result.stderr
    assert "found 4" in result.stderr
    assert "0.20-0.40s" in result.stderr
    assert not (work / "words").exists()


def test_split_of_silent_recording_exits_1(voice, work):
    write_wav(work / "rec.wav", np.zeros(SAMPLE_RATE))
    result = voice("split", "rec.wav", "--out", "words", "--text", LINE)
    assert result.returncode == 1
    assert "found 0" in result.stderr
    assert not (work / "words").exists()


def test_split_of_stereo_recording_exits_1(voice, work):
    write_wav(work / "rec.wav", spoken_line([0.5] * 4), channels=2)
    result = voice("split", "rec.wav", "--out", "words", "--text", LINE)
    assert result.returncode == 1
    assert "mono 16-bit" in result.stderr


def test_split_of_8_bit_recording_exits_1(voice, work):
    write_wav(work / "rec.wav", spoken_line([0.5] * 4), sample_width=1)
    result = voice("split", "rec.wav", "--out", "words", "--text", LINE)
    assert result.returncode == 1
    assert "mono 16-bit" in result.stderr


def test_split_of_non_wav_exits_1(voice, work):
    (work / "rec.wav").write_text("not audio")
    result = voice("split", "rec.wav", "--out", "words", "--text", LINE)
    assert result.returncode == 1
    assert "rec.wav" in result.stderr


def test_split_of_missing_recording_exits_1(voice):
    result = voice("split", "nope.wav", "--out", "words", "--text", LINE)
    assert result.returncode == 1
    assert "nope.wav" in result.stderr


def test_split_of_empty_wav_exits_1(voice, work):
    write_wav(work / "rec.wav", np.zeros(0))
    result = voice("split", "rec.wav", "--out", "words", "--text", LINE)
    assert result.returncode == 1
    assert "10 ms" in result.stderr


def test_split_refuses_existing_clips_before_reading_the_recording(voice, work):
    (work / "words").mkdir()
    (work / "words" / "up.wav").write_text("old clip")
    (work / "rec.wav").write_text("not audio")
    result = voice("split", "rec.wav", "--out", "words", "--text", LINE)
    assert result.returncode == 1
    assert "up.wav" in result.stderr
    assert "-f" in result.stderr
    assert (work / "words" / "up.wav").read_text() == "old clip"


def test_split_force_replaces_existing_clips(voice, work, recording):
    (work / "words").mkdir()
    (work / "words" / "up.wav").write_text("old clip")
    result = voice("split", "rec.wav", "--out", "words", "--text", LINE, "-f")
    assert result.returncode == 0, result.stderr
    read_samples(work / "words" / "up.wav")


@pytest.mark.parametrize("spelling", ["words/up.wav", "./words/../words/up.wav", "words/UP.wav"])
def test_split_refuses_a_clip_that_is_the_recording_even_with_force(voice, work, spelling):
    (work / "words").mkdir()
    write_wav(work / "words" / "up.wav", spoken_line([0.5] * 4))
    if not (work / spelling).exists():
        pytest.skip("case-sensitive filesystem")
    before = (work / "words" / "up.wav").read_bytes()
    result = voice("split", spelling, "--out", "words", "--text", LINE, "-f")
    assert result.returncode == 1
    assert "recording" in result.stderr
    assert (work / "words" / "up.wav").read_bytes() == before


@pytest.mark.parametrize("token", ["3.5", "U.S.", "well-known", "v2"])
def test_split_warns_about_tokens_the_model_may_say_as_several_words(voice, work, token):
    write_wav(work / "rec.wav", spoken_line([0.5] * 3))
    result = voice("split", "rec.wav", "--out", "words", "--text", f"START {token} END")
    assert "warning" in result.stderr
    assert token in result.stderr


@pytest.mark.parametrize("token", ["Up!", "don't", "(left)", "\"right,\""])
def test_split_does_not_warn_about_plain_words(voice, work, token):
    write_wav(work / "rec.wav", spoken_line([0.5] * 3))
    result = voice("split", "rec.wav", "--out", "words", "--text", f"START {token} END")
    assert result.returncode == 0, result.stderr
    assert "warning" not in result.stderr


def test_normalise_skips_gain_for_a_silent_clip():
    loud = np.full(100, 0.5)
    silent = np.zeros(100)
    louder, still_silent = normalise([loud, silent])
    assert np.all(np.isfinite(still_silent))
    assert np.all(still_silent == 0)
    assert rms(louder) == pytest.approx(0.25)


def test_split_of_truncated_wav_exits_1_with_a_message(voice, work):
    write_wav(work / "rec.wav", spoken_line([0.5] * 4))
    data = (work / "rec.wav").read_bytes()
    (work / "rec.wav").write_bytes(data[:44] + data[44:45])
    with wave.open(str(work / "rec.wav"), "rb"):
        pass
    result = voice("split", "rec.wav", "--out", "words", "--text", LINE)
    assert result.returncode == 1
    assert "voice: error:" in result.stderr
    assert "Traceback" not in result.stderr


def test_split_refuses_a_clip_symlinked_to_the_recording_even_with_force(voice, work, recording):
    (work / "words").mkdir()
    (work / "words" / "up.wav").symlink_to("../rec.wav")
    before = recording.read_bytes()
    result = voice("split", "rec.wav", "--out", "words", "--text", LINE, "-f")
    assert result.returncode == 1
    assert "recording" in result.stderr
    assert recording.read_bytes() == before
