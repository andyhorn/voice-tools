"""The `voice` command line: design, speak and split."""

import argparse
import math
import os
import shlex
import sys
from pathlib import Path

from voice_tools import VoiceToolsError
from voice_tools.generate import DESIGN_MODEL, SPEAK_MODEL, generated_audio
from voice_tools.split import SegmentMismatch, check_clip_targets, clip_paths, split_recording
from voice_tools.tokens import SplitLine, parse_split_line
from voice_tools.voice import Voice

DEFAULT_DESCRIPTION = "A friendly, pleasant female voice, spoken with sincerity."
DEFAULT_MIN_GAP = 0.12
TEXT_HELP = "the line to speak (write --text=-n for a line that starts with '-')"


def _number(value: str) -> float:
    try:
        return float(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{value!r} is not a number") from None


def _temperature(value: str) -> float:
    number = _number(value)
    if not math.isfinite(number) or number < 0:
        raise argparse.ArgumentTypeError(f"{value!r} must be a finite number >= 0")
    return number


def _top_p(value: str) -> float:
    number = _number(value)
    if not 0 < number <= 1:
        raise argparse.ArgumentTypeError(f"{value!r} must be greater than 0 and at most 1")
    return number


def _min_gap(value: str) -> float:
    number = _number(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError(f"{value!r} must be a finite number of seconds > 0")
    return number


def _text(value: str) -> str:
    line = value.strip()
    if not line:
        raise argparse.ArgumentTypeError("must not be empty")
    return line


def _name(value: str) -> str:
    separators = [sep for sep in (os.sep, os.altsep) if sep]
    if not value or value in {".", ".."} or any(sep in value for sep in separators):
        raise argparse.ArgumentTypeError(f"{value!r} must be a plain name, not empty, '.', '..' or a path (use --out for paths)")
    return value


def _path(value: str) -> Path:
    if not value:
        raise argparse.ArgumentTypeError("must not be empty")
    return Path(value)


def build_parser() -> argparse.ArgumentParser:
    """Build the `voice` argument parser with its three subcommands."""
    parser = argparse.ArgumentParser(prog="voice", description="Design voices, speak lines in them, and split recordings into word clips.")
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    design = commands.add_parser("design", help="design a new voice from a voice description", description="Design a new voice from a voice description and save it as a directory.")
    design.add_argument("--name", type=_name, help="the voice's directory name, used verbatim")
    design.add_argument("--out", type=_path, metavar="DIR", help="the voice's directory, used verbatim (overrides --name)")
    design.add_argument("--text", type=_text, required=True, help=TEXT_HELP)
    design.add_argument("--description", type=_text, default=DEFAULT_DESCRIPTION, help="what the voice should sound like")
    design.add_argument("--temperature", type=_temperature, default=0.9, help="sampling temperature (default 0.9)")
    design.add_argument("--top-p", type=_top_p, default=0.78, help="nucleus sampling top-p (default 0.78)")
    design.add_argument("--play", action="store_true", help="play the audio as it is generated")
    design.add_argument("-f", "--force", action="store_true", help="replace an existing voice")
    design.set_defaults(handler=_design)

    speak = commands.add_parser("speak", help="speak a line in a saved voice", description="Speak a line in a saved voice.")
    speak.add_argument("--voice", type=_path, required=True, metavar="DIR", help="the voice's directory")
    speak.add_argument("--text", type=_text, required=True, help=TEXT_HELP)
    speak.add_argument("--out", type=_path, required=True, metavar="FILE", help="the WAV file to write")
    speak.add_argument("--temperature", type=_temperature, default=0.5, help="sampling temperature (default 0.5)")
    speak.add_argument("--top-p", type=_top_p, default=0.85, help="nucleus sampling top-p (default 0.85)")
    speak.add_argument("--play", action="store_true", help="play the audio as it is generated")
    speak.add_argument("-f", "--force", action="store_true", help="replace existing output files")
    speak.add_argument("--split-to", type=_path, metavar="DIR", help="also split the recording into one clip per word in DIR")
    speak.add_argument("--min-gap", type=_min_gap, metavar="S", help=f"with --split-to, the shortest pause in seconds between words (default {DEFAULT_MIN_GAP})")
    speak.set_defaults(handler=_speak)

    split = commands.add_parser("split", help="split a recording into one clip per word", description="Split a recording of a line into one clip per word. The first and last words are markers and produce no clip.")
    split.add_argument("recording", type=_path, metavar="RECORDING", help="a mono 16-bit WAV")
    split.add_argument("--out", type=_path, required=True, metavar="DIR", help="the directory for the clips")
    split.add_argument("--text", type=_text, required=True, help="the line the recording speaks, markers included (write --text=-n for a line that starts with '-')")
    split.add_argument("--min-gap", type=_min_gap, default=DEFAULT_MIN_GAP, metavar="S", help=f"the shortest pause in seconds between words (default {DEFAULT_MIN_GAP})")
    split.add_argument("-f", "--force", action="store_true", help="replace existing clips")
    split.set_defaults(handler=_split)

    parser.set_defaults(subparsers={"design": design, "speak": speak, "split": split})
    return parser


def _validate(args: argparse.Namespace) -> None:
    subparser = args.subparsers[args.command]
    if args.command == "design" and args.name is None and args.out is None:
        subparser.error("one of --name or --out is required")
    if args.command == "speak" and args.min_gap is not None and args.split_to is None:
        subparser.error("--min-gap needs --split-to")
    splits = args.command == "split" or (args.command == "speak" and args.split_to is not None)
    if splits and len(parse_split_line(args.text).tokens) < 3:
        subparser.error("--text needs at least 3 words: a first marker, one word to keep, and a last marker")


def _make_parent(path: Path) -> Path:
    parent = path.parent
    try:
        parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise VoiceToolsError(f"cannot create {parent}: {error.strerror}") from error
    if not os.access(parent, os.W_OK):
        raise VoiceToolsError(f"cannot write to {parent}")
    return parent


def _design(args: argparse.Namespace) -> None:
    voice = Voice(args.out if args.out is not None else Path(args.name))
    if voice.exists() and not args.force:
        raise VoiceToolsError(f"a voice already exists at {voice.directory} (use -f to replace it)")
    parent = _make_parent(voice.directory)
    with generated_audio(
        parent,
        model=DESIGN_MODEL,
        line=args.text,
        temperature=args.temperature,
        top_p=args.top_p,
        play=args.play,
        options={"instruct": args.description},
    ) as audio:
        voice.save(audio, transcript=args.text, description=args.description)


def _speak(args: argparse.Namespace) -> None:
    split_line = _split_line_with_warnings(args.text) if args.split_to is not None else None
    clips = clip_paths(args.split_to, split_line) if split_line is not None else []
    voice = Voice(args.voice)
    transcript = voice.read_transcript()
    if voice.contains(args.out):
        raise VoiceToolsError(f"--out {args.out} would write into the voice being used ({voice.directory})")
    if split_line is not None:
        check_clip_targets(clips, force=args.force, recording=args.out, voice=voice)
    if args.out.exists() and not args.force:
        raise VoiceToolsError(f"{args.out} already exists (use -f to overwrite)")
    parent = _make_parent(args.out)
    with generated_audio(
        parent,
        model=SPEAK_MODEL,
        line=args.text,
        temperature=args.temperature,
        top_p=args.top_p,
        play=args.play,
        options={"ref_audio": str(voice.audio_path), "ref_text": transcript},
    ) as audio:
        try:
            os.replace(audio, args.out)
        except OSError as error:
            raise VoiceToolsError(f"cannot write {args.out}: {error}") from error
    if split_line is not None:
        # FILE exists only now, so this identity check catches a clip that differs from it only
        # in case on a case-insensitive filesystem, which the resolved-path check above cannot.
        check_clip_targets(clips, force=True, recording=args.out)
        _split_spoken_line(args, split_line)


def _split_spoken_line(args: argparse.Namespace, line: SplitLine) -> None:
    min_gap = args.min_gap if args.min_gap is not None else DEFAULT_MIN_GAP
    try:
        split_recording(args.out, line, args.split_to, min_gap)
    except SegmentMismatch as mismatch:
        retry = _retry_split_command(args, min_gap)
        raise VoiceToolsError(
            f"{mismatch}\n{args.out} was kept. To split it again without regenerating, "
            f"edit --min-gap and run:\n  {retry}"
        ) from mismatch


def _retry_split_command(args: argparse.Namespace, min_gap: float) -> str:
    recording = str(args.out)
    if recording.startswith("-"):
        recording = f"./{recording}"
    argv = ["voice", "split", recording, f"--out={args.split_to}", f"--text={args.text}", f"--min-gap={min_gap}"]
    if args.force:
        argv.append("-f")
    return shlex.join(argv)


def _split_line_with_warnings(text: str) -> SplitLine:
    line = parse_split_line(text)
    for token in line.risky:
        print(
            f"voice: warning: {token!r} has a digit or a non-letter inside it; the model may say it "
            "as several words and the segment count would then not match. Prefer plain words.",
            file=sys.stderr,
        )
    return line


def _split(args: argparse.Namespace) -> None:
    line = _split_line_with_warnings(args.text)
    clips = clip_paths(args.out, line)
    check_clip_targets(clips, force=args.force, recording=args.recording)
    split_recording(args.recording, line, args.out, args.min_gap)


def main(argv: list[str] | None = None) -> int:
    """Run the `voice` CLI and return its exit code: 0 success, 1 refusal or failure, 2 usage error."""
    parser = build_parser()
    args = parser.parse_args(argv)
    _validate(args)
    try:
        args.handler(args)
    except VoiceToolsError as error:
        print(f"voice: error: {error}", file=sys.stderr)
        return 1
    return 0
