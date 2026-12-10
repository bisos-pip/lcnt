# -*- coding: utf-8 -*-
""" #+begin_org
* ~[Summary]~ :: Captions of an LCNT video from what was actually said: Whisper's transcript (word
timestamps), mapped onto the deck's frames by aligning it with their pnotes, reflowed into one-line cues
and written as WebVTT; then embedded as a soft subtitle stream. The commands are in lcntCaption_csu.
#+end_org """

import dataclasses
import difflib
import json
import pathlib
import re
import subprocess
import tempfile
import typing

from bisos.lcnt import lcntAudio_seedInfo as audioInfo
from bisos.lcnt import lcntWhisperInfo as whisperInfo

#
# Decided with the user, 2026-12-03 (aiActivity_EmacsConf26 AI-WorkPlan.org, 4.4): the captions are what
# was said, not the pnote text. The pnotes only locate each frame in the recording (a frame's cues never
# run into the next frame's), and give the screencasts' stretches, whose text goes back into their pnotes.
#

lexiconName = "captionLexicon"          # in audio/, beside ttsLexicon
lexiconTemplate = """\
# captionLexicon --- how Whisper's words are written in the captions, one "heard = written" per line.
# Matched as whole words, case-insensitively, in each caption line. A line with no "=" is a term only.
# The written forms and terms are also given to Whisper as its prompt (the vocabulary it should
# expect): rerun captionTranscribe after adding them. Lines starting with # are comments.
"""

lineMax = 50            # characters of a cue (one line, as EmacsConf's captions)
cueMaxSeconds = 7.0
gapBreakSeconds = 0.9   # a pause this long ends a cue
anchorMin = 3           # an alignment block of fewer words does not locate a frame
clusterGapSeconds = 20.0  # a frame's matches this far from its main cluster are stray (in a screencast, say)
tailGapSeconds = 3.0    # the unmatched end of a pnote is looked for in words no further apart than this


def transcriptPath(video: pathlib.Path) -> pathlib.Path:
    return video.with_suffix(".whisper.json")


def vttPath(video: pathlib.Path) -> pathlib.Path:
    return video.with_suffix(".vtt")


def captionedPath(video: pathlib.Path) -> pathlib.Path:
    return video.with_name(f"{video.stem}-captioned.mp4")


#
# The lexicon
#

def lexiconOf(audioDir: pathlib.Path) -> typing.List[typing.Tuple[str, str]]:
    try:
        text = (audioDir / lexiconName).read_text()
    except OSError:
        return []
    pairs = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        heard, written = (each.strip() for each in line.split("=", 1)) if "=" in line else ("", line)
        if written:
            pairs.append((heard, written))
    return pairs


def lexiconApplied(text: str, lexicon: typing.List[typing.Tuple[str, str]]) -> str:
    """ Longest heard form first, so that "cloud.md" is not taken by "cloud". """
    for heard, written in sorted(lexicon, key=lambda pair: -len(pair[0])):
        if not heard:
            continue
        text = re.sub(rf"(?<![\w.-]){re.escape(heard)}(?![\w-])", lambda _: written, text, flags=re.IGNORECASE)
    return text


def promptOf(lexicon: typing.List[typing.Tuple[str, str]]) -> typing.Optional[str]:
    """ Whisper's initial prompt: the written forms, once each, as a vocabulary. """
    terms: typing.List[str] = []
    for _, written in lexicon:
        if written not in terms:
            terms.append(written)
    return ", ".join(terms) + "." if terms else None


#
# Transcription (in the isolated venv)
#

def transcribe(video: pathlib.Path, prompt: typing.Optional[str]) -> typing.Optional[str]:
    """ The video's sound as 16 kHz mono, then lcntWhisperWorker in the venv. Returns a problem or None. """
    if not whisperInfo.fasterWhisperPresent():
        return f"faster-whisper missing in {whisperInfo.venv}: run whisper-sbom.pcs -i sbom_fullUpdate"
    if not (whisperInfo.modelDir / "model.bin").exists():
        return f"model missing in {whisperInfo.modelDir}: run whisper-sbom.pcs -i sbom_fullUpdate"
    worker = pathlib.Path(__file__).with_name("lcntWhisperWorker.py")
    with tempfile.TemporaryDirectory(prefix="lcntCaption.") as tmp:
        wav = pathlib.Path(tmp) / "sound.wav"
        done = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(video), "-vn",
                               "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)])
        if done.returncode != 0:
            return f"ffmpeg could not take the sound of {video}"
        argv = [str(whisperInfo.venvPythonBin), "-I", str(worker), str(whisperInfo.modelDir),
                str(wav), str(transcriptPath(video))]
        if prompt:
            argv.append(prompt)
        if subprocess.run(argv).returncode != 0:
            return f"transcription of {video} failed"
    return None


@dataclasses.dataclass
class Word:
    start: float
    end: float
    text: str               # as Whisper wrote it, with its leading space

    @property
    def norm(self) -> str:
        return normWord(self.text)


def normWord(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def wordsOf(video: pathlib.Path) -> typing.List[Word]:
    """ The words of the transcript in order. Raises OSError, ValueError (no or a bad transcript). """
    data = json.loads(transcriptPath(video).read_text())
    words = []
    for seg in data["segments"]:
        for w in seg["words"]:
            if w["word"].strip():
                words.append(Word(w["start"], w["end"], w["word"]))
    return words


#
# The frames in the recording
#

@dataclasses.dataclass
class FrameSpan:
    label: str
    isVideo: bool           # a derivedVideo frame (video/derived-<label>.mp4): its own sound, no pnote match
    pnoteWords: int
    matched: int            # pnote words found in the transcript
    first: int = -1         # index range of the transcript's words for this frame; first > last: none
    last: int = -2

    @property
    def anchored(self) -> bool:
        return self.matched > 0

    @property
    def heard(self) -> int:
        return max(0, self.last - self.first + 1)


def isVideoFrame(docDir: pathlib.Path, label: str) -> bool:
    return any((docDir / "video").glob(f"derived-{label}.*"))


def frameSpans(docDir: pathlib.Path, frames: typing.List[audioInfo.Frame],
               words: typing.List[Word]) -> typing.List[FrameSpan]:
    """ Each deck frame's stretch of the transcript.

    The pnotes of the deck, in order, are aligned with the transcript (difflib, blocks of at least anchorMin
    words): a frame is anchored by its matched words. Every transcript word then belongs to a frame: from an
    anchored frame's first matched word up to the next anchored frame's. The words between two anchored
    frames go to the unanchored frame between them (a screencast), if there is one; if not, to the earlier.
    """
    spans = [FrameSpan(f.label, isVideoFrame(docDir, f.label), len(f.narration.split()), 0) for f in frames]
    pnoteTokens: typing.List[str] = []
    pnoteFrame: typing.List[int] = []
    for i, frame in enumerate(frames):
        if spans[i].isVideo:
            continue        # its pnote describes the video; the video's sound is what is said
        for token in frame.narration.split():
            n = normWord(token)
            if n:
                pnoteTokens.append(n)
                pnoteFrame.append(i)
    heardTokens = [w.norm for w in words]
    matchedOf: typing.Dict[int, typing.List[int]] = {}
    lastToken: typing.Dict[int, int] = {}      # transcript index -> the pnote token it matched
    matcher = difflib.SequenceMatcher(None, pnoteTokens, heardTokens, autojunk=False)
    for block in matcher.get_matching_blocks():
        if block.size < anchorMin:
            continue
        for k in range(block.size):
            matchedOf.setdefault(pnoteFrame[block.a + k], []).append(block.b + k)
            lastToken[block.b + k] = block.a + k
    # A frame is where most of its matches are: its matches split where clusterGapSeconds pass between two,
    # and the largest cluster kept (a phrase of its pnote said again in a later screencast is not the frame).
    firstIdx: typing.Dict[int, int] = {}
    lastIdx: typing.Dict[int, int] = {}
    for fi, indices in matchedOf.items():
        indices.sort()
        clusters = [[indices[0]]]
        for wi in indices[1:]:
            if words[wi].start - words[clusters[-1][-1]].end > clusterGapSeconds:
                clusters.append([])
            clusters[-1].append(wi)
        main = max(clusters, key=len)
        spans[fi].matched = len(main)
        firstIdx[fi], lastIdx[fi] = main[0], main[-1]
    # Keep the anchors in order: a frame whose first match is not after the previous anchored one is dropped.
    anchoredOrder: typing.List[int] = []
    for fi in sorted(firstIdx):
        if anchoredOrder and firstIdx[fi] <= lastIdx[anchoredOrder[-1]]:
            spans[fi].matched = 0
            continue
        anchoredOrder.append(fi)
    for fi in range(len(spans)):
        if fi not in anchoredOrder:
            spans[fi].matched = 0
    bounds = [(-1, -1, -1)] + [(fi, firstIdx[fi], lastIdx[fi]) for fi in anchoredOrder] + \
        [(len(spans), len(words), len(words))]
    for (fa, _, lastA), (fb, firstB, _) in zip(bounds, bounds[1:]):
        if fa >= 0:
            # The pnote's last words may not have matched (fewer than anchorMin in a row): as many words as
            # are left of the pnote after its last match, if said without a long gap.
            tail = sum(1 for k in range(lastToken[lastA] + 1, len(pnoteFrame)) if pnoteFrame[k] == fa)
            limit = min(firstB - 1, lastA + tail)
            while lastA < limit and words[lastA + 1].start - words[lastA].end < tailGapSeconds:
                lastA += 1
            spans[fa].first = firstIdx[fa]
            spans[fa].last = lastA
        between = list(range(fa + 1, fb))
        if lastA + 1 > firstB - 1:
            continue
        target = next((i for i in between if spans[i].isVideo), between[0] if between else None)
        if target is None:
            if fa >= 0:
                spans[fa].last = firstB - 1
            continue
        spans[target].first = lastA + 1
        spans[target].last = firstB - 1
    return spans


#
# Cues
#

@dataclasses.dataclass
class Cue:
    start: float
    end: float
    text: str


def cuesOf(words: typing.List[Word], lexicon: typing.List[typing.Tuple[str, str]]) -> typing.List[Cue]:
    """ One-line cues: a cue ends at a pause, at a sentence end once it has some length, or before it would
    pass lineMax characters or cueMaxSeconds. """
    cues: typing.List[Cue] = []
    current: typing.List[Word] = []

    def flush() -> None:
        if current:
            text = lexiconApplied(" ".join("".join(w.text for w in current).split()), lexicon)
            cues.append(Cue(current[0].start, current[-1].end, text))
            current.clear()

    merged: typing.List[Word] = []
    for w in words:                     # a word Whisper attached to the last ("-workplan.org") is one with it
        if merged and not w.text.startswith(" "):
            merged[-1] = Word(merged[-1].start, w.end, merged[-1].text + w.text)
        else:
            merged.append(w)
    for w in merged:
        if current:
            line = "".join(x.text for x in current).strip()
            longer = lexiconApplied(line + w.text, lexicon)      # measured as it will be written
            if (w.start - current[-1].end > gapBreakSeconds
                    or len(longer) > lineMax
                    or w.end - current[0].start > cueMaxSeconds
                    or (len(line) >= 25 and line[-1] in ".?!")):
                flush()
        current.append(w)
    flush()
    return cues


def vttTime(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"


def vttOf(spans: typing.List[FrameSpan], words: typing.List[Word],
          lexicon: typing.List[typing.Tuple[str, str]]) -> typing.Tuple[str, int]:
    """ The WebVTT text, with a NOTE naming each frame before its cues, and the number of cues. A cue's end
    is held up to half a second after its last word, never into the next cue. """
    blocks: typing.List[typing.Tuple[typing.Optional[str], Cue]] = []
    for span in spans:
        frameCues = cuesOf(words[span.first:span.last + 1], lexicon) if span.heard else []
        for k, cue in enumerate(frameCues):
            blocks.append((span.label if k == 0 else None, cue))
    out = ["WEBVTT", ""]
    for k, (label, cue) in enumerate(blocks):
        nextStart = blocks[k + 1][1].start if k + 1 < len(blocks) else cue.end + 0.5
        end = max(cue.end, min(cue.end + 0.5, nextStart))
        if label:
            out += [f"NOTE {label}", ""]
        out += [f"{vttTime(cue.start)} --> {vttTime(end)}", cue.text, ""]
    return "\n".join(out), len(blocks)


def paragraphsOf(words: typing.List[Word], lexicon: typing.List[typing.Tuple[str, str]],
                 pause: float = 1.5) -> str:
    """ A stretch of the transcript as text, a paragraph at each pause of `pause` seconds or more. """
    paragraphs: typing.List[str] = []
    current: typing.List[Word] = []
    for w in words:
        if current and w.start - current[-1].end >= pause:
            paragraphs.append("".join(x.text for x in current).strip())
            current = []
        current.append(w)
    if current:
        paragraphs.append("".join(x.text for x in current).strip())
    return "\n\n".join(lexiconApplied(p, lexicon) for p in paragraphs)


#
# Embedding
#

def embedArgv(video: pathlib.Path, vtt: pathlib.Path, out: pathlib.Path) -> typing.List[str]:
    """ ffmpeg: the video and its sound copied as they are, the captions as a soft (mov_text) subtitle
    stream in English, which players turn on and off. """
    return ["ffmpeg", "-loglevel", "error", "-y", "-i", str(video), "-i", str(vtt),
            "-map", "0:v", "-map", "0:a", "-map", "1:s", "-c", "copy", "-c:s", "mov_text",
            "-metadata:s:s:0", "language=eng", "-metadata:s:s:0", "title=English",
            "-movflags", "+faststart", str(out)]


def mmss(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 60}:{s % 60:02d}"
