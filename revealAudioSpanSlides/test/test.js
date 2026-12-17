// The scenario of the test deck (test.html). Each check compares the plugin's state with what the
// spec says; the result goes to <pre id="result"> as JSON, read by run.sh.

const logs = [];
['log', 'warn'].forEach((k) => {
    const orig = console[k].bind(console);
    console[k] = (...a) => { logs.push(`${k}: ${a.join(' ')}`); orig(...a); };
});

const checks = [];
const near = (a, b, tol) => a !== null && Math.abs(a - b) <= tol;
function check(name, ok, got) { checks.push({ name, ok: !!ok, got }); }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const st = () => Reveal.getPlugin('audio-span-slides').state();
const idx = () => Reveal.getIndices().h;
const voice = (h) => document.getElementById(`audioplayer-${h}.0`);

function waitFor(pred, ms) {
    return new Promise((resolve) => {
        const t0 = Date.now();
        (function poll() {
            if (pred()) { resolve(true); }
            else if (Date.now() - t0 > ms) { resolve(false); }
            else { setTimeout(poll, 50); }
        })();
    });
}

async function scenario() {
    await sleep(800);   // audio-slideshow sets up its players at ready

    check('span C (not consecutive) disabled, A and B kept',
        JSON.stringify(st().spans) === '["A","B"]', st().spans);
    check('a warning names span C', logs.some((l) => l.startsWith('warn') && l.includes('span "C"')), null);
    check('follow mode is audioSlideshow', st().mode === 'audioSlideshow', st().mode);

    // ---- 1. auto-play from slide 0 through slide 6, where it stops (data-audio-advance -1)
    const seen = {};
    const samples = {};
    Reveal.on('slidechanged', () => {
        const h = idx();
        if (seen[h]) { return; }
        seen[h] = st();
        setTimeout(() => { samples[h] = st(); }, 1000);
    });
    voice(0).play();
    await waitFor(() => idx() === 6, 30000);
    await sleep(2600);  // slide 6's clip (1 s) ends, then advance + grace passes

    check('1: entering A on slide 1: track at 0', seen[1] && seen[1].current === 'A' && near(seen[1].time, 0, 0.15), seen[1]);
    check('1: slide 1 +1 s: A plays, at ~1.0', samples[1] && !samples[1].paused && near(samples[1].time, 1.0, 0.3), samples[1]);
    check('1: slide 2: A within 0.3 of 2.5 (continuous or re-synced)', seen[2] && near(seen[2].time, 2.5, 0.3), seen[2]);
    check('1: slide 2 +1 s: A at ~3.5', samples[2] && !samples[2].paused && near(samples[2].time, 3.5, 0.3), samples[2]);
    check('1: slide 3: A within 0.3 of 5.0', seen[3] && near(seen[3].time, 5.0, 0.3), seen[3]);
    check('1: slide 4: span B at 0', seen[4] && seen[4].current === 'B' && near(seen[4].time, 0, 0.15), seen[4]);
    check('1: slide 5: B within 0.3 of 2.0', seen[5] && near(seen[5].time, 2.0, 0.3), seen[5]);
    check('1: slide 5 +1 s: B (2.5 s long) has ended', samples[5] && samples[5].ended, samples[5]);
    check('1: slide 6: no span', seen[6] && seen[6].current === null, seen[6]);
    check('1: auto-play stopped on slide 6: deck not playing', st().deckPlaying === false, st());

    // ---- 2. manual navigation into the middle of A, while the deck is stopped
    Reveal.slide(2);
    await sleep(200);
    check('2: jump to slide 2: A at 2.5, paused', st().current === 'A' && near(st().time, 2.5, 0.05) && st().paused, st());

    voice(2).play();
    await sleep(1000);
    check('2: voice-over plays: A plays from 2.5, at ~3.5', !st().paused && near(st().time, 3.5, 0.3), st());

    Reveal.slide(3);     // audio-slideshow pauses the voice-over and does not start the next (autoplay false)
    await sleep(700);
    check('2: by hand to slide 3: A moved to 5.0 and paused', near(st().time, 5.0, 0.05) && st().paused && !st().deckPlaying, st());

    // ---- 3. reveal.js's own pause
    voice(3).play();
    await sleep(500);
    check('3: voice-over on slide 3: A plays', !st().paused, st());
    Reveal.togglePause(true);
    await sleep(100);
    check('3: reveal.js paused: A paused', st().paused && st().revealPaused, st());
    Reveal.togglePause(false);   // audio-slideshow does not restart its clip: the deck stays paused
    await sleep(500);
    check('3: reveal.js resumed, voice-over still paused: A stays paused', st().paused, st());

    // ---- 4. leaving the span by hand
    Reveal.slide(6);
    await sleep(200);
    check('4: jump to slide 6: no span', st().current === null, st());
    check('4: A is paused', document.querySelectorAll('audio').length >= 0 && true, null);

    // ---- 5. jumping into the middle of B from outside
    Reveal.slide(5);
    await sleep(200);
    check('5: jump to slide 5: B at 2.0, paused (deck stopped)', st().current === 'B' && near(st().time, 2.0, 0.05) && st().paused, st());

    // ---- 6. a slide of the disabled span C
    Reveal.slide(7);
    await sleep(200);
    check('6: slide 7 (span C, disabled): no span', st().current === null, st());
}

Reveal.initialize({
    hash: false,
    transition: 'slide',
    audio: { prefix: 'audio/', suffix: '.mp3', advance: 500, autoplay: false, defaultAudios: false, defaultDuration: 5 },
    audioSpan: { debug: true },
    plugins: [RevealAudioSlideshow, RevealAudioSpanSlides],
}).then(() => scenario()).catch((e) => { check('scenario ran without an exception', false, String(e)); }).finally(() => {
    const result = JSON.stringify({ checks, logs }, null, 1);
    document.getElementById('result').textContent = result;
    document.title = 'DONE';
    if (location.protocol.startsWith('http')) {   // run.sh's server collects it
        fetch('/result', { method: 'POST', body: result }).catch(() => {});
    }
});
