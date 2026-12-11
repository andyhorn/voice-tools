# Voice Tools

Local text-to-speech tooling: design a voice from a written description, save it, then reuse it to speak new text.

## Language

**Voice**:
A saved folder holding a reference clip and the voice description it was designed from.
_Avoid_: voice folder, profile, speaker

**Voice description**:
The text that tells the model what a voice should sound like, saved with the voice.
_Avoid_: instruct, instruction, prompt, voice prompt

**Reference clip**:
The voice's recorded audio together with its exact transcript, used to speak new lines in that voice.
_Avoid_: sample, reference audio

**Line**:
The text to be spoken aloud, whether to design a voice or to speak in one.
_Avoid_: prompt, text prompt, utterance

## Splitting

**Marker**:
A throwaway first or last word of a line that is to be split into clips. It stays in the recording to absorb the model's edge artifacts and is discarded afterwards.
_Avoid_: sentinel, delimiter, START/END word
