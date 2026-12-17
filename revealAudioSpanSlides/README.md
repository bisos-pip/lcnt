# RevealAudioSpanSlides

A [reveal.js](https://revealjs.com) plugin that plays a sound track continuously across a span of
consecutive slides, superimposed on whatever else plays, typically the per-slide voice-overs of
[RevealAudioSlideshow](https://github.com/rajgoel/reveal.js-plugins/tree/master/audio-slideshow).

RevealAudioSlideshow plays one clip per slide, so a sound cannot continue from one slide to the next.
A span track can: background music under the narration, or one narration recorded across several
slides. The plugin does not know which: fades, volume and mixing belong to the track.

## Markup

On each `<section>` of a span:

| Attribute                     | Where                    | Value                                          |
|-------------------------------|--------------------------|------------------------------------------------|
| `data-audio-span="<id>"`        | every slide of the span  | the span's name, unique in the deck            |
| `data-audio-span-src="<url>"`   | at least one slide       | the track                                      |
| `data-audio-span-start="<sec>"` | every slide of the span  | seconds into the track where this slide begins |

```html
<section data-audio-src="audio/intro1.mp3"
         data-audio-span="intro" data-audio-span-src="audio/music.mp3" data-audio-span-start="0">...</section>
<section data-audio-src="audio/intro2.mp3" data-audio-span="intro" data-audio-span-start="14.2">...</section>
<section data-audio-src="audio/intro3.mp3" data-audio-span="intro" data-audio-span-start="31.7">...</section>
```

A span's slides must be consecutive; the starts are numbers >= 0 that never decrease along the span.
A broken span is disabled with a console warning; the rest of the deck works.

## Setup

```html
<script src="plugin/audio-span-slides/plugin.js"></script>
<script>
  Reveal.initialize({
    audioSpan: { /* options, all optional */ },
    plugins: [ RevealAudioSlideshow, RevealAudioSpanSlides ],
  });
</script>
```

| Option            | Default  | Meaning                                                                  |
|-------------------|----------|--------------------------------------------------------------------------|
| `resyncThreshold` | `0.3`    | seconds of drift tolerated at a slide change before the track is moved   |
| `follow`          | `'auto'` | what says the deck is playing: `'audioSlideshow'`, `'autoSlide'`, `'none'`, `'auto'` |
| `debug`           | `false`  | log each decision to the console                                         |

## Behaviour

- Entering a span starts its track at the start of the slide entered; within the span the track plays
  on, unaffected by slide changes; leaving the span stops it.
- Navigation (arrow keys, menu, overview, going back) moves the track to the start of the slide landed
  on: where uninterrupted play would have been when that slide began. At each slide change during
  normal play, drift beyond `resyncThreshold` is corrected the same way.
- The track plays to its end. If it ends before the span does, the rest of the span is silent; if the
  span ends first, the track stops. Fitting the track to the span is the producer's job.
- Fragments are ignored. In print mode (`?print-pdf`) the plugin does nothing.

The track plays while the deck plays (`follow`):

- `'audioSlideshow'`: while one of RevealAudioSlideshow's clips plays. The gap after a clip, before the
  next slide, is not a pause; a pause counts when no clip starts again within 0.3 s, and a clip's end
  counts as a stop when nothing follows within its advance plus 1 s (the last slide, or
  `data-audio-advance="-1"`).
- `'autoSlide'`: while reveal.js's own auto-slide runs.
- `'none'`: whenever a span's slide is shown.
- `'auto'`: `'audioSlideshow'` when that plugin is registered, else `'autoSlide'` when `autoSlide` is
  set, else `'none'`.

In every mode, reveal.js's own pause (the `B` key) pauses the track. Browsers refuse to play sound before
the viewer's first click or key press; the plugin then starts the track on that first interaction.

`Reveal.getPlugin('audio-span-slides').state()` returns what the plugin is doing (for tests and debugging).

## Demo and test

```sh
test/makeAudio.sh     # generates the tones the demo and the test use (needs ffmpeg)
```

- `demo/index.html`: voice-overs with a span track over three slides; `demo/autoslide.html`: a span
  track with reveal.js's auto-slide and no RevealAudioSlideshow. Both load reveal.js from a CDN.
- `test/run.sh` (`-v` for the plugin's log): drives `test/test.html` in headless Chrome and checks the
  track's position against each slide's start through auto-play, navigation, pause and a broken span.
  Needs `google-chrome` and reveal.js with reveal.js-plugins in `$NODE_MODULES`.

Requires reveal.js 4 or later; tested with reveal.js 6.0.2 and reveal.js-plugins 4.6.0.

## License

MIT; see [LICENSE](LICENSE).
