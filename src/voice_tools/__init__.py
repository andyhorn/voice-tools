"""Local text-to-speech tooling: design a voice, speak lines in it, split recordings into clips."""


class VoiceToolsError(Exception):
    """A refusal or failure caused by files or the environment; the CLI exits 1."""
