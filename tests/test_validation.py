import pytest

DESIGN = ["design", "--name", "v", "--text", "hello"]
SPEAK = ["speak", "--voice", "v", "--text", "hello", "--out", "o.wav"]
SPLIT = ["split", "rec.wav", "--out", "words", "--text", "START up END"]

VALUED_FLAGS = [
    ("design", ["--name", "--out", "--text", "--description", "--temperature", "--top-p"]),
    ("speak", ["--voice", "--text", "--out", "--temperature", "--top-p", "--split-to", "--min-gap"]),
    ("split", ["--out", "--text", "--min-gap"]),
]


@pytest.mark.parametrize(
    "command, flag",
    [(command, flag) for command, flags in VALUED_FLAGS for flag in flags],
)
def test_missing_flag_value_is_a_usage_error(voice, fake, command, flag):
    result = voice(command, flag)
    assert result.returncode == 2
    assert "usage:" in result.stderr
    assert fake.calls == []


@pytest.mark.parametrize("base", [DESIGN, SPEAK, SPLIT])
def test_unknown_flag_is_a_usage_error(voice, base):
    result = voice(*base, "--bogus")
    assert result.returncode == 2
    assert "usage:" in result.stderr


@pytest.mark.parametrize(
    "args",
    [
        pytest.param(["design", "--name", "", "--text", "hi"], id="empty-name"),
        pytest.param(["design", "--name", ".", "--text", "hi"], id="dot-name"),
        pytest.param(["design", "--name", "..", "--text", "hi"], id="dotdot-name"),
        pytest.param(["design", "--name", "a/b", "--text", "hi"], id="name-with-separator"),
        pytest.param(["design", "--text", "hi"], id="neither-name-nor-out"),
        pytest.param(["design", "--name", "v", "--text", ""], id="design-empty-text"),
        pytest.param(["design", "--name", "v", "--text", "   "], id="design-blank-text"),
        pytest.param([*DESIGN, "--description", ""], id="empty-description"),
        pytest.param([*DESIGN, "--description", "  "], id="blank-description"),
        pytest.param([*DESIGN, "--temperature", "-0.1"], id="negative-temperature"),
        pytest.param([*DESIGN, "--temperature", "nan"], id="nan-temperature"),
        pytest.param([*DESIGN, "--temperature", "inf"], id="inf-temperature"),
        pytest.param([*DESIGN, "--temperature", "warm"], id="non-numeric-temperature"),
        pytest.param([*DESIGN, "--top-p", "0"], id="zero-top-p"),
        pytest.param([*DESIGN, "--top-p", "1.01"], id="top-p-above-one"),
        pytest.param([*DESIGN, "--top-p", "nan"], id="nan-top-p"),
        pytest.param(["speak", "--voice", "v", "--text", "", "--out", "o.wav"], id="speak-empty-text"),
        pytest.param([*SPEAK, "--top-p", "-1"], id="speak-negative-top-p"),
        pytest.param([*SPEAK, "--min-gap", "0.2"], id="speak-min-gap-without-split-to"),
        pytest.param([*SPEAK, "--split-to", "w", "--text", "START END"], id="speak-split-to-two-tokens"),
        pytest.param([*SPEAK, "--split-to", "w", "--min-gap", "0"], id="speak-zero-min-gap"),
        pytest.param(["split", "rec.wav", "--out", "w", "--text", ""], id="split-empty-text"),
        pytest.param(["split", "rec.wav", "--out", "w", "--text", "START END"], id="split-two-tokens"),
        pytest.param(["split", "rec.wav", "--out", "w", "--text", "START - END"], id="split-pause-only-middle"),
        pytest.param([*SPLIT, "--min-gap", "0"], id="split-zero-min-gap"),
        pytest.param([*SPLIT, "--min-gap", "-0.1"], id="split-negative-min-gap"),
        pytest.param([*SPLIT, "--min-gap", "nan"], id="split-nan-min-gap"),
        pytest.param(["split", "--out", "w", "--text", "START up END"], id="split-missing-recording"),
        pytest.param(["speak", "--text", "hi", "--out", "o.wav"], id="speak-missing-voice"),
    ],
)
def test_rejected_value_is_a_usage_error(voice, fake, args):
    result = voice(*args)
    assert result.returncode == 2, result.stderr
    assert "usage:" in result.stderr
    assert fake.calls == []
