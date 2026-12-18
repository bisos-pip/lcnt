# -*- coding: utf-8 -*-
""" #+begin_org
* ~[Summary]~ :: The library of an LCNT document's audio/ directory (audioProc.spcs, seed lcntAudio-seed.cs):
the frames of the deck and their narration (pnote), text-to-speech into tts-<label>.*, recordings as
rec-<label>.*, and the selection of what plays as relative symlinks <label>.mp3 and <label>.length.
No side effects at import.
#+end_org """

if 'csInfo' not in globals(): import typing ; csInfo: typing.Dict[str, typing.Any] = { 'moduleName': ['loadAs'], }
csInfo['version'] = '202611300001'
csInfo['status']  = 'inDev'

import dataclasses
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import typing

from bisos.csSeed import seedsLib

from bisos.lcnt import lcntTtsInfo

#
# Decided with the user, 2026-11-17 (aiActivity_EmacsConf26 AI-WorkPlan.org 3.2):
#   - A frame's full narration is its pnote. Reveal plays audio/<label>.mp3 (frameaudio -> data-audio-src);
#     the player stays as it is.
#   - Two sources per frame side by side: tts-<label>.{mp3,length,textHash} (written by ttsGenerate, always)
#     and rec-<label>.{mp3,length,textHash} (the author's recording). What plays is a relative symlink
#     <label>.mp3 -> <source>-<label>.mp3, with <label>.length beside it. Switching is relinking.
#   - <source>-<label>.textHash: the first word is the hash of the narration the audio was made from, so a
#     recording older than its narration is reported stale. The tts line also names voice, engine and the
#     spoken text, and ttsGenerate redoes a frame when any of these change.
#
# Changed with the user, 2026-11-30 (aiActivity_EmacsConf26 AI-WorkPlan.org 4.3), replacing mmUniteAudio.sh:
#   - The frames are the deck's: disposition.gened/slideN/value (written from the Beamer .snm by
#     beamerExternalExtensions.py), in order, each label once. The narration comes from the source's pnote,
#     by label. No disposition.gened: stop (lcntProc.sh -i beamerDerivedFullBuild makes it).
#   - No .wav. The original recording is rec-<label>.mp3, exported once from Audacity (192 kbps CBR,
#     48 kHz, mono). A rec-<label>.textHash line is "<narrationHash> mp3-<audioHash>": a new or replaced
#     recording (another audio hash) is marked current when finalized; otherwise the line is kept.
#   - .length is a file parameter (a directory with value and _tree_, as fileParamManage.py writes it and
#     beamerExternalExtensions.py reads it for impressive): milliseconds.
#   - git keeps rec-<label>.mp3, rec-<label>.textHash and the <label>.mp3 links (the record of what plays);
#     the cleans never remove a <label>.mp3 link.
#   - <label>.narr and narrations.txt: the readable narration, for a tele-prompter.
#
# Added with the user, 2026-12-02 (bisos-pip/lcnt AI-WorkPlan.org 4.18):
#   - recordFrame <label> starts a recording from a silent rec-<label>.mp3 (placeholderMs, in recFormat) and
#     opens it in Audacity; any frame, in any order. Export over the same file. The placeholder is no
#     recording: recFinalize gives it no .length or .textHash, so nothing selects it.
#   - When no Audacity runs, recordFrame presets its export (audacity.cfg): MP3, constant 192 kbps, into the
#     document's audio/. Export is then Ctrl+Shift+E, Enter, Yes (replace).
#
# Added with the user, 2026-12-17 (bisos-pip/lcnt AI-WorkPlan.org Stage 7, 7.2 and 7.4):
#   - A span track: one sound over consecutive frames (RevealAudioSpanSlides), superimposed on their
#     voice-overs; music or narration alike. The source marks each frame of a span with
#     \frameaudiospan{<id>}{<label>} (the frame dblock's :audioSpan); the track is span-<id>.mp3, made by
#     whoever produces it (kept in git, as recordings are).
#   - A frame's start in its span is the sum, over the span's earlier frames, of their .length plus the
#     deck's advance (audio-slideshow's wait after a clip, read from revealJsTail.html). audioBuild writes
#     the starts to audioSpans.hva, which HeVeA's beamer.hva reads; a timing change means an HTML rebuild.
#

sources = ("rec", "tts")
silenceSource = "sil"         # sil-<ms>.mp3: a frame that plays silence (shared by frames, not per label)
playable = sources + (silenceSource,)
spcsName = "audioProc.spcs"
seedName = "lcntAudio-seed.cs"
lexiconName = "ttsLexicon"
narrationsName = "narrations.txt"
dispositionDirName = "disposition.gened"
wordsPerMinute = 140          # for estimates only, before any audio exists
sentenceSilence = "0.3"       # seconds after each sentence (piper)
recFormat = {"sample_rate": "48000", "channels": 1, "bit_rate": 192000}   # what a recording is exported as
placeholderMaxMs = 1100       # mmUniteAudio.sh's frameNamesPrepare wrote 1 s of silence per frame
placeholderMs = 500           # the silent rec-<label>.mp3 recordFrame starts from


@dataclasses.dataclass
class LcntAudioSeedInfo:
    """ The singleton audioProc.spcs fills with setup(). """
    docSrc: typing.Optional[str] = None     # the document source; None: the docSrc file-var of ../curBuild
    voice: typing.Optional[str] = None      # one of lcntTtsInfo.voices; None: lcntTtsInfo.defaultVoice

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance


lcntAudioSeedInfo = LcntAudioSeedInfo()


def setup(
        docSrc: typing.Optional[str] = None,
        voice: typing.Optional[str] = None,
) -> None:
    lcntAudioSeedInfo.docSrc = docSrc
    lcntAudioSeedInfo.voice = voice


@dataclasses.dataclass
class AudioParams:
    audioDir: pathlib.Path
    docDir: pathlib.Path
    docSrc: pathlib.Path
    voice: str


def paramsFromPlantPath(plantPath: typing.Optional[str] = None) -> AudioParams:
    """ The audio directory is that of the planted audioProc.spcs (by the path it is planted at, not its
    target), and the document is its parent. """
    if plantPath is None:
        plantPath = seedsLib.seededCsxuInfo.plantOfThisSeed
    if plantPath is None:
        raise ValueError(f"not planted: run this as <docDir>/audio/{spcsName}")
    audioDir = pathlib.Path(plantPath).absolute().parent
    docDir = audioDir.parent
    docSrc = lcntAudioSeedInfo.docSrc or curBuildDocSrc(docDir)
    if not docSrc:
        raise ValueError(f"no document source: {docDir}/curBuild/docSrc is missing; or give setup(docSrc=...)")
    voice = lcntAudioSeedInfo.voice or lcntTtsInfo.defaultVoice
    lcntTtsInfo.voiceNamed(voice)
    return AudioParams(audioDir=audioDir, docDir=docDir, docSrc=docDir / docSrc, voice=voice)


def curBuildDocSrc(docDir: pathlib.Path) -> typing.Optional[str]:
    try:
        lines = (docDir / "curBuild" / "docSrc").read_text().split()
    except OSError:
        return None
    return lines[0] if lines else None


#
# The narration in the source
#

_inputRe = re.compile(r"\\input\{([^}]+)\}")
_tokenRe = re.compile(r"\\begin\{frame\}\[[^\]]*label=([A-Za-z0-9_:-]+)|\\pnote\{")


def _uncommented(text: str) -> str:
    """ TeX comments dropped: from an unescaped % to the end of its line. """
    return "\n".join(re.sub(r"(?<!\\)%.*", "", line) for line in text.split("\n"))


def sourceExpanded(src: pathlib.Path, depth: int = 0) -> str:
    """ The document source with its input files inlined, comments dropped. """
    text = _uncommented(src.read_text())
    if depth > 8:
        return text

    def inline(match: re.Match) -> str:
        name = match.group(1).strip()
        path = (src.parent / name)
        if not path.suffix:
            path = path.with_suffix(".tex")
        return sourceExpanded(path, depth + 1) if path.is_file() else ""
    return _inputRe.sub(inline, text)


def _braced(text: str, start: int) -> typing.Tuple[str, int]:
    """ The content of the group whose { is just before start, and the index after its closing }. """
    level = 1
    i = start
    while i < len(text) and level:
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == "{":
            level += 1
        elif c == "}":
            level -= 1
        i += 1
    return text[start:i - 1], i


@dataclasses.dataclass
class Frame:
    label: str
    narration: str          # spoken text, before the lexicon

    @property
    def words(self) -> int:
        return len(self.narration.split())

    @property
    def narrationHash(self) -> str:
        return hashlib.sha256(self.narration.encode()).hexdigest()[:16]


def framesOf(src: pathlib.Path) -> typing.List[Frame]:
    """ Every labelled frame of the source in order (each label once), with the text of the pnotes that follow
    it up to the next frame. A frame appears twice in the source (htmlonly and verblatex); its pnote is in one. """
    text = sourceExpanded(src)
    frames: typing.Dict[str, typing.List[str]] = {}
    current = None
    pos = 0
    while True:
        match = _tokenRe.search(text, pos)
        if match is None:
            break
        if match.group(1):
            current = match.group(1)
            frames.setdefault(current, [])
            pos = match.end()
        else:
            body, pos = _braced(text, match.end())
            if current is not None:
                frames[current].append(body)
    return [Frame(label, spoken(" \n\n ".join(body for body in bodies if not _isPlaceholderNote(body))))
            for label, bodies in frames.items()]


def _isPlaceholderNote(body: str) -> bool:
    """ The pnote the frame templates start with (Frame Notes\\ \par): not narration. """
    return spoken(body) == "Frame Notes"


def spoken(tex: str) -> str:
    """ TeX of a pnote as plain text to speak: one paragraph per line. """
    t = tex.replace("\\\\", " ").replace("~", " ")
    t = t.replace("---", ", ").replace("--", ", ")
    t = t.replace("\\&", "and").replace("\\%", " percent").replace("\\$", "$").replace("\\_", "_")
    for _ in range(4):                                       # \cmd{x} -> x, innermost first
        t = re.sub(r"\\[A-Za-z]+\*?\{([^{}]*)\}", r"\1", t)
    t = re.sub(r"\\[A-Za-z]+\*?", " ", t)
    t = t.replace("{", "").replace("}", "")
    paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", t)]
    return "\n".join(p for p in paragraphs if p)


#
# The frames of the deck: disposition.gened, with the narration by label
#

def deckLabels(docDir: pathlib.Path) -> typing.List[str]:
    """ The labels of disposition.gened/slideN/value in page order, each once, without defaultParams (a page
    with no label). Raises ValueError when there is no disposition.gened. """
    base = docDir / dispositionDirName
    slides = []
    if base.is_dir():
        for each in base.iterdir():
            match = re.fullmatch(r"slide(\d+)", each.name)
            if match:
                slides.append((int(match.group(1)), each))
    if not slides:
        raise ValueError(f"no frames in {base}: run lcntProc.sh -i beamerDerivedFullBuild in {docDir}")
    labels: typing.List[str] = []
    for _, slide in sorted(slides):
        try:
            label = (slide / "value").read_text().strip()
        except OSError:
            continue
        if label and label != "defaultParams" and label not in labels:
            labels.append(label)
    return labels


@dataclasses.dataclass
class Deck:
    frames: typing.List[Frame]          # the deck's frames in order; narration "" where the source has none
    hidden: typing.List[str]            # labels of the source that are not in the deck


def deckOf(p: AudioParams) -> Deck:
    """ The hybrid: frames and order from disposition.gened, narration from the source by label. """
    sourceFrames = framesOf(p.docSrc)
    narrations = {frame.label: frame.narration for frame in sourceFrames}
    labels = deckLabels(p.docDir)
    return Deck(frames=[Frame(label, narrations.get(label, "")) for label in labels],
                hidden=[frame.label for frame in sourceFrames if frame.label not in labels])


#
# Pronunciation
#

def lexiconOf(audioDir: pathlib.Path) -> typing.List[typing.Tuple[str, str]]:
    """ audio/ttsLexicon: lines "term = spoken"; # starts a comment. Whole words, case-sensitive. """
    try:
        lines = (audioDir / lexiconName).read_text().splitlines()
    except OSError:
        return []
    pairs = []
    for line in lines:
        line = line.split("#", 1)[0]
        if "=" in line:
            term, say = (part.strip() for part in line.split("=", 1))
            if term:
                pairs.append((term, say))
    return pairs


def lexiconApplied(text: str, lexicon: typing.List[typing.Tuple[str, str]]) -> str:
    for term, say in lexicon:
        text = re.sub(rf"(?<![\w.-]){re.escape(term)}(?![\w-])", say, text)
    return text


#
# The files of a frame
#

def path(audioDir: pathlib.Path, source: typing.Optional[str], label: str, ext: str) -> pathlib.Path:
    """ <source>-<label>.<ext>, or the played <label>.<ext> when source is None. """
    return audioDir / (f"{source}-{label}.{ext}" if source else f"{label}.{ext}")


def readWords(p: pathlib.Path) -> typing.List[str]:
    try:
        return p.read_text().split()
    except OSError:
        return []


def lengthMs(p: pathlib.Path) -> typing.Optional[int]:
    """ A .length: the file parameter (p/value), or a plain file as audioProc.spcs wrote it before 4.3. """
    target = p / "value" if p.is_dir() else p
    try:
        return int(target.read_text().split()[0])
    except (OSError, ValueError, IndexError):
        return None


def writeLength(p: pathlib.Path, ms: int) -> None:
    """ p as a file parameter holding ms: p/value and p/_tree_ (leaf), as fileParamManage.py writes them. """
    if p.is_symlink() or p.is_file():
        p.unlink()
    p.mkdir(exist_ok=True)
    writeText(p / "value", f"{ms}\n")
    if not (p / "_tree_").is_file():
        writeText(p / "_tree_", "leaf\n")


def probeMs(audio: pathlib.Path) -> typing.Optional[int]:
    """ The duration of an audio file in milliseconds (ffprobe). """
    run = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(audio)],
        capture_output=True, text=True, check=False)
    try:
        return round(float(json.loads(run.stdout)["format"]["duration"]) * 1000)
    except (ValueError, KeyError, TypeError):
        return None


def formatProblems(audio: pathlib.Path) -> typing.List[str]:
    """ How a recording differs from recFormat (192 kbps CBR, 48 kHz, mono); [] when it does not. """
    run = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
         "stream=codec_name,sample_rate,channels,bit_rate", "-of", "json", str(audio)],
        capture_output=True, text=True, check=False)
    try:
        stream = json.loads(run.stdout)["streams"][0]
    except (ValueError, KeyError, IndexError, TypeError):
        return ["not readable by ffprobe"]
    problems = []
    if stream.get("codec_name") != "mp3":
        problems.append(f"codec {stream.get('codec_name')}")
    if stream.get("sample_rate") != recFormat["sample_rate"]:
        problems.append(f"{stream.get('sample_rate')} Hz")
    if stream.get("channels") != recFormat["channels"]:
        problems.append(f"{stream.get('channels')} channels")
    try:
        kbps = round(int(stream.get("bit_rate")) / 1000)
    except (TypeError, ValueError):
        kbps = None
    if kbps != recFormat["bit_rate"] // 1000:
        problems.append(f"{kbps} kbps")
    return problems


def fileHash(p: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()[:16]


def writeText(p: pathlib.Path, text: str) -> None:
    """ Written beside, then moved into place. """
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_text(text)
    os.replace(tmp, p)


def ttsKey(frame: Frame, spokenText: str, voice: str) -> str:
    """ The tts .textHash line: narration hash first (as for a recording), then what else made the audio. """
    spokenHash = hashlib.sha256(spokenText.encode()).hexdigest()[:16]
    return f"{frame.narrationHash} {voice} piper-{lcntTtsInfo.piperVersion} spoken-{spokenHash}"


def mp3FromAudio(audio: typing.Union[pathlib.Path, str], mp3: pathlib.Path, args: typing.List[str],
                 inputArgs: typing.Sequence[str] = ()) -> typing.Optional[str]:
    """ None, or why not. Written beside, then moved into place. """
    tmp = mp3.with_name(f".{mp3.stem}.tmp.mp3")
    run = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", *inputArgs, "-i", str(audio), "-codec:a", "libmp3lame", *args,
         str(tmp)],
        capture_output=True, text=True, check=False)
    if run.returncode != 0:
        tmp.unlink(missing_ok=True)
        return f"ffmpeg: {run.stderr.strip()}"
    os.replace(tmp, mp3)
    return None


ttsMp3Args = ["-qscale:a", "4"]
recMp3Args = ["-b:a", "192k", "-ar", "48000", "-ac", "1"]     # recFormat, for recImport and placeholders


def placeholderWrite(mp3: pathlib.Path) -> typing.Optional[str]:
    """ The silent rec-<label>.mp3 a recording starts from: placeholderMs in recFormat. None, or why not. """
    return mp3FromAudio(f"anullsrc=r={recFormat['sample_rate']}:cl=mono", mp3,
                        ["-t", f"{placeholderMs / 1000}", *recMp3Args], inputArgs=["-f", "lavfi"])


def ttsGenerateOne(audioDir: pathlib.Path, frame: Frame, voice: str,
                   lexicon: typing.List[typing.Tuple[str, str]]) -> typing.Tuple[str, typing.Optional[str]]:
    """ ("unchanged" | "generated" | "skipped" | "failed", detail). Redone only when the .textHash line differs
    or a file is missing. """
    if not frame.narration:
        return "skipped", "no narration"
    spokenText = lexiconApplied(frame.narration, lexicon)
    key = ttsKey(frame, spokenText, voice)
    mp3 = path(audioDir, "tts", frame.label, "mp3")
    length = path(audioDir, "tts", frame.label, "length")
    hashFile = path(audioDir, "tts", frame.label, "textHash")
    if mp3.is_file() and " ".join(readWords(hashFile)) == key:
        ms = lengthMs(length)
        if ms is not None and length.is_dir():
            return "unchanged", None
        ms = ms if ms is not None else probeMs(mp3)
        if ms is not None:
            writeLength(length, ms)
            return "unchanged", ".length as a file parameter"
    if not lcntTtsInfo.piperPresent():
        return "failed", f"{lcntTtsInfo.piperBin} missing: run piperTts-sbom.pcs -i sbom_fullUpdate"
    voiceSpec = lcntTtsInfo.voiceNamed(voice)
    if not lcntTtsInfo.voicePresent(voiceSpec):
        return "failed", f"voice {voice} missing: run piperTts-sbom.pcs -i sbom_fullUpdate"
    with tempfile.TemporaryDirectory(prefix=".tts-", dir=audioDir) as tmpDir:
        wav = pathlib.Path(tmpDir) / "out.wav"
        run = subprocess.run(
            [str(lcntTtsInfo.piperBin), "-m", str(voiceSpec.onnxPath), "-f", str(wav),
             "--sentence-silence", sentenceSilence],
            input=spokenText, capture_output=True, text=True, check=False)
        if run.returncode != 0 or not wav.is_file():
            return "failed", f"piper: {run.stderr.strip()[-300:]}"
        reason = mp3FromAudio(wav, mp3, ttsMp3Args)
        if reason:
            return "failed", reason
    ms = probeMs(mp3)
    if ms is None:
        return "failed", f"no duration for {mp3.name}"
    writeLength(length, ms)
    writeText(hashFile, key + "\n")
    return "generated", f"{ms / 1000:.1f}s"


def recFinalizeOne(audioDir: pathlib.Path, frame: Frame) -> typing.Tuple[str, typing.Optional[str]]:
    """ ("recorded" | "current" | "placeholder" | "skipped" | "failed", detail) for rec-<label>.mp3, the
    original. Its .length is made when missing or older. One of placeholderMaxMs or less is recordFrame's
    silence, not a recording: it gets no .length or .textHash (a placeholder never has a current .length,
    so a finalized recording is not probed again). Its .textHash is "<narrationHash> mp3-<audioHash>": a recording with
    another audio hash (new, or replaced) is marked as made from the narration as it is now ("recorded");
    an unchanged one keeps its line, so a later narration change shows it stale. """
    mp3 = path(audioDir, "rec", frame.label, "mp3")
    if not mp3.is_file():
        return "skipped", "no recording"
    length = path(audioDir, "rec", frame.label, "length")
    value = length / "value"
    if not value.is_file() or value.stat().st_mtime < mp3.stat().st_mtime:
        ms = probeMs(mp3)
        if ms is None:
            return "failed", f"no duration for {mp3.name}"
        if ms <= placeholderMaxMs:
            return "placeholder", f"{ms / 1000:.1f}s of silence, not recorded yet"
        writeLength(length, ms)
    ms = lengthMs(length) or 0
    hashFile = path(audioDir, "rec", frame.label, "textHash")
    words = readWords(hashFile)
    audioHash = f"mp3-{fileHash(mp3)}"
    problems = formatProblems(mp3)
    note = f"{ms / 1000:.1f}s" + (f" (format: {', '.join(problems)})" if problems else "")
    if len(words) >= 2 and words[1] == audioHash:
        return "current", note + (" stale" if words[0] != frame.narrationHash else "")
    writeText(hashFile, f"{frame.narrationHash} {audioHash}\n")
    return "recorded", note


def isPlaceholder(audio: pathlib.Path) -> bool:
    """ Silence in place of a recording: recordFrame's rec-<label>.mp3, or the 1 s <label>.wav of
    mmUniteAudio.sh's frameNamesPrepare. """
    if audio.stat().st_size == 0:
        return True
    ms = probeMs(audio)
    return ms is not None and ms <= placeholderMaxMs


def recImportOne(audioDir: pathlib.Path, frame: Frame) -> typing.Tuple[str, typing.Optional[str]]:
    """ mmUniteAudio.sh's <label>.wav into rec-<label>.mp3 (recFormat), its .length and .textHash (taken as
    made from the narration as it is now); the derived <label>.mp3 and <label>.length (real files of the old
    model) are removed so the links can take their place. The wav is left. """
    wav = path(audioDir, None, frame.label, "wav")
    if not wav.is_file():
        return "skipped", "no wav"
    if isPlaceholder(wav):
        return "skipped", "silence placeholder"
    mp3 = path(audioDir, "rec", frame.label, "mp3")
    if mp3.is_file():
        return "skipped", f"{mp3.name} exists"
    reason = mp3FromAudio(wav, mp3, recMp3Args)
    if reason:
        return "failed", reason
    for ext in ("mp3", "length"):
        old = path(audioDir, None, frame.label, ext)
        if old.exists() and not old.is_symlink():
            remove(old)
    state, detail = recFinalizeOne(audioDir, frame)
    return ("imported", detail) if state != "failed" else (state, detail)


def has(audioDir: pathlib.Path, source: str, label: str) -> bool:
    return (path(audioDir, source, label, "mp3").is_file()
            and lengthMs(path(audioDir, source, label, "length")) is not None)


def isStale(audioDir: pathlib.Path, source: str, frame: Frame) -> bool:
    words = readWords(path(audioDir, source, frame.label, "textHash"))
    return bool(words) and words[0] != frame.narrationHash


def recState(audioDir: pathlib.Path, frame: Frame) -> str:
    """ "none", "placeholder", "new" (exported, not finalized yet), "recorded" or "stale". """
    mp3 = path(audioDir, "rec", frame.label, "mp3")
    if not mp3.is_file():
        return "none"
    value = path(audioDir, "rec", frame.label, "length") / "value"
    if not has(audioDir, "rec", frame.label) or (value.is_file() and value.stat().st_mtime < mp3.stat().st_mtime):
        return "placeholder" if isPlaceholder(mp3) else "new"
    return "stale" if isStale(audioDir, "rec", frame) else "recorded"


def audacityCfg() -> pathlib.Path:
    """ Audacity's settings: ~/.audacity-data/audacity.cfg when there is one (older Audacity), else XDG. """
    legacy = pathlib.Path.home() / ".audacity-data" / "audacity.cfg"
    if legacy.is_file():
        return legacy
    base = os.environ.get("XDG_CONFIG_HOME") or str(pathlib.Path.home() / ".config")
    return pathlib.Path(base) / "audacity" / "audacity.cfg"


def _cfgSet(text: str, section: str, key: str, value: str) -> str:
    """ key=value in [section] of a wx config (keys may precede the first section), other lines untouched. """
    lines = text.splitlines()
    header = f"[{section}]"
    if header not in lines:
        return "\n".join(lines + [header, f"{key}={value}"]) + "\n"
    start = lines.index(header)
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("[")), len(lines))
    for i in range(start + 1, end):
        if lines[i].split("=", 1)[0] == key:
            lines[i] = f"{key}={value}"
            break
    else:
        lines.insert(end, f"{key}={value}")
    return "\n".join(lines) + "\n"


def audacityExportPreset(audioDir: pathlib.Path) -> typing.Optional[str]:
    """ Audacity's export dialog set to recFormat's MP3 (constant 192 kbps) into audioDir, the keys Audacity
    3.7 keeps in audacity.cfg; mono and 48 kHz come from the placeholder. Only while no Audacity runs: one
    writes the file when it quits. None, or why not. """
    if subprocess.run(["pgrep", "-x", "audacity"], capture_output=True, check=False).returncode == 0:
        return "audacity is running: its export folder and format stay as they are"
    cfg = audacityCfg()
    if not cfg.is_file():
        return f"no {cfg} (Audacity never ran): set the export once"
    text = cfg.read_text()
    new = text
    for section, key, value in (("ExportAudioDialog", "Format", "MP3"),
                                ("ExportAudioDialog", "DefaultPath", str(audioDir)),
                                ("FileFormats", "MP3RateModeChoice", "CBR"),
                                ("FileFormats", "MP3CbrRate", str(recFormat["bit_rate"] // 1000))):
        new = _cfgSet(new, section, key, value)
    if new != text:
        writeText(cfg, new)
    return None


def audacityStart(audio: pathlib.Path) -> typing.Optional[str]:
    """ audacity <audio>, detached (Audacity 3 is one instance: a running one opens the file and this returns
    at once). None, or why it was not started. """
    if shutil.which("audacity") is None:
        return "audacity not found (apt: audacity)"
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return "no DISPLAY"
    subprocess.Popen(["audacity", str(audio)], cwd=audio.parent, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return None


def linkedSource(audioDir: pathlib.Path, label: str) -> typing.Optional[str]:
    """ The source <label>.mp3 links to by name, whether its target exists or not. """
    played = path(audioDir, None, label, "mp3")
    if not played.is_symlink():
        return None
    target = os.readlink(played)
    for source in sources:
        if target == f"{source}-{label}.mp3":
            return source
    if silenceMsOf(target) is not None:
        return silenceSource
    return None


def playing(audioDir: pathlib.Path, label: str) -> str:
    """ What <label>.mp3 is: a source name, "none", "dangling", "file" (not a link: left alone) or "other". """
    played = path(audioDir, None, label, "mp3")
    if not played.is_symlink():
        return "file" if played.exists() else "none"
    if not played.exists():
        return "dangling"
    return linkedSource(audioDir, label) or "other"


def _relink(link: pathlib.Path, target: str) -> None:
    """ link -> target (relative), replaced in one step. """
    tmp = link.with_name(f".{link.name}.lnk")
    tmp.unlink(missing_ok=True)
    os.symlink(target, tmp)
    os.replace(tmp, link)


def select(audioDir: pathlib.Path, label: str, source: str) -> typing.Optional[str]:
    """ <label>.mp3 and <label>.length -> <source>-<label>.*. None, or why not. """
    if not has(audioDir, source, label):
        return f"no {source}-{label}.mp3 with its .length"
    for ext in ("mp3", "length"):
        link = path(audioDir, None, label, ext)
        if link.exists() and not link.is_symlink():
            return f"{link.name} is a file, not a link: left alone"
    for ext in ("mp3", "length"):
        _relink(path(audioDir, None, label, ext), f"{source}-{label}.{ext}")
    return None


def preferred(audioDir: pathlib.Path, label: str, prefer: str) -> typing.Optional[str]:
    """ prefer if it is there, else the other source, else None. """
    for source in (prefer,) + tuple(s for s in sources if s != prefer):
        if has(audioDir, source, label):
            return source
    return None


def selectIfUnset(audioDir: pathlib.Path, label: str) -> typing.Optional[str]:
    """ For a frame whose <label>.mp3 plays nothing: the source its (dangling) link names if that is there
    now, as after a clean or a fresh clone; else the recording, else the tts. Also a missing <label>.length
    beside a link, and a link to a source that is not there with its .length (recordFrame's silent
    rec-<label>.mp3 in place of a deleted recording). Returns the source linked, or None when nothing changed. """
    if linkedSource(audioDir, label) == silenceSource:
        silenceRestore(audioDir, label)
        return None
    state = playing(audioDir, label)
    if state in sources and has(audioDir, state, label):
        if path(audioDir, None, label, "length").exists():
            return None
        return state if select(audioDir, label, state) is None else None
    if state not in ("none", "dangling") + sources:
        return None
    named = linkedSource(audioDir, label)
    source = named if named and has(audioDir, named, label) else preferred(audioDir, label, "rec")
    if source and select(audioDir, label, source) is None:
        return source
    return None


#
# Silence: sil-<ms>.mp3 and sil-<ms>.length, which any frame's <label>.mp3 / .length can link to
#

_silenceRe = re.compile(r"sil-(\d+)\.mp3")


def silenceMsOf(name: str) -> typing.Optional[int]:
    """ ms of a sil-<ms>.mp3 name, else None. """
    match = _silenceRe.fullmatch(name)
    return int(match.group(1)) if match else None


def silencePath(audioDir: pathlib.Path, ms: int, ext: str) -> pathlib.Path:
    return audioDir / f"{silenceSource}-{ms}.{ext}"


def silenceWrite(audioDir: pathlib.Path, ms: int) -> typing.Tuple[str, typing.Optional[str]]:
    """ sil-<ms>.mp3 (recFormat) and sil-<ms>.length: ("unchanged" | "generated" | "failed", detail). The
    .length is the encoded file's duration, which can differ from <ms> by an mp3 frame (detail says so). """
    mp3, length = silencePath(audioDir, ms, "mp3"), silencePath(audioDir, ms, "length")
    if mp3.is_file() and lengthMs(length) is not None:
        return "unchanged", None
    reason = mp3FromAudio(f"anullsrc=r={recFormat['sample_rate']}:cl=mono", mp3,
                          ["-t", f"{ms / 1000}", *recMp3Args], inputArgs=["-f", "lavfi"])
    if reason:
        return "failed", reason
    actual = probeMs(mp3)
    if actual is None:
        return "failed", f"{mp3.name}: no duration (ffprobe)"
    writeLength(length, actual)
    return "generated", None if actual == ms else f"encoded {actual} ms"


def selectSilence(audioDir: pathlib.Path, label: str, ms: int) -> typing.Optional[str]:
    """ <label>.mp3 and <label>.length -> sil-<ms>.*, written first if needed. None, or why not. """
    for ext in ("mp3", "length"):
        link = path(audioDir, None, label, ext)
        if link.exists() and not link.is_symlink():
            return f"{link.name} is a file, not a link: left alone"
    state, detail = silenceWrite(audioDir, ms)
    if state == "failed":
        return detail
    for ext in ("mp3", "length"):
        _relink(path(audioDir, None, label, ext), silencePath(audioDir, ms, ext).name)
    return None


def silenceRestore(audioDir: pathlib.Path, label: str) -> typing.Optional[str]:
    """ For a <label>.mp3 linked to sil-<ms>.mp3: write that silence again if it is gone (after audioClean,
    or in a fresh clone: sil-* is not in git) and link the .length. None, or why not. """
    ms = silenceMsOf(os.readlink(path(audioDir, None, label, "mp3")))
    return selectSilence(audioDir, label, ms) if ms is not None else None


#
# The narration as text, for a tele-prompter
#

def narrationsWrite(audioDir: pathlib.Path, frames: typing.List[Frame]) -> typing.Tuple[int, int]:
    """ <label>.narr per frame with narration and narrations.txt (all of them in deck order under a heading
    line "[n] label"); only files whose text changes are written. A .narr of a frame now without narration
    is removed. Returns (written, unchanged). """
    written = unchanged = 0

    def put(p: pathlib.Path, text: str) -> None:
        nonlocal written, unchanged
        try:
            if p.read_text() == text:
                unchanged += 1
                return
        except OSError:
            pass
        writeText(p, text)
        written += 1

    whole = []
    for n, frame in enumerate(frames, 1):
        narr = path(audioDir, None, frame.label, "narr")
        if not frame.narration:
            narr.unlink(missing_ok=True)
            continue
        put(narr, frame.narration + "\n")
        whole.append(f"[{n}] {frame.label}\n{frame.narration}\n")
    put(audioDir / narrationsName, "\n".join(whole))
    return written, unchanged


#
# Span tracks (RevealAudioSpanSlides)
#

spansHvaName = "audioSpans.hva"
revealJsTail = pathlib.Path("/bisos/apps/defaults/web/revealJs/bxDblock/revealJsTail.html")
_spanMarkRe = re.compile(r"\\frameaudiospan(?:\[([^\]]*)\])?\{([^{}]*)\}\{([^{}]*)\}")
_advanceRe = re.compile(r"\baudio\s*:\s*\{[^}]*?\badvance\s*:\s*(-?\d+)", re.S)


def spanSrcDefault(spanId: str) -> str:
    """ The track of a span without :audioSpanSrc, relative to audio/. """
    return f"span-{spanId}.mp3"


def spanTrack(audioDir: pathlib.Path, span: "Span") -> pathlib.Path:
    return audioDir / span.src


def spanSrcProblem(src: str) -> typing.Optional[str]:
    """ Why a :audioSpanSrc is refused (it must stay inside audio/), or None. """
    parts = pathlib.PurePosixPath(src).parts
    if not src or src.startswith("/") or ".." in parts:
        return f"src {src!r} must be a path inside audio/ (relative, no ..)"
    return None


def spanMarksOf(src: pathlib.Path) -> typing.Tuple[typing.Dict[str, str], typing.Dict[str, str], typing.List[str]]:
    """ label -> span id and span id -> src (relative to audio/), from the \\frameaudiospan[<src>]{<id>}{<label>}
    of the source (a frame appears twice in the source, htmlonly and verblatex, with the same mark).
    Problems: a frame marked with two spans, a span with two srcs, a src outside audio/. """
    marks: typing.Dict[str, str] = {}
    srcs: typing.Dict[str, str] = {}
    problems: typing.List[str] = []
    for match in _spanMarkRe.finditer(sourceExpanded(src)):
        spanSrc, spanId, label = (match.group(1) or "").strip(), match.group(2).strip(), match.group(3).strip()
        if label in marks and marks[label] != spanId:
            problems.append(f"span {marks[label]}: {label} is also marked span {spanId}")
            continue
        marks[label] = spanId
        if spanSrc:
            if spanSrcProblem(spanSrc):
                problems.append(f"span {spanId}: {spanSrcProblem(spanSrc)}")
            elif srcs.get(spanId, spanSrc) != spanSrc:
                problems.append(f"span {spanId}: two srcs, {srcs[spanId]} and {spanSrc}")
            else:
                srcs[spanId] = spanSrc
    return marks, srcs, problems


def revealAdvanceMs(tail: pathlib.Path = revealJsTail) -> int:
    """ audio-slideshow's advance (ms after a clip before the next slide) in the deck's revealJsTail.html;
    0 (its default) when not found. A negative advance (no advancing) counts as 0. """
    try:
        match = _advanceRe.search(tail.read_text())
    except OSError:
        return 0
    return max(int(match.group(1)), 0) if match else 0


@dataclasses.dataclass
class Span:
    id: str
    labels: typing.List[str]            # in deck order, consecutive
    durationsMs: typing.List[int]       # each frame's voice-over (.length)
    advanceMs: int
    src: str                            # the track, relative to audio/: :audioSpanSrc or span-<id>.mp3

    @property
    def startsMs(self) -> typing.List[int]:
        starts, t = [], 0
        for ms in self.durationsMs:
            starts.append(t)
            t += ms + self.advanceMs
        return starts

    @property
    def totalMs(self) -> int:
        """ From the first frame's start to the end of the last frame's voice-over. """
        return sum(self.durationsMs) + self.advanceMs * (len(self.durationsMs) - 1)


def spansOf(p: AudioParams, deck: Deck) -> typing.Tuple[typing.List[Span], typing.List[str]]:
    """ The deck's spans, each with its frames' durations, and the problems that disable a span: frames
    not consecutive in the deck, a frame in two spans, a frame of a span not in the deck or playing no audio. """
    marks, srcs, problems = spanMarksOf(p.docSrc)
    order = [frame.label for frame in deck.frames]
    advance = revealAdvanceMs()
    byId: typing.Dict[str, typing.List[str]] = {}
    for label, spanId in marks.items():
        byId.setdefault(spanId, [])
        if label not in order:
            problems.append(f"span {spanId}: {label} is not in the deck")
    for label in order:
        if label in marks:
            byId[marks[label]].append(label)
    spans: typing.List[Span] = []
    for spanId, labels in byId.items():
        if not labels:
            continue
        broken = []
        indices = [order.index(label) for label in labels]
        if indices != list(range(indices[0], indices[0] + len(indices))):
            broken.append(f"span {spanId}: its frames are not consecutive in the deck ({' '.join(labels)})")
        durations = []
        for label in labels:
            ms = lengthMs(path(p.audioDir, None, label, "length")) if playing(p.audioDir, label) in playable else None
            if ms is None:
                broken.append(f"span {spanId}: {label} plays no audio (a span's times come from its frames' .length)")
            durations.append(ms or 0)
        if any(each.startswith(f"span {spanId}:") for each in problems):
            broken.append(f"span {spanId}: disabled")
        if broken:
            problems += broken
            continue
        spans.append(Span(spanId, labels, durations, advance, srcs.get(spanId, spanSrcDefault(spanId))))
    return spans, problems


def _seconds(ms: int) -> str:
    return f"{ms / 1000:.3f}".rstrip("0").rstrip(".")


def spansHvaText(spans: typing.List[Span]) -> str:
    lines = ["% Written by audioProc.spcs -i audioBuild (bisos.lcnt); read by HeVeA's beamer.hva. Do not edit.",
             "% Each span's track (audio/<src>) and each frame's start in it, in seconds."]
    for span in spans:
        lines.append(f"% span {span.id}: {len(span.labels)} frames, advance {span.advanceMs} ms, total {_seconds(span.totalMs)} s")
        lines.append(f"\\@namedef{{audioSpanSrc@{span.id}}}{{audio/{span.src}}}")
        for label, start in zip(span.labels, span.startsMs):
            lines.append(f"\\@namedef{{audioSpanStart@{label}}}{{{_seconds(start)}}}")
    return "\n".join(lines) + "\n"


def spansHvaWrite(audioDir: pathlib.Path, spans: typing.List[Span]) -> str:
    """ audioSpans.hva for these spans: "written", "unchanged", "removed" (no span now) or "none". """
    hva = audioDir / spansHvaName
    if not spans:
        if hva.exists():
            hva.unlink()
            return "removed"
        return "none"
    text = spansHvaText(spans)
    try:
        if hva.read_text() == text:
            return "unchanged"
    except OSError:
        pass
    writeText(hva, text)
    return "written"


def revealHtmlOf(p: AudioParams) -> pathlib.Path:
    """ The built Reveal deck: revealJsBase/<docSrc stem>.html. """
    return p.docDir / "revealJsBase" / f"{p.docSrc.stem}.html"


#
# Cleaning
#

def _ownLabel(name: str) -> typing.Optional[str]:
    """ The label of a frame file: <source>-<label>.<ext> or <label>.<mp3|length|narr|textHash|wav>.
    Not a span track (span-<id>.mp3) or a silence (sil-<ms>.*). """
    if name.startswith(("span-", f"{silenceSource}-")):
        return None
    match = re.fullmatch(r"(?:(?:rec|tts)-)?(.+)\.(mp3|length|narr|textHash|wav)", name)
    return match.group(1) if match else None


def ttsCleanPaths(audioDir: pathlib.Path,
                  labels: typing.Optional[typing.List[str]] = None) -> typing.List[pathlib.Path]:
    """ What ttsGenerate can make again: tts-<label>.*, the <label>.length links to them, dangling .length
    links, leftovers of an interrupted run, __pycache__. Never rec-*, a <label>.mp3 link (git keeps them: the
    record of what plays; one to tts dangles until ttsGenerate), or the planted files. With labels, only those
    frames' tts and .length links. """
    found: typing.List[pathlib.Path] = []
    if labels is None:
        found += sorted(audioDir.glob("tts-*"))
        for each in sorted(audioDir.glob("*.length")):
            if each.is_symlink() and (not each.exists() or os.readlink(each).startswith("tts-")):
                found.append(each)
        found += sorted(audioDir.glob(".*.tmp*")) + sorted(audioDir.glob(".*.lnk")) + sorted(audioDir.glob(".tts-*"))
        if (audioDir / "__pycache__").is_dir():
            found.append(audioDir / "__pycache__")
    else:
        for label in labels:
            for ext in ("mp3", "length", "textHash"):
                if path(audioDir, "tts", label, ext).exists():
                    found.append(path(audioDir, "tts", label, ext))
            link = path(audioDir, None, label, "length")
            if link.is_symlink() and os.readlink(link).startswith("tts-"):
                found.append(link)
    return found


def audioCleanPaths(audioDir: pathlib.Path) -> typing.List[pathlib.Path]:
    """ All that the tool makes again: what ttsClean removes, the silences (sil-*), the .narr files,
    narrations.txt and every .length (rec-<label>.length too, and the links). Never rec-<label>.mp3,
    rec-<label>.textHash or a <label>.mp3 link. """
    found = ttsCleanPaths(audioDir)
    found += sorted(audioDir.glob(f"{silenceSource}-*"))
    found += sorted(audioDir.glob("*.narr"))
    if (audioDir / narrationsName).exists():
        found.append(audioDir / narrationsName)
    found += [each for each in sorted(audioDir.glob("*.length")) if each not in found]
    if (audioDir / spansHvaName).exists():
        found.append(audioDir / spansHvaName)
    return found


def orphanPaths(audioDir: pathlib.Path, deckLabelSet: typing.Set[str]) -> typing.Dict[str, typing.List[pathlib.Path]]:
    """ The frame files of labels that are not in the deck, by label (renamed or removed frames). """
    orphans: typing.Dict[str, typing.List[pathlib.Path]] = {}
    for each in sorted(audioDir.iterdir()):
        label = _ownLabel(each.name)
        if label and label not in deckLabelSet:
            orphans.setdefault(label, []).append(each)
    return orphans


def isTtsOwned(p: pathlib.Path) -> bool:
    """ An orphan that clean=tts deletes: tts-*, a .narr, a .length, or a link to tts. Not rec-* or a wav. """
    if p.name.startswith("tts-") or p.suffix in (".narr", ".length"):
        return not p.name.startswith("rec-")
    return p.is_symlink() and os.readlink(p).startswith("tts-")


def remove(p: pathlib.Path) -> None:
    if p.is_dir() and not p.is_symlink():
        shutil.rmtree(p)
    else:
        p.unlink()


#
# Programs
#

def missingPrograms(needTts: bool) -> typing.List[str]:
    """ What audioBuild needs and does not find, each with where it comes from. """
    missing = []
    for prog in ("ffmpeg", "ffprobe"):
        if shutil.which(prog) is None:
            missing.append(f"{prog} (apt: ffmpeg)")
    if needTts and not lcntTtsInfo.piperPresent():
        missing.append(f"{lcntTtsInfo.piperBin} (piperTts-sbom.pcs -i sbom_fullUpdate)")
    return missing


#
# Planting
#

spcsTemplate = '''#!/usr/bin/env python

""" #+begin_org
* audioProc.spcs --- the audio of this LCNT document (the parent directory).
* The frames are the deck's (../disposition.gened), the narration their pnote.
* rec-<label>.mp3 are your recordings, tts-<label>.* are written by ttsGenerate, and
* <label>.mp3 / <label>.length (what Reveal plays) are links; audioBuild does it all.
#+end_org """

from bisos.lcnt import lcntAudio_seed  # noqa: F401  _atExit_

from bisos.lcnt import lcntAudio_seedInfo
lcntAudio_seedInfo.setup(
    docSrc=None,      # None: the docSrc of ../curBuild
    voice=None,       # None: the default voice of lcntTtsInfo
)
'''

gitignoreTemplate = """# Kept in git: rec-<label>.mp3 and rec-<label>.textHash (the recordings) and the <label>.mp3 links
# (what plays). Made again by audioProc.spcs -i audioBuild: the tts, the lengths, the narration text.
tts-*
sil-*
*.length
*.narr
narrations.txt
*.wav
.*.tmp*
.*.lnk
.tts-*
__pycache__/
audioSpans.hva
"""

lexiconTemplate = """# term = how to say it  (whole words, case-sensitive; applied to tts only)
# LCNT = L C N T
"""
