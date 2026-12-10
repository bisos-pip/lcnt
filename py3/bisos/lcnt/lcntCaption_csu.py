# -*- coding: utf-8 -*-
""" #+begin_org
* *[[elisp:(org-cycle)][| Particulars |]]* :: The captions of an LCNT video: Whisper's transcript, the deck's frames in it, WebVTT, embedding
** This File: /bisos/git/bxRepos/bisos-pip/lcnt/py3/bisos/lcnt/lcntCaption_csu.py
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
csInfo['version'] = '202612030001'
csInfo['status']  = 'inDev'
csInfo['panel'] = 'lcntCaption_csu-Panel.org'
csInfo['groupingType'] = 'IcmGroupingType-pkged'
csInfo['cmndParts'] = 'IcmCmndParts[common] IcmCmndParts[param]'
####+END:

""" #+begin_org
* [[elisp:(org-cycle)][| ~Description~ |]] :: Captions, among the commands of <docDir>/audio/audioProc.spcs
The captions of a video of the deck (a recording of the Reveal deck playing, say) are what was said:
| =<video>.whisper.json= | captionTranscribe: Whisper's transcript, word timestamps (minutes; made once)  |
| =<video>.vtt=          | captionVtt: one-line cues, a NOTE naming each frame; edit it in subed, then embed |
| =<video>-captioned.mp4= | captionEmbed: the video and sound copied, the .vtt as a soft subtitle stream  |
captionFrames locates each deck frame in the transcript by its pnote, and prints the words of a frame
(a screencast's, to put in its pnote). audio/captionLexicon writes Whisper's words as they should be, and
is Whisper's vocabulary. captionVtt overwrites the .vtt: hand edits are kept only by not rerunning it.
The engine is installed by whisper-sbom.pcs; the library is lcntCaption.
** Status: In development
#+end_org """

####+BEGIN: b:py3:cs:framework/imports :basedOn "classification"
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CsFrmWrk   [[elisp:(outline-show-subtree+toggle)][||]] *Imports* =Based on Classification=cs-u=
#+end_org """
from bisos import b  # noqa: E402
from bisos.b import cs
from bisos.b import b_io

import collections
####+END:

import pathlib
import subprocess
import typing

from bisos.lcnt import lcntAudio_seedInfo as audioInfo
from bisos.lcnt import lcntCaption as info


def commonParamsSpecify(
        csParams: cs.param.CmndParamDict,
) -> None:
    csParams.parDictAdd(
        parName='force',
        parDescription="captionTranscribe: redo an existing transcript; captionVtt: overwrite an existing .vtt.",
        parDataType=None,
        parDefault=None,
        parChoices=[],
        argparseShortOpt=None,
        argparseLongOpt='--force',
    )


def videoOf(arg: str) -> pathlib.Path:
    """ The video argument, as given (relative to the current directory). Raises ValueError. """
    video = pathlib.Path(arg).absolute()
    if not video.is_file():
        raise ValueError(f"no such video: {video}")
    return video


def spansFor(video: pathlib.Path) -> typing.Tuple[audioInfo.AudioParams, typing.List[info.Word],
                                                   typing.List[info.FrameSpan]]:
    """ The plant's params, the transcript's words, and the deck's frames in them. Raises ValueError, OSError. """
    p = audioInfo.paramsFromPlantPath()
    deck = audioInfo.deckOf(p)
    if not info.transcriptPath(video).exists():
        raise ValueError(f"no transcript {info.transcriptPath(video).name}: run captionTranscribe first")
    words = info.wordsOf(video)
    return p, words, info.frameSpans(p.docDir, deck.frames, words)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "captionTranscribe" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "force" :argsMin 1 :argsMax 1 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<captionTranscribe>>  =verify= parsOpt=force argsMin=1 argsMax=1 ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class captionTranscribe(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ 'force' ]
    cmndArgsLen = {'Min': 1, 'Max': 1,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
             force: typing.Optional[str]=None,  # Cs Optional Param
             argsList: typing.Optional[list[str]]=None,  # CsArgs
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {'force': force}
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, argsList).isProblematic():
            return failed(cmndOutcome)
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  Whisper's transcript of the video, word timestamps, as <video>.whisper.json.
Kept: rerun only with --force=t (after adding to captionLexicon, say). Minutes: the whole video, on the CPU.
        #+end_org """)
        try:
            video = videoOf(argsList[0])
            p = audioInfo.paramsFromPlantPath()
        except ValueError as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)
        out = info.transcriptPath(video)
        if out.exists() and force != "t":
            print(f"{out.name} -- in place (--force=t to redo)")
            return cmndOutcome.set(opError=b.OpError.Success, opResults=None)
        problem = info.transcribe(video, info.promptOf(info.lexiconOf(p.audioDir)))
        if problem:
            b_io.eh.problem_usageError(problem)
            return failed(cmndOutcome)
        print(f"{out} -- written")
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "captionFrames" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "" :argsMin 1 :argsMax 9999 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<captionFrames>>  =verify= argsMin=1 argsMax=9999 ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class captionFrames(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [  ]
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
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  Where each deck frame is in the video, and how much of its pnote was heard.
With labels after the video: the words of those frames, as said (a screencast's, for its pnote).
        #+end_org """)
        try:
            video = videoOf(argsList[0])
            p, words, spans = spansFor(video)
        except (ValueError, OSError) as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)
        labels = argsList[1:]
        if labels:
            known = {span.label: span for span in spans}
            unknown = [label for label in labels if label not in known]
            if unknown:
                b_io.eh.problem_usageError(f"not frame labels of the deck: {' '.join(unknown)}")
                return failed(cmndOutcome)
            lexicon = info.lexiconOf(p.audioDir)
            for label in labels:
                span = known[label]
                stretch = words[span.first:span.last + 1] if span.heard else []
                where = f"{info.mmss(stretch[0].start)}--{info.mmss(stretch[-1].end)}" if stretch else "not found"
                print(f"* {label} ({where})\n")
                print(info.paragraphsOf(stretch, lexicon) + "\n")
            return cmndOutcome.set(opError=b.OpError.Success, opResults=None)
        print(f"{'frame':34} {'start':>6} {'heard':>6} {'pnote':>6} {'matched':>8}")
        for span in spans:
            start = info.mmss(words[span.first].start) if span.heard else "-"
            kind = "video" if span.isVideo else (f"{100 * span.matched // span.pnoteWords}%" if span.pnoteWords else "-")
            flag = "" if span.isVideo or not span.pnoteWords or span.matched >= span.pnoteWords // 2 else "  <- check"
            print(f"{span.label:34} {start:>6} {span.heard:6} {span.pnoteWords:6} {kind:>8}{flag}")
        print(f"words: {len(words)}; frames located: {sum(1 for s in spans if s.anchored)} of {len(spans)}")
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "captionVtt" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "force" :argsMin 1 :argsMax 1 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<captionVtt>>  =verify= parsOpt=force argsMin=1 argsMax=1 ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class captionVtt(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [ 'force' ]
    cmndArgsLen = {'Min': 1, 'Max': 1,}

    @cs.track(fnLoc=True, fnEntry=True, fnExit=True)
    def cmnd(self,
             rtInv: cs.RtInvoker,
             cmndOutcome: b.op.Outcome,
             force: typing.Optional[str]=None,  # Cs Optional Param
             argsList: typing.Optional[list[str]]=None,  # CsArgs
    ) -> b.op.Outcome:

        failed = b_io.eh.badOutcome
        callParamsDict = {'force': force}
        if self.invocationValidate(rtInv, cmndOutcome, callParamsDict, argsList).isProblematic():
            return failed(cmndOutcome)
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  <video>.vtt from the transcript: one-line cues per frame, a NOTE naming each frame.
An existing .vtt (perhaps edited in subed) is kept unless --force=t.
        #+end_org """)
        try:
            video = videoOf(argsList[0])
            p, words, spans = spansFor(video)
        except (ValueError, OSError) as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)
        out = info.vttPath(video)
        if out.exists() and force != "t":
            print(f"{out.name} -- in place, perhaps edited (--force=t to overwrite)")
            return cmndOutcome.set(opError=b.OpError.Success, opResults=None)
        text, count = info.vttOf(spans, words, info.lexiconOf(p.audioDir))
        out.write_text(text)
        unheard = [span.label for span in spans if not span.heard]
        print(f"{out} -- {count} cues")
        if unheard:
            print(f"no words heard for: {' '.join(unheard)}")
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


####+BEGIN: b:py3:cs:cmnd/classHead :cmndName "captionEmbed" :extent "verify" :ro "cli" :comment "" :parsMand "" :parsOpt "" :argsMin 1 :argsMax 1 :pyInv ""
""" #+begin_org
*  _[[elisp:(blee:menu-sel:outline:popupMenu)][±]]_ _[[elisp:(blee:menu-sel:navigation:popupMenu)][Ξ]]_ [[elisp:(outline-show-branches+toggle)][|=]] [[elisp:(bx:orgm:indirectBufOther)][|>]] *[[elisp:(blee:ppmm:org-mode-toggle)][|N]]*  CmndSvc-   [[elisp:(outline-show-subtree+toggle)][||]] <<captionEmbed>>  =verify= argsMin=1 argsMax=1 ro=cli   [[elisp:(org-cycle)][| ]]
#+end_org """
class captionEmbed(cs.Cmnd):
    cmndParamsMandatory = [ ]
    cmndParamsOptional = [  ]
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
####+END:
        self.cmndDocStr(f""" #+begin_org
** [[elisp:(org-cycle)][| *CmndDesc:* | ]]  <video>-captioned.mp4: the video and sound copied, <video>.vtt as a soft English subtitle stream.
        #+end_org """)
        try:
            video = videoOf(argsList[0])
        except ValueError as err:
            b_io.eh.problem_usageError(str(err))
            return failed(cmndOutcome)
        vtt = info.vttPath(video)
        if not vtt.exists():
            b_io.eh.problem_usageError(f"no {vtt.name}: run captionVtt first")
            return failed(cmndOutcome)
        out = info.captionedPath(video)
        if subprocess.run(info.embedArgv(video, vtt, out)).returncode != 0:
            b_io.eh.problem_usageError(f"ffmpeg could not write {out}")
            return failed(cmndOutcome)
        print(f"{out} -- written")
        return cmndOutcome.set(opError=b.OpError.Success, opResults=None)


def examples_csu() -> None:
    """ The caption commands, in the menu of audioProc.spcs. """
    cmnd = cs.examples.cmndEnter
    literal = cs.examples.execInsert
    video = "../video/<video>.mp4"
    cs.examples.menuChapter('*Captions of a video of the deck (what was said; whisper-sbom.pcs installs Whisper)*')
    literal(f"emacs {info.lexiconName}   # heard = written, and terms Whisper should expect")
    cmnd('captionTranscribe', args=video, comment=" # <video>.whisper.json, once (minutes)")
    cmnd('captionFrames', args=video, comment=" # each frame's start and how much of its pnote was heard")
    cmnd('captionFrames', args=f"{video} <label>", comment=" # a frame's words as said (a screencast's, for its pnote)")
    cmnd('captionVtt', args=video, comment=" # <video>.vtt; kept once there (edit in subed)")
    cmnd('captionVtt', args=video, pars=collections.OrderedDict([('force', 't')]), comment=" # overwrite it")
    cmnd('captionEmbed', args=video, comment=" # <video>-captioned.mp4, soft subtitles")
    literal(f"mpv {video.replace('.mp4', '-captioned.mp4')}   # v toggles the subtitles")


####+BEGIN: b:py3:cs:framework/endOfFile :basedOn "classification"
""" #+begin_org
* [[elisp:(org-cycle)][| *End-Of-Editable-Text* |]] :: emacs and org variables and control parameters
#+end_org """

#+STARTUP: showall

### local variables:
### no-byte-compile: t
### end:
####+END:
