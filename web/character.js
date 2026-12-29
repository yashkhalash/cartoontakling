// The fixed cartoon character, played by Rive. character.riv holds the picture, its
// bones and all the movement. This file only sets the inputs of its "Chat" state machine.
(() => {
  const MODES = { idle: 0, listening: 1, thinking: 2, talking: 3, still: 4 };
  const MOODS = { happy: 0, excited: 1, caring: 2, surprised: 3 };
  const MOUTHS = { closed: 0, aa: 1, ah: 2, ee: 3, oh: 4, oo: 5, fv: 6, ll: 7, ss: 8, rr: 9, kk: 10 };
  const GESTURES = { // name: seconds it takes, as in build_riv.py
    wave: 3.4, nod: 1.3, shake: 1.5, open: 2.3, offer: 2.1, 'offer left': 2.1, shrug: 1.9, lean: 2.6, cheer: 1.9, idea: 1.8, 'beat left': 1.5, 'beat right': 1.5, giggle: 1.6, wink: 1.3, look: 2.4,
  };

  // What the body does by itself in each mode: gestures to choose from, and the seconds between them.
  const HABITS = {
    idle: [['look', 'wink', 'look', 'giggle', 'lean'], 6, 11],
    listening: [['nod', 'nod', 'lean', 'look'], 3, 6],
    thinking: [['idea', 'look', 'lean'], 3, 5],
    talking: [['beat left', 'beat right', 'open', 'offer', 'offer left', 'nod'], 3, 4.5],
  };
  // What a sentence is about decides the gesture. The first line that fits is used. Several languages, as Elvo speaks them.
  const MEANINGS = [
    [/\b(bye|goodbye|adiós)\b|अलविदा|આવજો/iu, ['wave']], // the hello wave is played when the call connects
    [/\b(tap|button)\b|बटन|બટન/iu, ['offer']], // the call button is on that side
    [/not sure|don.t know|do not know|maybe|पता नहीं|शायद|ખબર નથી|કદાચ|no sé|quizás/iu, ['shrug']],
    [/\b(sorry|sad|hurt|lost|scared)\b|दुख|माफ़|डर|દુઃખ|માફ|ડર|lo siento|triste/iu, ['lean']],
    [/\b(funny|joke|haha|silly|giggle|laugh)\b|हाहा|हँस|मज़ेदार|હાહા|મજા|હસ|chiste/iu, ['giggle', 'wink']],
    [/\b(no|never|don.t|not)\b|नहीं|મત|નહીં|નથી/iu, ['shake']],
    [/\b(wow|big|huge|bigger|many|all|world|sky)\b|बहुत बड़|अरे वाह|વાહ|મોટ|grande/iu, ['open', 'cheer']],
    [/\b(because|did you know|think|idea|learn|count)\b|क्योंकि|सोच|सीख|કારણ|શીખ|porque/iu, ['idea', 'beat left']],
    [/\b(yes|yeah|right|great|good|sure)\b|हाँ|सही|अच्छ|હા|સરસ|સાચ|sí|claro/iu, ['nod', 'idea']],
    [/[?？]\s*$/u, ['offer', 'offer left', 'open', 'lean']],
    [/!\s*$/u, ['cheer', 'idea', 'beat right', 'open']],
    [/./u, ['beat left', 'beat right', 'open', 'offer', 'offer left', 'nod']],
  ];
  const SETTLE = 0.45; // seconds of rest after a gesture, before the next one
  const LETTER = 0.068; // seconds to say one letter, on average

  const FILE = 'character.riv', MACHINE = 'Chat';

  // The Rive player is big, so it is fetched only when this character is used.
  const getRive = () => new Promise((done, fail) => {
    const script = document.createElement('script');
    script.src = 'rive/rive.js'; script.onload = () => done(window.rive); script.onerror = () => fail(new Error('rive.js did not load'));
    document.head.append(script);
  });

  async function createCharacter(canvas) {
    const { Rive, RuntimeLoader, Layout, Fit, Alignment } = window.rive || await getRive();
    Rive.suppressDeprecationWarnings = ['state-machine-inputs'];
    RuntimeLoader.setWasmUrl('rive/rive.wasm');
    return new Promise((ready, fail) => {
      const player = new Rive({
        src: FILE, canvas, stateMachine: MACHINE, autoplay: true,
        layout: new Layout({ fit: Fit.Contain, alignment: Alignment.Center }),
        onLoadError: fail,
        onLoad() {
          const input = Object.fromEntries(player.stateMachineInputs(MACHINE).map(i => [i.name, i]));
          const calm = matchMedia('(prefers-reduced-motion: reduce)');
          let mode = 'idle', mood = 'happy', mouthNow = null, timers = [], recent = [], busy = 0, playing = '';
          const left = () => Math.max(0, (busy - performance.now()) / 1000); // seconds until the body is at rest again
          const gesture = name => {
            // Each gesture is played to its end. A wave says hello or goodbye, so it waits for its turn. Others are left out.
            const wait = left() > SETTLE ? left() : 0;
            if (calm.matches || wait && (name !== 'wave' || playing === 'wave')) return;
            if (wait) setTimeout(() => input[name].fire(), wait * 1000); else input[name].fire();
            playing = name; recent = [name, ...recent].slice(0, 3);
            busy = performance.now() + (wait + GESTURES[name] + SETTLE) * 1000;
          };
          // One that was not just used, so the same move does not come again and again.
          const pick = names => {
            if (mood === 'caring') names = names.map(n => ({ cheer: 'lean', idea: 'nod', giggle: 'lean', wink: 'nod' })[n] || n);
            const fresh = names.filter(n => !recent.includes(n)), from = fresh.length ? fresh : names;
            return from[Math.floor(Math.random() * from.length)];
          };
          const later = (seconds, what) => timers.push(setTimeout(what, seconds * 1000));
          const relax = () => { timers.forEach(clearTimeout); timers = []; };
          const habit = () => {
            const [names, least, most] = HABITS[mode] || [];
            if (names) later(least + Math.random() * (most - least), () => { gesture(pick(names)); habit(); });
          };
          const pose = () => { input.mode.value = calm.matches ? MODES.still : MODES[mode] ?? 0; };
          const mouth = shape => { input.mouth.value = MOUTHS[shape] ?? 0; };
          const follow = () => { if (mouthNow) { mouth(mouthNow()); requestAnimationFrame(follow); } };
          const fit = () => player.resizeDrawingSurfaceToCanvas();
          calm.addEventListener('change', pose); new ResizeObserver(fit).observe(canvas);
          fit(); pose();
          ready({
            gestures: Object.keys(GESTURES),
            gesture,
            setMode(m) { mode = m; pose(); relax(); habit(); },
            // Moves along with these words, one gesture for each sentence. Long sentences get a second one. Every gesture ends and settles first.
            perform(text) {
              relax();
              let at = 0.15, free = left();
              // Waits for the gesture before it to end. If that takes too long, the moment has passed and it is left out.
              const add = (when, names) => {
                const start = Math.max(when, free);
                if (start > when + 0.9 && names[0] !== 'wave') return;
                const name = pick(names); recent = [name, ...recent].slice(0, 3);
                later(start, () => gesture(name)); free = start + GESTURES[name] + SETTLE;
              };
              for (const sentence of text.match(/[^.!?।？！。]+[.!?।？！。]*/gu) || []) {
                const seconds = sentence.length * LETTER;
                add(at, MEANINGS.find(([words]) => words.test(sentence.trim()))?.[1] || HABITS.talking[0]);
                if (seconds > 4) add(at + seconds * 0.6, HABITS.talking[0]);
                at += seconds;
              }
            },
            setMood(m) { mood = m; input.mood.value = MOODS[m] ?? 0; },
            setMouth: mouth,
            // Draws only while it is on the screen. It goes on from where it stopped.
            show(on) { if (on) { player.lastRenderTime = 0; player.startRendering(); } else { relax(); player.stopRendering(); } },
            followMouth(fn) { const idle = !mouthNow; mouthNow = fn; if (!fn) mouth('closed'); else if (idle) follow(); },
          });
        },
      });
    });
  }

  window.createCharacter = createCharacter;
  window.characterWords = { meanings: MEANINGS, letter: LETTER }; // the Blender character uses the same ones
})();
