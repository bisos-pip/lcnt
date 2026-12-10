# -*- coding: utf-8 -*-
""" #+begin_org
* ~[Summary]~ :: Run by the isolated venv's python (lcntWhisperInfo.venv), not imported by bisos.lcnt:
transcribe one 16 kHz mono wav with faster-whisper into a JSON of segments with word timestamps.
Imports only faster_whisper, numpy and the standard library. The wav is read here, not by faster-whisper:
its decoder (PyAV) fails with av 19 (open() lost metadata_errors), and ffmpeg has already decoded it.

  python -I lcntWhisperWorker.py <modelDir> <in.wav> <out.json> [<initialPrompt>]
#+end_org """

import json
import os
import sys
import time
import wave


def main() -> int:
    if len(sys.argv) not in (4, 5):
        print(__doc__, file=sys.stderr)
        return 2
    modelDir, wav, out = sys.argv[1:4]
    prompt = sys.argv[4] if len(sys.argv) == 5 else None

    import numpy
    from faster_whisper import WhisperModel

    with wave.open(wav, "rb") as w:
        if (w.getnchannels(), w.getframerate(), w.getsampwidth()) != (1, 16000, 2):
            print(f"{wav}: not 16 kHz mono 16-bit", file=sys.stderr)
            return 1
        audio = numpy.frombuffer(w.readframes(w.getnframes()), dtype=numpy.int16).astype(numpy.float32) / 32768.0

    started = time.time()
    model = WhisperModel(modelDir, device="cpu", compute_type="int8", cpu_threads=os.cpu_count() or 4)
    segments, info = model.transcribe(
        audio,
        language="en",
        word_timestamps=True,
        initial_prompt=prompt,
        vad_filter=True,                       # skip the silences (screencast pauses, slide changes)
        condition_on_previous_text=False,      # no runaway repetition over a long recording
    )
    result = {"duration": info.duration, "segments": []}
    for seg in segments:
        result["segments"].append({
            "start": seg.start, "end": seg.end, "text": seg.text,
            "words": [{"start": w.start, "end": w.end, "word": w.word, "p": w.probability}
                      for w in (seg.words or [])],
        })
        print(f"\r{seg.end:8.1f} / {info.duration:.1f} s", end="", file=sys.stderr, flush=True)
    print(file=sys.stderr)
    result["elapsed"] = time.time() - started
    tmp = out + ".tmp"
    with open(tmp, "w") as f:
        json.dump(result, f, indent=1)
    os.replace(tmp, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
