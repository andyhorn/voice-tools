"""Turn a line into the tokens and clip names that `split` expects."""

from dataclasses import dataclass

APOSTROPHES = "'’"


@dataclass(frozen=True)
class SplitLine:
    """A line to split: its tokens (markers included) and one clip name per word between the markers."""

    tokens: tuple[str, ...]
    clip_names: tuple[str, ...]
    risky: tuple[str, ...]


def normalise_token(raw: str) -> str:
    """Lowercase `raw` and keep only its letters and digits."""
    return "".join(ch for ch in raw.lower() if ch.isalnum())


def is_risky(raw: str) -> bool:
    """True if the model may say `raw` as several words: it holds a digit or an internal non-letter."""
    core = _strip_edges(raw)
    if any(ch.isdigit() for ch in core):
        return True
    return any(not ch.isalpha() and ch not in APOSTROPHES for ch in core)


def _strip_edges(raw: str) -> str:
    start = 0
    end = len(raw)
    while start < end and not raw[start].isalnum():
        start += 1
    while end > start and not raw[end - 1].isalnum():
        end -= 1
    return raw[start:end]


def number_duplicates(words: list[str]) -> list[str]:
    """Name each word, numbering repeats: `left`, `left_02`, `left_03`."""
    seen: dict[str, int] = {}
    names = []
    for word in words:
        seen[word] = seen.get(word, 0) + 1
        count = seen[word]
        names.append(word if count == 1 else f"{word}_{count:02d}")
    return names


def parse_split_line(line: str) -> SplitLine:
    """Tokenize `line`: whitespace-split, drop pause-only tokens, treat the first and last as markers."""
    raw_tokens = [raw for raw in line.split() if normalise_token(raw)]
    tokens = tuple(normalise_token(raw) for raw in raw_tokens)
    words = list(tokens[1:-1])
    risky = tuple(raw for raw in raw_tokens if is_risky(raw))
    return SplitLine(tokens=tokens, clip_names=tuple(number_duplicates(words)), risky=risky)
