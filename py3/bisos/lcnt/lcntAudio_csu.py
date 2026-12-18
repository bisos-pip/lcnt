# -*- coding: utf-8 -*-
""" #+begin_org
* *[[elisp:(org-cycle)][| Particulars |]]* :: The audio of an LCNT document: narration, text-to-speech, recordings, selection
** This File: /bisos/git/bxRepos/bisos-pip/lcnt/py3/bisos/lcnt/lcntAudio_csu.py
** Authors: Mohsen BANAN, http://mohsen.banan.1.byname.net/contact
#+end_org """

####+BEGIN: b:py3:cs:file/dblockControls :classification "cs-u"
""" #+begin_org
* [[elisp:(org-cycle)][| /Control Parameters Of This File/ |]] :: dblk ctrls classifications=cs-u
#+BEGIN_SRC emacs-lisp
(setq-local b:dblockControls t) ; (setq-local b:dblockControls nil)
(put 'b:dblockControls 'py3:cs:Classification "cs-u") ; one of cs-mu, cs-u, cs-lib, bpf-lib, pyLibPure
#+END_SRC
#+RESULTS:
: cs-u
#+end_org """
####+END:

####+BEGIN: b:py3:file/particulars-csInfo :status "inUse"
""" #+begin_org
* *[[elisp:(org-cycle)][| Particulars-csInfo |]]*
#+end_org """
if 'csInfo' not in globals(): import typing ; csInfo: typing.Dict[str, typing.Any] = { 'moduleName': ['loadAs'], }
csInfo['version'] = '202611300001'
csInfo['status']  = 'inUse'
csInfo['panel'] = 'lcntAudio_csu-Panel.org'
csInfo['groupingType'] = 'IcmGroupingType-pkged'
csInfo['cmndParts'] = 'IcmCmndParts[common] IcmCmndParts[param]'
####+END:

""" #+begin_org
* [[elisp:(org-cycle)][| ~Description~ |]] :: The commands of <docDir>/audio/audioProc.spcs
The frames are the deck's, from =../disposition.gened= (=lcntProc.sh -i beamerDerivedFullBuild= makes it),
and each has a narration, the text of its pnote in the source. Reveal plays =audio/<label>.mp3= (frameaudio).
Two sources are kept side by side and a link selects what plays:
| =rec-<label>.mp3 .textHash= (=.length=) | the author's recording, the original; recFinalize adds the rest   |
|                                         | recordFrame starts it as 0.5 s of silence (no .length: not played) |
| =tts-<label>.mp3 .length .textHash=     | written by ttsGenerate (Piper), redone when the narration changes |
| =<label>.mp3 <label>.length=            | relative links to one source                                      |
| =<label>.narr=, =narrations.txt=        | the narration as text, for a tele-prompter (narrationsExtract)    |
| =sil-<ms>.mp3 .length=                  | silence (silence, audioSelect sil-<ms>), for a frame under a span   |
| =span-<id>.mp3=, =audioSpans.hva=       | a span track over frames marked =:audioSpan=; their starts (HeVeA) |
|                                         | the track is =:audioSpanSrc= (relative to audio/) or span-<id>.mp3 |
A =.length= is a file parameter (milliseconds). A recording whose =.textHash= differs from the narration is
reported stale. =audioBuild= does it all, and the build (=beamerDerivedFullBuild=) runs it.
Commands that take labels act on those frames only; with none, on every frame. The library is lcntAudio_seedInfo.
** Status: In development
#+end_org """

####+BEGIN: b:py3:cs:framework/imports :basedOn "classification"
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CsFrmWrk   [[elisp:(outline-show-subtree+toggle)][||]] *Imports* =Based on Classification=cs-u=
#+end_org """
from bisos import b  # noqa: E402
from bisos.b import cs
from bisos.b import b_io
from bisos.common import csParam

import collections
####+END:

import pathlib
import typing

from bisos.lcnt import lcntAudio_seedInfo as info
from bisos.lcnt import lcntCaption


def commonParamsSpecify(
        csParams: cs.param.CmndParamDict,
) -> None:
    csParams.parDictAdd(
        parName='clean',
        parDescription="audioOrphans: tts deletes the orphans' tts files, .narr, .length and links to tts.",
        parDataType=None,
        parDefault=None,
        parChoices=[],
        argparseShortOpt=None,
        argparseLongOpt='--clean',
    )


def deckFor(argsList: typing.Optional[list[str]]) -> typing.Tuple[info.AudioParams, info.Deck, typing.List[info.Frame]]:
    """ The params of this plant, its deck, and the deck's frames narrowed to the labels given. Raises
    ValueError (no disposition.gened, or labels not in the deck). """
    p = info.paramsFromPlantPath()
    deck = info.deckOf(p)
    frames = deck.frames
    if argsList:
        known = {frame.label: frame for frame in frames}
        unknown = [label for label in argsList if label not in known]
        if unknown:
            raise ValueError(f"not frame labels of the deck ({info.dispositionDirName}): {' '.join(unknown)}")
        frames = [known[label] for label in argsList]
    return p, deck, frames


def framesFor(argsList: typing.Optional[list[str]]) -> typing.Tuple[info.AudioParams, typing.List[info.Frame]]:
    """ The params of this plant and its deck's frames, narrowed to the labels given. Raises ValueError. """
    p, _, frames = deckFor(argsList)
    return p, frames


def spcsCmnd(p: info.AudioParams) -> str:
    """ ./audioProc.spcs when run in the audio directory, else its full path. """
    here = pathlib.Path.cwd().resolve() == p.audioDir.resolve()
    return f"./{info.spcsName}" if here else str(p.audioDir / info.spcsName)


def mmss(ms: int) -> str:
    return f"{ms // 60000}:{ms // 1000 % 60:02d}"


def removeAll(found: typing.List[pathlib.Path]) -> bool:
    """ Remove each, saying so; False if any could not be. """
    allWell = True
    for each in found:
        try:
            info.remove(each)
            print(f"removed {each.name}")
        except OSError as err:
            b_io.eh.problem_usageError(f"{each}: {err}")
            allWell = False
    return allWell


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "narrationList" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "" :argsMin 0 :argsMax 9999 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<narrationList>>  =verify= argsMax=9999 ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class narrationList(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ ]
    cmndArgsLen = {'Min': 0, 'Max': 9999,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
             argsList: typing.Optional[list[str]]=None,  # CsArgs
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {}
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, argsList).isProblematic():
            return failed(cmndOutcome)
        cmndArgsSpecDict = self.cmndArgsSpec()
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  The frames of the deck in order: label, words of narration, and the time at 140 words a minute; then the labels of the source that are not in the deck.
        #+end_org """)
        try:
            p, deck, frames = deckFor(argsList)
        except (ValueError, OSError) as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)
        totalWords = 0
        print(f"{'label':28} {'words':>5} {'est':>5}  {p.docSrc.name}")
        for frame in frames:
            totalWords += frame.words
            est = mmss(frame.words * 60000 // info.wordsPerMinute)
            print(f"{frame.label:28} {frame.words:>5} {est:>5}  {'' if frame.words else '(no narration)'}")
        print(f"{'total ' + str(len(frames)) + ' frames':28} {totalWords:>5} {mmss(totalWords * 60000 // info.wordsPerMinute):>5}")
        if deck.hidden and not argsList:
            print(f"not in the deck (skipped): {' '.join(deck.hidden)}")
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "narrationText" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "" :argsMin 1 :argsMax 1 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<narrationText>>  =verify= argsMin=1 argsMax=1 ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class narrationText(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ ]
    cmndArgsLen = {'Min': 1, 'Max': 1,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
             argsList: typing.Optional[list[str]]=None,  # CsArgs
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {}
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, argsList).isProblematic():
            return failed(cmndOutcome)
        cmndArgsSpecDict = self.cmndArgsSpec()
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  The text a frame's tts speaks: its pnote as plain text, with the ttsLexicon applied.
        #+end_org """)
        try:
            p, frames = framesFor(argsList)
        except (ValueError, OSError) as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)
        print(info.lexiconApplied(frames[0].narration, info.lexiconOf(p.audioDir)))
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "narrationsExtract" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "" :argsMin 0 :argsMax 0 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<narrationsExtract>>  =verify= ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class narrationsExtract(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ ]
    cmndArgsLen = {'Min': 0, 'Max': 0,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {}
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, None).isProblematic():
            return failed(cmndOutcome)
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  <label>.narr for each frame of the deck with narration (its pnote as readable text, one paragraph per line, no lexicon) and narrations.txt, all of them in deck order under '[n] label' lines: for a tele-prompter. Only changed files are written.
        #+end_org """)
        try:
            p, frames = framesFor(None)
        except (ValueError, OSError) as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)
        written, unchanged = info.narrationsWrite(p.audioDir, frames)
        print(f"narrationsExtract: {written} written, {unchanged} unchanged ({info.narrationsName} and the .narr files)")
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "ttsGenerate" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "" :argsMin 0 :argsMax 9999 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<ttsGenerate>>  =verify= argsMax=9999 ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class ttsGenerate(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ ]
    cmndArgsLen = {'Min': 0, 'Max': 9999,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
             argsList: typing.Optional[list[str]]=None,  # CsArgs
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {}
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, argsList).isProblematic():
            return failed(cmndOutcome)
        cmndArgsSpecDict = self.cmndArgsSpec()
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  tts-<label>.mp3, .length and .textHash for each frame with narration, redone only where the narration, lexicon, voice or engine changed. A frame playing nothing is then linked: to the source its link names, else its recording, else its tts. Links already set are left as they are.
        #+end_org """)
        try:
            p, frames = framesFor(argsList)
        except (ValueError, OSError) as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)
        lexicon = info.lexiconOf(p.audioDir)
        print(f"voice {p.voice}, piper-tts {info.lcntTtsInfo.piperVersion}, lexicon {len(lexicon)} terms")
        allWell = True
        for frame in frames:
            state, detail = info.ttsGenerateOne(p.audioDir, frame, p.voice, lexicon)
            print(f"{frame.label:28} {state:10} {detail or ''}")
            if state == "failed":
                allWell = False
                continue
            source = info.selectIfUnset(p.audioDir, frame.label)
            if source:
                print(f"{'':28} {'linked':10} {frame.label}.mp3 -> {source}-{frame.label}.mp3")
        if not allWell:
            return failed(cmndOutcome)
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "audioSelect" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "" :argsMin 1 :argsMax 9999 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<audioSelect>>  =verify= argsMin=1 argsMax=9999 ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class audioSelect(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ ]
    cmndArgsLen = {'Min': 1, 'Max': 9999,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
             argsList: typing.Optional[list[str]]=None,  # CsArgs
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {}
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, argsList).isProblematic():
            return failed(cmndOutcome)
        cmndArgsSpecDict = self.cmndArgsSpec()
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  audioSelect rec|tts|sil-<ms> [label ...]: link <label>.mp3 and .length to that source. Named frames must have it. With no labels, every frame: the source where it exists, else the other one; a frame with neither plays nothing. Stale recordings are used, and reported. sil-<ms> (silence of <ms> milliseconds, written if needed) takes labels.
        #+end_org """)
        source = argsList[0]
        silenceMs = info.silenceMsOf(f"{source}.mp3")
        if source not in info.sources and silenceMs is None:
            b_io.eh.problem_usageError(f"Usage: audioSelect {'|'.join(info.sources)}|sil-<ms> [label ...]")
            return failed(cmndOutcome)
        labels = argsList[1:]
        if silenceMs is not None and not labels:
            b_io.eh.problem_usageError(f"audioSelect {source}: name the frames that play it")
            return failed(cmndOutcome)
        try:
            p, frames = framesFor(labels)
        except (ValueError, OSError) as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)
        allWell = True
        if silenceMs is not None:
            for frame in frames:
                reason = info.selectSilence(p.audioDir, frame.label, silenceMs)
                if reason:
                    b_io.eh.problem_usageError(f"{frame.label}: {reason}")
                    allWell = False
                    continue
                print(f"{frame.label:28} {'sil':8} {frame.label}.mp3 -> {source}.mp3")
            if not allWell:
                return failed(cmndOutcome)
            return cmndOutcome.set(opError=b.OpError.Success, opResults=None)
        for frame in frames:
            chosen = source if labels else info.preferred(p.audioDir, frame.label, source)
            if chosen is None:
                print(f"{frame.label:28} {'nothing':8} no rec- and no tts- audio")
                continue
            reason = info.select(p.audioDir, frame.label, chosen)
            if reason:
                b_io.eh.problem_usageError(f"{frame.label}: {reason}")
                allWell = False
                continue
            stale = " (stale: older than its narration)" if info.isStale(p.audioDir, chosen, frame) else ""
            print(f"{frame.label:28} {chosen:8} {frame.label}.mp3 -> {chosen}-{frame.label}.mp3{stale}")
        if not allWell:
            return failed(cmndOutcome)
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "audioReport" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "" :argsMin 0 :argsMax 9999 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<audioReport>>  =verify= argsMax=9999 ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class audioReport(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ ]
    cmndArgsLen = {'Min': 0, 'Max': 9999,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
             argsList: typing.Optional[list[str]]=None,  # CsArgs
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {}
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, argsList).isProblematic():
            return failed(cmndOutcome)
        cmndArgsSpecDict = self.cmndArgsSpec()
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  Per frame of the deck: what plays (rec, tts, sil: a silence), the tts and the recording (time; stale; a recording not in 192 kbps CBR, 48 kHz, mono), and the total time that plays by source; then the source labels not in the deck. Read-only.
        #+end_org """)
        try:
            p, deck, frames = deckFor(argsList)
        except (ValueError, OSError) as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)

        def sourceCell(source: str, frame: info.Frame) -> str:
            if not info.has(p.audioDir, source, frame.label):
                return "-"
            ms = info.lengthMs(info.path(p.audioDir, source, frame.label, "length"))
            cell = mmss(ms) if ms is not None else "?"
            return cell + (" stale" if info.isStale(p.audioDir, source, frame) else "")

        totals: typing.Dict[str, int] = collections.Counter()
        counts: typing.Dict[str, int] = collections.Counter()
        print(f"{'label':28} {'plays':8} {'tts':11} {'rec':11}")
        for frame in frames:
            plays = info.playing(p.audioDir, frame.label)
            counts[plays] += 1
            if plays in info.playable:
                totals[plays] += info.lengthMs(info.path(p.audioDir, None, frame.label, "length")) or 0
            notes = [] if frame.words else ["no narration"]
            recMp3 = info.path(p.audioDir, "rec", frame.label, "mp3")
            if recMp3.is_file():
                state = info.recState(p.audioDir, frame)
                notes += [f"rec {state}"] if state in ("placeholder", "new") else []
                notes += info.formatProblems(recMp3) if state != "placeholder" else []
            print(f"{frame.label:28} {plays:8} {sourceCell('tts', frame):11} {sourceCell('rec', frame):11} {', '.join(notes)}")
        playsStr = ", ".join(f"{source} {counts[source]} frames {mmss(totals[source])}" for source in info.playable)
        others = ", ".join(f"{kind} {n}" for kind, n in counts.items() if kind not in info.playable)
        print(f"plays: {playsStr}; total {mmss(sum(totals.values()))}" + (f"; {others}" if others else ""))
        if deck.hidden and not argsList:
            print(f"not in the deck (skipped): {' '.join(deck.hidden)}")
        if not argsList:
            spansReport(p, deck)
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


def spansReport(p: info.AudioParams, deck: info.Deck) -> None:
    """ Per span: frames, timeline, the track against it, and whether the HTML has these times. """
    spans, problems = info.spansOf(p, deck)
    hva = p.audioDir / info.spansHvaName
    html = info.revealHtmlOf(p)
    for span in spans:
        track = info.spanTrack(p.audioDir, span)
        trackMs = info.probeMs(track) if track.is_file() else None
        if trackMs is None:
            fit = f"no {span.src} yet"
        else:
            diff = trackMs - span.totalMs
            fit = f"{span.src} {mmss(trackMs)}" + ("" if abs(diff) < 1000 else
                                                     f" ({'longer' if diff > 0 else 'shorter'} by {abs(diff) / 1000:.1f} s)")
        print(f"span {span.id}: {len(span.labels)} frames {span.labels[0]}..{span.labels[-1]},"
              f" timeline {mmss(span.totalMs)}; {fit}")
    for problem in problems:
        print(f"  {problem}")
    if spans:
        current = hva.is_file() and hva.read_text() == info.spansHvaText(spans)
        if not current:
            print(f"spans: {hva.name} out of date: run audioBuild, then lcntBuild cur")
        elif not html.is_file():
            print(f"spans: no {html.relative_to(p.docDir)} built yet")
        elif hva.stat().st_mtime > html.stat().st_mtime:
            print(f"spans: HTML rebuild needed ({hva.name} newer than {html.relative_to(p.docDir)}: lcntBuild cur)")


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "recordCmnds" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "" :argsMin 0 :argsMax 9999 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<recordCmnds>>  =verify= argsMax=9999 ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class recordCmnds(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ ]
    cmndArgsLen = {'Min': 0, 'Max': 9999,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
             argsList: typing.Optional[list[str]]=None,  # CsArgs
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {}
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, argsList).isProblematic():
            return failed(cmndOutcome)
        cmndArgsSpecDict = self.cmndArgsSpec()
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  Print, per frame with narration, the recordFrame command that records it, with the state of its recording (none, placeholder, new, recorded, stale). Runs nothing.
        #+end_org """)
        try:
            p, frames = framesFor(argsList)
        except (ValueError, OSError) as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)
        spcs = spcsCmnd(p)
        for frame in frames:
            if frame.words:
                print(f"{spcs} -i recordFrame {frame.label:28} # {info.recState(p.audioDir, frame)}")
        print(f"{spcs} -i audioBuild      # finalizes the new ones and selects them")
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "recordFrame" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "" :argsMin 1 :argsMax 1 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<recordFrame>>  =verify= argsMin=1 argsMax=1 ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class recordFrame(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ ]
    cmndArgsLen = {'Min': 1, 'Max': 1,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
             argsList: typing.Optional[list[str]]=None,  # CsArgs
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {}
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, argsList).isProblematic():
            return failed(cmndOutcome)
        cmndArgsSpecDict = self.cmndArgsSpec()
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  Record one frame: make its rec-<label>.mp3 when there is none (0.5 s of silence, in the recording format), print the path of its <label>.narr and the export settings, and open the mp3 in audacity. Export over the same file; audioBuild then finalizes and selects it.
        #+end_org """)
        if not argsList or len(argsList) != 1:
            b_io.eh.problem_usageError("one frame label (recordCmnds lists them)")
            return failed(cmndOutcome)
        try:
            p, frames = framesFor(argsList)
        except (ValueError, OSError) as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)
        frame = frames[0]
        if not frame.words:
            b_io.eh.problem_usageError(f"{frame.label} has no narration (pnote)")
            return failed(cmndOutcome)
        mp3 = info.path(p.audioDir, "rec", frame.label, "mp3")
        made = not mp3.is_file()
        if made:
            for ext in ("length", "textHash"):      # of a recording deleted by hand: they would select silence
                leftover = info.path(p.audioDir, "rec", frame.label, ext)
                if leftover.exists() or leftover.is_symlink():
                    info.remove(leftover)
            reason = info.placeholderWrite(mp3)
            if reason:
                b_io.eh.problem_usageError(f"{mp3}: {reason}")
                return failed(cmndOutcome)
            info.selectIfUnset(p.audioDir, frame.label)      # a link to the deleted recording: back to tts
        narr = info.path(p.audioDir, None, frame.label, "narr")
        if not narr.is_file():
            info.writeText(narr, frame.narration + "\n")
        print(f"narration: {narr}")
        print(f"recording: {mp3}  # {'made: 0.5 s of silence' if made else info.recState(p.audioDir, frame)}")
        preset = info.audacityExportPreset(p.audioDir)
        print("audacity:  R records after what is there (Ctrl+A Delete first to start over), Space stops;")
        if preset is None:
            print("           Ctrl+Shift+E, Enter, Yes: exported over the same file (MP3 192 kbps CBR, preset);")
        else:
            print(f"           not preset ({preset}):")
            print("           Ctrl+Shift+E into this directory: MP3, Constant, 192 kbps, Mono, 48000 Hz, Yes;")
        print("           then close without saving the project")
        print(f"then:      {spcsCmnd(p)} -i audioBuild")
        reason = info.audacityStart(mp3)
        if reason:
            print(f"audacity not started ({reason}): audacity {mp3}")
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "recFinalize" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "" :argsMin 0 :argsMax 9999 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<recFinalize>>  =verify= argsMax=9999 ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class recFinalize(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ ]
    cmndArgsLen = {'Min': 0, 'Max': 9999,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
             argsList: typing.Optional[list[str]]=None,  # CsArgs
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {}
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, argsList).isProblematic():
            return failed(cmndOutcome)
        cmndArgsSpecDict = self.cmndArgsSpec()
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  For each recording rec-<label>.mp3 (the original): its .length when missing or older, and its .textHash. A new or replaced recording (another audio hash) is marked as made from the narration as it is now ('recorded'); an unchanged one keeps its mark ('current', maybe stale). Also reports a format other than 192 kbps CBR, 48 kHz, mono. Selects nothing.
        #+end_org """)
        try:
            p, frames = framesFor(argsList)
        except (ValueError, OSError) as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)
        allWell = True
        for frame in frames:
            state, detail = info.recFinalizeOne(p.audioDir, frame)
            if state == "skipped" and not argsList:
                continue
            print(f"{frame.label:28} {state:10} {detail or ''}")
            allWell = allWell and state != "failed"
        if not allWell:
            return failed(cmndOutcome)
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "recImport" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "" :argsMin 0 :argsMax 9999 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<recImport>>  =verify= argsMax=9999 ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class recImport(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ ]
    cmndArgsLen = {'Min': 0, 'Max': 9999,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
             argsList: typing.Optional[list[str]]=None,  # CsArgs
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {}
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, argsList).isProblematic():
            return failed(cmndOutcome)
        cmndArgsSpecDict = self.cmndArgsSpec()
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  Once, for a document of mmUniteAudio.sh: each real <label>.wav (not its 1 s silence placeholder) into rec-<label>.mp3 (192 kbps CBR, 48 kHz, mono) with its .length and .textHash (taken as made from the narration as it is now), the old derived <label>.mp3 and <label>.length removed, and the recording selected. The wavs are left for you to remove.
        #+end_org """)
        try:
            p, frames = framesFor(argsList)
        except (ValueError, OSError) as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)
        allWell = True
        for frame in frames:
            state, detail = info.recImportOne(p.audioDir, frame)
            if state == "skipped" and detail == "no wav" and not argsList:
                continue
            print(f"{frame.label:28} {state:10} {detail or ''}")
            if state == "failed":
                allWell = False
            elif state == "imported":
                reason = info.select(p.audioDir, frame.label, "rec")
                if reason:
                    b_io.eh.problem_usageError(f"{frame.label}: {reason}")
                    allWell = False
        if not allWell:
            return failed(cmndOutcome)
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "audioBuild" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "" :argsMin 0 :argsMax 0 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<audioBuild>>  =verify= ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class audioBuild(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ ]
    cmndArgsLen = {'Min': 0, 'Max': 0,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {}
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, None).isProblematic():
            return failed(cmndOutcome)
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  All of it, incrementally, for the build: the programs are checked, then recFinalize (a new recording is selected), ttsGenerate (a frame playing nothing is linked), and narrationsExtract, and the spans' start times (audioSpans.hva; when they change, the HTML needs lcntBuild cur). Ends with one line, 'audioBuild: ok ...' or 'audioBuild: fail ...', which the build reads (a failed command still exits 0).
        #+end_org """)
        try:
            p, deck, frames = deckFor(None)
        except (ValueError, OSError) as err:
            b_io.eh.problem_usageError(str(err))
            print(f"audioBuild: fail {err}")
            return failed(cmndOutcome)
        missing = info.missingPrograms(needTts=any(frame.words for frame in frames))
        if missing:
            print(f"audioBuild: fail missing {'; '.join(missing)}")
            return failed(cmndOutcome)
        problems = []
        for frame in frames:
            state, detail = info.recFinalizeOne(p.audioDir, frame)
            if state == "failed":
                problems.append(f"{frame.label}: {detail}")
            elif state == "recorded":
                reason = info.select(p.audioDir, frame.label, "rec")
                print(f"{frame.label:28} {'recorded':10} {detail or ''}" + (f" -- {reason}" if reason else ", selected"))
        lexicon = info.lexiconOf(p.audioDir)
        generated = 0
        for frame in frames:
            state, detail = info.ttsGenerateOne(p.audioDir, frame, p.voice, lexicon)
            if state == "failed":
                problems.append(f"{frame.label}: {detail}")
                continue
            if state == "generated":
                generated += 1
                print(f"{frame.label:28} {'tts':10} {detail or ''}")
            info.selectIfUnset(p.audioDir, frame.label)
        written, _ = info.narrationsWrite(p.audioDir, frames)
        counts: typing.Dict[str, int] = collections.Counter()
        silent = []
        for frame in frames:
            plays = info.playing(p.audioDir, frame.label)
            counts[plays] += 1
            if frame.words and plays not in info.playable:
                silent.append(frame.label)
        spans, spanProblems = info.spansOf(p, deck)
        problems += spanProblems
        spansHva = info.spansHvaWrite(p.audioDir, spans)
        for span in spans:
            track = info.spanTrack(p.audioDir, span)
            print(f"span {span.id:23} {len(span.labels)} frames, timeline {mmss(span.totalMs)}, track {span.src}"
                  + ("" if track.is_file() else " (not there yet)"))
        for problem in problems:
            print(f"  {problem}")
        if silent:
            print(f"  narrated but playing nothing: {' '.join(silent)}")
        if spansHva in ("written", "removed"):
            print(f"  spans: {info.spansHvaName} {spansHva}: HTML rebuild needed (lcntBuild cur)")
        verdict = "fail" if problems or silent else "ok"
        print(f"audioBuild: {verdict} frames={len(frames)} rec={counts['rec']} tts={counts['tts']}"
              + (f" sil={counts['sil']}" if counts['sil'] else "")
              + f" none={len(frames) - sum(counts[each] for each in info.playable)} ttsGenerated={generated} narrWritten={written}"
              + (f" hidden={len(deck.hidden)}" if deck.hidden else "")
              + (f" spans={len(spans)}" if spans or spanProblems else "")
              + (" htmlRebuild=needed" if spansHva in ("written", "removed") else ""))
        if verdict == "fail":
            return failed(cmndOutcome)
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "audioSpanTimeline" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "" :argsMin 0 :argsMax 1 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<audioSpanTimeline>>  =verify= argsMax=1 ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class audioSpanTimeline(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ ]
    cmndArgsLen = {'Min': 0, 'Max': 1,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
             argsList: typing.Optional[list[str]]=None,  # CsArgs
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {}
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, argsList).isProblematic():
            return failed(cmndOutcome)
        cmndArgsSpecDict = self.cmndArgsSpec()
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  audioSpanTimeline <id>: the timeline to produce the span track (:audioSpanSrc, or span-<id>.mp3) against (music or narration): each frame's start, its voice-over and the gap after it, and the total. With no id, the spans of the deck. Read-only.
        #+end_org """)
        try:
            p, deck, _ = deckFor(None)
        except (ValueError, OSError) as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)
        spans, problems = info.spansOf(p, deck)
        for problem in problems:
            print(f"  {problem}")
        if not argsList:
            for span in spans:
                print(f"{span.id:24} {len(span.labels)} frames {span.labels[0]}..{span.labels[-1]}, timeline {mmss(span.totalMs)}")
            if not spans and not problems:
                print('no spans: mark frames with :audioSpan "<id>" in their frame dblock')
            return cmndOutcome.set(opError=b.OpError.Success, opResults=None)
        span = next((each for each in spans if each.id == argsList[0]), None)
        if span is None:
            b_io.eh.problem_usageError(f"no usable span {argsList[0]} (spans: {' '.join(each.id for each in spans) or 'none'})")
            return failed(cmndOutcome)
        track = info.spanTrack(p.audioDir, span)
        print(f"span {span.id}: track {span.src}"
              f" ({'present, ' + mmss(info.probeMs(track) or 0) if track.is_file() else 'not made yet'});"
              f" advance {span.advanceMs} ms after each voice-over ({info.revealJsTail.name})")
        print(f"{'label':28} {'start':>9} {'voice':>8} {'gap':>6} {'end':>9}")
        for label, start, ms in zip(span.labels, span.startsMs, span.durationsMs):
            print(f"{label:28} {start / 1000:9.3f} {ms / 1000:8.3f} {span.advanceMs / 1000:6.3f} {(start + ms) / 1000:9.3f}")
        print(f"total {span.totalMs / 1000:.3f} s ({mmss(span.totalMs)}): from the first frame's start to the end of the last voice-over")
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "silence" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "" :argsMin 1 :argsMax 9999 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<silence>>  =verify= argsMin=1 argsMax=9999 ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class silence(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ ]
    cmndArgsLen = {'Min': 1, 'Max': 9999,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
             argsList: typing.Optional[list[str]]=None,  # CsArgs
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {}
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, argsList).isProblematic():
            return failed(cmndOutcome)
        cmndArgsSpecDict = self.cmndArgsSpec()
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  silence <ms> ...: write sil-<ms>.mp3 (silence, in the recordings' format) and sil-<ms>.length, for each duration in milliseconds; kept when already there. A frame plays one with audioSelect sil-<ms> <label> (e.g. a frame under a span track that has no voice-over of its own). Needs no disposition.gened.
        #+end_org """)
        if any(not each.isdigit() or int(each) == 0 for each in argsList):
            b_io.eh.problem_usageError(f"silence: milliseconds, as positive integers: {' '.join(argsList)}")
            return failed(cmndOutcome)
        try:
            p = info.paramsFromPlantPath()
        except (ValueError, OSError) as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)
        missing = info.missingPrograms(needTts=False)
        if missing:
            b_io.eh.problem_usageError(f"missing {'; '.join(missing)}")
            return failed(cmndOutcome)
        allWell = True
        for each in argsList:
            ms = int(each)
            state, detail = info.silenceWrite(p.audioDir, ms)
            if state == "failed":
                b_io.eh.problem_usageError(f"sil-{ms}: {detail}")
                allWell = False
                continue
            print(f"{info.silencePath(p.audioDir, ms, 'mp3').name:20} {state}" + (f" ({detail})" if detail else ""))
        if not allWell:
            return failed(cmndOutcome)
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "ttsClean" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "" :argsMin 0 :argsMax 9999 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<ttsClean>>  =verify= argsMax=9999 ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class ttsClean(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ ]
    cmndArgsLen = {'Min': 0, 'Max': 9999,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
             argsList: typing.Optional[list[str]]=None,  # CsArgs
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {}
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, argsList).isProblematic():
            return failed(cmndOutcome)
        cmndArgsSpecDict = self.cmndArgsSpec()
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  Delete what ttsGenerate makes again: tts-<label>.*, the .length links to them, dangling .length links, leftovers and __pycache__ (with labels: those frames' tts and .length links only). Kept: recordings, every <label>.mp3 link (git keeps them; one to tts dangles until ttsGenerate), audioProc.spcs, .gitignore, ttsLexicon.
        #+end_org """)
        try:
            p, frames = framesFor(argsList)
        except (ValueError, OSError) as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)
        found = info.ttsCleanPaths(p.audioDir, [frame.label for frame in frames] if argsList else None)
        allWell = removeAll(found)
        print(f"{len(found)} removed; ttsGenerate makes them again")
        if not allWell:
            return failed(cmndOutcome)
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "audioClean" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "" :argsMin 0 :argsMax 0 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<audioClean>>  =verify= ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class audioClean(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ ]
    cmndArgsLen = {'Min': 0, 'Max': 0,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {}
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, None).isProblematic():
            return failed(cmndOutcome)
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  Delete all that audioBuild makes again: what ttsClean deletes, the .narr files, narrations.txt and every .length. Also the silences (sil-*: audioBuild writes again those that frames link to). Kept: rec-<label>.mp3, rec-<label>.textHash, every <label>.mp3 link, the planted files. Needs no disposition.gened.
        #+end_org """)
        try:
            p = info.paramsFromPlantPath()
        except (ValueError, OSError) as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)
        found = info.audioCleanPaths(p.audioDir)
        allWell = removeAll(found)
        print(f"{len(found)} removed; audioBuild makes them again")
        if not allWell:
            return failed(cmndOutcome)
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "audioOrphans" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "clean" :argsMin 0 :argsMax 0 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<audioOrphans>>  =verify= parsOpt=clean ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class audioOrphans(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ 'clean', ]
    cmndArgsLen = {'Min': 0, 'Max': 0,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
             clean: typing.Optional[str]=None,  # Cs Optional Param
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {'clean': clean, }
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, None).isProblematic():
            return failed(cmndOutcome)
        clean = csParam.mappedValue('clean', clean)
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  The frame files of labels that are not in the deck (a frame renamed or removed), by label. --clean=tts deletes the orphans' tts files, .narr, .length and links to tts; recordings (rec-*) and wavs are only listed, never deleted.
        #+end_org """)
        if clean not in (None, "tts"):
            b_io.eh.problem_usageError(f"--clean must be tts, not {clean}")
            return failed(cmndOutcome)
        try:
            p, deck, frames = deckFor(None)
        except (ValueError, OSError) as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)
        orphans = info.orphanPaths(p.audioDir, {frame.label for frame in frames})
        allWell = True
        for label, paths in orphans.items():
            print(f"{label:28} {' '.join(each.name for each in paths)}")
            if clean == "tts":
                allWell = removeAll([each for each in paths if info.isTtsOwned(each)]) and allWell
        print(f"{len(orphans)} labels not in the deck" + ("; tts orphans removed, recordings kept" if clean and orphans else ""))
        if not allWell:
            return failed(cmndOutcome)
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "audioPlant" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "" :argsMin 1 :argsMax 1 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<audioPlant>>  =verify= argsMin=1 argsMax=1 ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class audioPlant(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ ]
    cmndArgsLen = {'Min': 1, 'Max': 1,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
             argsList: typing.Optional[list[str]]=None,  # CsArgs
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {}
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, argsList).isProblematic():
            return failed(cmndOutcome)
        cmndArgsSpecDict = self.cmndArgsSpec()
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  audioPlant <docDir>: <docDir>/audio/ with audioProc.spcs, .gitignore (git keeps the recordings and the links, not what is made again) and an empty ttsLexicon. A file already there is left alone.
        #+end_org """)
        docDir = pathlib.Path(argsList[0]).absolute()
        if not (docDir / "LCNT-INFO").is_dir():
            b_io.eh.problem_usageError(f"{docDir} is not an LCNT document (no LCNT-INFO)")
            return failed(cmndOutcome)
        audioDir = docDir / "audio"
        audioDir.mkdir(exist_ok=True)
        for name, text, mode in ((info.spcsName, info.spcsTemplate, 0o775),
                                 (".gitignore", info.gitignoreTemplate, 0o664),
                                 (info.lexiconName, info.lexiconTemplate, 0o664),
                                 (lcntCaption.lexiconName, lcntCaption.lexiconTemplate, 0o664)):
            target = audioDir / name
            if target.exists():
                print(f"{target} -- in place")
                continue
            target.write_text(text)
            target.chmod(mode)
            print(f"{target} -- planted")
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


def examples_csu(planted: bool = True) -> None:
    """ The menu of audioProc.spcs (planted), or of the seed itself (how to plant). """
    cmnd = cs.examples.cmndEnter
    literal = cs.examples.execInsert
    if not planted:
        cs.examples.menuChapter('*Plant audio/ in an LCNT document*')
        cmnd('audioPlant', args=".", comment=" # in the document's directory: audio/audioProc.spcs, .gitignore, ttsLexicon, captionLexicon")
        return
    cs.examples.menuChapter('*All of it (the build runs it after the frame images)*')
    cmnd('audioBuild', comment=" # recFinalize, ttsGenerate, narrationsExtract; ends with audioBuild: ok|fail")
    literal("(cd .. && lcntProc.sh -i beamerDerivedFullBuild)   # the frames: ../disposition.gened")
    cs.examples.menuChapter('*Narration (the pnote of each frame of the deck)*')
    cmnd('narrationList', comment=" # frames, words, estimated time; source labels not in the deck")
    cmnd('narrationText', args="<label>", comment=" # what tts speaks for one frame")
    cmnd('narrationsExtract', comment=" # <label>.narr and narrations.txt, for a tele-prompter")
    literal("emacs ttsLexicon   # term = how to say it")
    cs.examples.menuChapter('*Text-to-speech: tts-<label>.**')
    cmnd('ttsGenerate', comment=" # changed frames only; links frames that play nothing")
    cmnd('ttsGenerate', args="<label>", comment=" # one frame")
    cs.examples.menuChapter('*Recordings: rec-<label>.mp3, the original*')
    cmnd('recordCmnds', comment=" # the recordFrame command of each frame, with its state")
    cmnd('recordFrame', args="<label>", comment=" # silent rec-<label>.mp3 if none, the .narr path, audacity")
    cmnd('recFinalize', comment=" # .length and .textHash; a new recording is marked current")
    cmnd('recImport', comment=" # once, from mmUniteAudio.sh's <label>.wav")
    cs.examples.menuChapter('*What plays: <label>.mp3 -> rec-, tts- or sil-*')
    cmnd('audioSelect', args="rec", comment=" # recordings where there are some, tts elsewhere")
    cmnd('audioSelect', args="tts", comment=" # tts everywhere")
    cmnd('audioSelect', args="rec <label>", comment=" # one frame")
    cmnd('silence', args="24736", comment=" # sil-24736.mp3 and .length: silence in milliseconds")
    cmnd('audioSelect', args="sil-24736 <label>", comment=" # a frame plays that silence (e.g. under a span track)")
    cmnd('audioReport', comment=" # per frame: plays, tts, rec, stale, format; total time; spans")
    literal("ls -l *.mp3")
    cs.examples.menuChapter('*Span tracks: :audioSpanSrc (or span-<id>.mp3) over frames marked :audioSpan*')
    cmnd('audioSpanTimeline', comment=" # the spans of the deck")
    cmnd('audioSpanTimeline', args="<id>", comment=" # each frame's start: the timeline to make the span's track against")
    cs.examples.menuChapter('*Cleaning (recordings and the <label>.mp3 links are always kept)*')
    cmnd('ttsClean', comment=" # what ttsGenerate makes again")
    cmnd('ttsClean', args="<label>", comment=" # one frame's tts")
    cmnd('audioClean', comment=" # all that audioBuild makes again")
    cmnd('audioOrphans', comment=" # files of labels no longer in the deck")
    cmnd('audioOrphans', pars=collections.OrderedDict([('clean', 'tts')]), comment=" # and delete their tts")


####+BEGIN: b:py3:cs:framework/endOfFile :basedOn "classification"
""" #+begin_org
* [[elisp:(org-cycle)][| *End-Of-Editable-Text* |]] :: emacs and org variables and control parameters
#+end_org """

#+STARTUP: showall

### local variables:
### no-byte-compile: t
### end:
####+END:
