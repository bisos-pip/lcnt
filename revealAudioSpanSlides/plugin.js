/*****************************************************************
** RevealAudioSpanSlides
**
** A reveal.js plugin that plays a second sound track, a span track,
** over a run of consecutive slides, superimposed on whatever else
** plays (typically RevealAudioSlideshow's per-slide voice-overs).
**
** Markup, on each <section> of a span:
**   data-audio-span="<id>"          every slide of the span
**   data-audio-span-src="<url>"     at least one slide of the span
**   data-audio-span-start="<sec>"   every slide: where it begins in the track
**
** The track plays from the span's first slide shown to its end, or
** until the deck leaves the span. Navigation moves the track to the
** start of the slide landed on. It pauses and plays with the deck.
**
** Version: 0.1.0
** License: MIT (see LICENSE)
******************************************************************/

window.RevealAudioSpanSlides = window.RevealAudioSpanSlides || (function () {
    'use strict';

    const TAG = '[RevealAudioSpanSlides]';
    const PAUSE_DEBOUNCE_MS = 300;   // a voice-over pause counts only if nothing plays again by then
    const END_GRACE_MS = 1000;       // after a clip ends: its advance plus this before the deck counts as stopped
    const CONTAINER_WAIT_MS = 5000;  // how long to wait for audio-slideshow's .audio-controls

    let deck = null;
    let cfg = { resyncThreshold: 0.3, follow: 'auto', debug: false };
    let mode = 'none';               // the resolved follow mode
    const spans = {};                // id -> { id, audio, src, starts: Map(section -> seconds) }
    const slideSpan = new Map();     // section -> span
    let current = null;              // the span of the slide shown, or null
    let deckPlaying = false;         // per the follow mode
    let revealPaused = false;        // reveal.js's own pause (B / .)
    let gestureArmed = false;
    let pauseTimer = null;
    let slideStart = null;           // the start, in the current span's track, of the slide shown
    let slideChangedAt = 0;          // when the slide last changed (ms)
    let voicePlayedAt = 0;           // when a voice-over last started (ms; audioSlideshow mode)

    function log(...args) { if (cfg.debug) console.log(TAG, ...args); }
    function warn(...args) { console.warn(TAG, ...args); }
    function fmt(t) { return (Math.round(t * 1000) / 1000).toString(); }

    function isPrinting() {
        return /print-pdf/i.test(window.location.search) ||
            document.documentElement.classList.contains('print-pdf') ||
            document.documentElement.classList.contains('reveal-print');
    }

    // ------------------------------------------------------------ spans

    function collectSpans() {
        const byId = {};
        deck.getSlides().forEach((section, index) => {
            const id = section.getAttribute('data-audio-span');
            if (!id) { return; }
            (byId[id] = byId[id] || []).push({ section, index });
        });

        Object.keys(byId).forEach((id) => {
            const list = byId[id];
            const fail = (why) => { warn(`span "${id}": ${why}; span disabled`); };

            for (let k = 1; k < list.length; k++) {
                if (list[k].index !== list[k - 1].index + 1) {
                    return fail('its slides are not consecutive');
                }
            }
            const srcs = [...new Set(list
                .map((e) => e.section.getAttribute('data-audio-span-src'))
                .filter((s) => s))];
            if (srcs.length === 0) { return fail('no data-audio-span-src'); }
            if (srcs.length > 1) { return fail(`data-audio-span-src disagrees: ${srcs.join(', ')}`); }

            const starts = [];
            for (let k = 0; k < list.length; k++) {
                const raw = list[k].section.getAttribute('data-audio-span-start');
                const t = (raw === null || raw.trim() === '') ? NaN : Number(raw);
                if (!(Number.isFinite(t) && t >= 0)) {
                    return fail(`slide ${list[k].index + 1}: data-audio-span-start "${raw}" is not a number >= 0`);
                }
                if (k > 0 && t < starts[k - 1]) {
                    return fail(`slide ${list[k].index + 1}: data-audio-span-start decreases`);
                }
                starts.push(t);
            }

            const audio = new Audio();
            audio.preload = 'auto';
            audio.src = srcs[0];
            audio.addEventListener('error', () => { warn(`span "${id}": cannot load ${srcs[0]}`); });
            const span = { id, audio, src: srcs[0], starts: new Map() };
            list.forEach((e, k) => {
                span.starts.set(e.section, starts[k]);
                slideSpan.set(e.section, span);
            });
            spans[id] = span;
            log(`span "${id}": ${srcs[0]}, slides ${list[0].index + 1}-${list[list.length - 1].index + 1}, starts ${starts.join(' ')}`);
        });
    }

    // ------------------------------------------------------------ the track

    function seek(span, t) {
        const a = span.audio;
        if (a.readyState >= 1) {   // HAVE_METADATA
            a.currentTime = t;
        } else {
            span.pendingStart = t;
            a.addEventListener('loadedmetadata', function once() {
                a.removeEventListener('loadedmetadata', once);
                if (span.pendingStart !== undefined) {
                    a.currentTime = span.pendingStart;
                    delete span.pendingStart;
                }
            });
        }
    }

    function trackTime(span) {
        return span.pendingStart !== undefined ? span.pendingStart : span.audio.currentTime;
    }

    function pastEnd(span) {
        const d = span.audio.duration;
        return Number.isFinite(d) && trackTime(span) >= d;
    }

    function shouldPlay() {
        return current !== null && deckPlaying && !revealPaused;
    }

    function apply() {
        if (!current) { return; }
        const a = current.audio;
        if (shouldPlay() && !pastEnd(current)) {
            if (a.paused) {
                log(`play "${current.id}" at ${fmt(trackTime(current))}`);
                const p = a.play();
                if (p && p.catch) {
                    p.catch((err) => {
                        if (err.name === 'NotAllowedError') {
                            log('play refused by the browser; waiting for a click or key');
                            armGesture();
                        } else if (err.name !== 'AbortError') {
                            warn(`span "${current && current.id}": play failed: ${err.message}`);
                        }
                    });
                }
            }
        } else if (!a.paused) {
            log(`pause "${current.id}" at ${fmt(a.currentTime)}`);
            a.pause();
        }
    }

    function armGesture() {
        if (gestureArmed) { return; }
        gestureArmed = true;
        const handler = () => {
            gestureArmed = false;
            document.removeEventListener('click', handler, true);
            document.removeEventListener('keydown', handler, true);
            apply();
        };
        document.addEventListener('click', handler, true);
        document.addEventListener('keydown', handler, true);
    }

    // ------------------------------------------------------------ slide changes

    function onSlide(section) {
        const span = slideSpan.get(section) || null;
        slideChangedAt = Date.now();
        slideStart = span ? span.starts.get(section) : null;
        if (span !== current) {
            if (current) {
                log(`leave "${current.id}"`);
                current.audio.pause();
            }
            current = span;
            if (span) {
                const t = span.starts.get(section);
                log(`enter "${span.id}" at ${fmt(t)}`);
                seek(span, t);
            }
        } else if (span) {
            const t = span.starts.get(section);
            const now = trackTime(span);
            if (Math.abs(now - t) > cfg.resyncThreshold) {
                log(`resync "${span.id}": ${fmt(now)} -> ${fmt(t)}`);
                seek(span, t);
            } else {
                log(`in sync "${span.id}": ${fmt(now)} (slide starts at ${fmt(t)})`);
            }
        }
        apply();
    }

    // ------------------------------------------------------------ following the deck

    function setDeckPlaying(playing, why) {
        if (deckPlaying === playing) { return; }
        deckPlaying = playing;
        log(`deck ${playing ? 'plays' : 'pauses'} (${why})`);
        // A slide change by hand stops the voice-over; the track went on playing while that pause was
        // being told apart from a clip change. Put it back at the start of the slide landed on.
        if (!playing && current && slideStart !== null && voicePlayedAt < slideChangedAt) {
            log(`back to the slide's start "${current.id}": ${fmt(trackTime(current))} -> ${fmt(slideStart)}`);
            current.audio.pause();
            seek(current, slideStart);
        }
        apply();
    }

    function followAudioSlideshow() {
        const started = Date.now();
        const attach = () => {
            const box = document.querySelector('.audio-controls');
            if (!box) {
                if (Date.now() - started < CONTAINER_WAIT_MS) { setTimeout(attach, 100); }
                else { warn('follow "audioSlideshow": no .audio-controls found; following nothing'); }
                return;
            }
            const anyPlaying = () => [...box.querySelectorAll('audio, video')].some((m) => !m.paused && !m.ended);
            // Media events do not bubble; capture listeners on the container still see them.
            box.addEventListener('play', () => {
                voicePlayedAt = Date.now();
                clearTimeout(pauseTimer);
                pauseTimer = null;
                setDeckPlaying(true, 'voice-over plays');
            }, true);
            const stopUnlessPlayingBy = (ms, why) => {
                clearTimeout(pauseTimer);
                pauseTimer = setTimeout(() => {
                    pauseTimer = null;
                    if (!anyPlaying()) { setDeckPlaying(false, why); }
                    else { apply(); }
                }, ms);
            };
            box.addEventListener('pause', (event) => {
                // The end of a clip is handled by 'ended'.
                if (event.target.ended) { return; }
                stopUnlessPlayingBy(PAUSE_DEBOUNCE_MS, 'voice-over paused');
            }, true);
            box.addEventListener('ended', () => {
                // Not a pause while audio-slideshow goes on to the next clip (after its advance);
                // a stop when it does not (the last slide, or an advance < 0).
                const advance = advanceMs();
                if (advance < 0) { stopUnlessPlayingBy(0, 'voice-over ended, no advance'); }
                else { stopUnlessPlayingBy(advance + END_GRACE_MS, 'voice-over ended, nothing followed'); }
            }, true);
            if (anyPlaying()) { setDeckPlaying(true, 'voice-over plays'); }
            log('following audio-slideshow');
        };
        attach();
    }

    // audio-slideshow's wait after a clip before the next slide: the slide's data-audio-advance,
    // else its config's advance (default 0); negative means it does not advance.
    function advanceMs() {
        const slide = deck.getCurrentSlide();
        const own = slide && slide.getAttribute('data-audio-advance');
        const conf = (deck.getConfig().audio || {}).advance;
        const v = Number(own !== null && own !== undefined ? own : (conf === undefined ? 0 : conf));
        return Number.isFinite(v) ? v : 0;
    }

    function followAutoSlide() {
        deck.on('autoslidepaused', () => { setDeckPlaying(false, 'auto-slide paused'); });
        deck.on('autoslideresumed', () => { setDeckPlaying(true, 'auto-slide resumed'); });
        setDeckPlaying(deck.isAutoSliding(), 'auto-slide');
    }

    function resolveMode() {
        const want = cfg.follow;
        if (want !== 'auto') { return want; }
        if (deck.hasPlugin('RevealAudioSlideshow')) { return 'audioSlideshow'; }
        if (deck.getConfig().autoSlide) { return 'autoSlide'; }
        return 'none';
    }

    // ------------------------------------------------------------ start

    function start() {
        if (isPrinting()) { return; }
        collectSpans();
        if (Object.keys(spans).length === 0) { log('no spans'); return; }

        mode = resolveMode();
        log(`follow: ${mode}`);
        if (mode === 'audioSlideshow') { followAudioSlideshow(); }
        else if (mode === 'autoSlide') { followAutoSlide(); }
        else if (mode === 'none') { deckPlaying = true; }
        else { warn(`unknown follow "${mode}"; using "none"`); mode = 'none'; deckPlaying = true; }

        deck.on('paused', () => { revealPaused = true; apply(); });
        // On resume, a pause decision still pending (audio-slideshow paused its clip with reveal.js)
        // settles first; its timer applies the outcome.
        deck.on('resumed', () => { revealPaused = false; if (!pauseTimer) { apply(); } });
        deck.on('slidechanged', (event) => { onSlide(event.currentSlide); });
        onSlide(deck.getCurrentSlide());
    }

    return {
        id: 'audio-span-slides',

        init: function (revealDeck) {
            deck = revealDeck;
            const user = deck.getConfig().audioSpan || {};
            cfg = Object.assign(cfg, user);
            if (deck.isReady()) { start(); }
            else { deck.on('ready', start); }
        },

        // For tests and debugging: what the plugin is doing now.
        state: function () {
            return {
                mode,
                deckPlaying,
                revealPaused,
                spans: Object.keys(spans),
                current: current ? current.id : null,
                time: current ? trackTime(current) : null,
                paused: current ? current.audio.paused : null,
                ended: current ? current.audio.ended : null,
            };
        },
    };
})();
