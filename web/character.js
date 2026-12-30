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
  // Seconds from the start of a gesture until its main point, such as the hand at its highest, as in build_riv.py.
  const PEAKS = {
    wave: 0.75, nod: 0.22, shake: 0.2, open: 0.4, offer: 0.4, 'offer left': 0.4, shrug: 0.35, lean: 0.7, cheer: 0.38, idea: 0.3, 'beat left': 0.28, 'beat right': 0.28, giggle: 0.15, wink: 0.36, look: 0.4,
  };
  // What a sentence is about decides the gesture. The first line that fits is used. Several languages, as Elvo speaks them.
  // `latin` and `arabic` are whole words. An Arabic word may have "and", "the" and the like joined to its front. `other` is found anywhere.
  const words = (latin, arabic, other) => new RegExp(`(?<!\\p{L})(?:${latin})(?!\\p{L})|(?<!\\p{L})[وفبل]?(?:ال)?(?:${arabic})(?!\\p{L})${other ? `|${other}` : ''}`, 'iu');
  const MEANINGS = [
    [words('bye|goodbye|adiós|au revoir|à bientôt', 'وداعا|مع السلامة|إلى اللقاء', 'अलविदा|આવજો'), ['wave']], // the hello wave is played when the call connects
    [words('tap|button|appuie|bouton', 'اضغط|اضغطي|زر', 'बटन|બટન'), ['offer']], // the call button is on that side
    [words("don.t worry|no problem|ne t.inquiète pas|pas de souci|pas grave", 'لا تقلق|لا تقلقي|لا بأس|لا مشكلة'), ['lean', 'nod']],
    [words("good try|try again|almost|not quite|bien essayé|on recommence|presque", 'محاولة جيدة|مرة أخرى|تقريبا', 'फिर से|ફરીથી'), ['nod', 'lean']],
    [words("not sure|don.t know|do not know|maybe|no sé|quizás|ne sais pas|pas sûre?|peut-être", 'لا أعرف|لا أعلم|ربما|لست متأكدا|لست متأكدة', 'पता नहीं|शायद|ખબર નથી|કદાચ'), ['shrug']],
    [words('sorry|sad|hurt|lost|scared|lo siento|triste|désolée?|peur|perdue?', 'آسف|آسفة|حزين|حزينة|خائف|خائفة|يؤلمك', 'दुख|माफ़|डर|દુઃખ|માફ|ડર'), ['lean']],
    [words('funny|joke|(?:ha){2,}|silly|giggle|laugh|chiste|drôle|blague|rigolo|rigolote', 'مضحك|مضحكة|نكتة|(?:ها){2,}', 'हाहा|हँस|मज़ेदार|હાહા|મજા|હસ'), ['giggle', 'wink']],
    [words('well done|good job|great job|hooray|hurray|yay|bravo|super travail|hourra|muy bien', 'أحسنت|عمل رائع|مرحى', 'शाबाश|શાબાશ'), ['cheer', 'open']],
    [words("no|never|don.t|not|non|jamais|ne \\p{L}+ pas|n.\\p{L}+ pas", 'لا|ليس|ليست|أبدا|لن', 'नहीं|મત|નહીં|નથી'), ['shake']],
    [words('wow|big|huge|bigger|many|all|world|sky|grande?s?|énorme|beaucoup|monde|ciel', 'واو|كبير|كبيرة|ضخم|كثير|كثيرة|عالم|سماء', 'बहुत बड़|अरे वाह|વાહ|મોટ'), ['open', 'cheer']],
    [words('because|did you know|think|idea|learn|count|porque|parce que|savais-tu|sais-tu|pense|idée|apprendre|apprend|compter|compte|comptons', 'لأن|هل تعلم|هل تعرف|فكرة|أفكر|نتعلم|نعد', 'क्योंकि|सोच|सीख|કારણ|શીખ'), ['idea', 'beat left']],
    [words("yes|yeah|right|great|good|sure|sí|claro|oui|super|très bien|bien sûr|d.accord", 'نعم|صحيح|رائع|رائعة|ممتاز|جيد|جميل', 'हाँ|सही|अच्छ|હા|સરસ|સાચ'), ['nod', 'idea']],
    [/[?？؟]\s*$/u, ['offer', 'offer left', 'open', 'lean']],
    [/!\s*$/u, ['cheer', 'idea', 'beat right', 'open']],
    [/./u, ['beat left', 'beat right', 'open', 'offer', 'offer left', 'nod']],
  ];
  const PLAIN = MEANINGS.length - 3; // from this line on it is not a word that decides
  const SETTLE = 0.45; // seconds of rest after a gesture, before the next one
  const LETTER = 0.068, SPOKEN = 0.062; // seconds to say one letter, on average: with the pauses, and without them

  const MOUTH_AHEAD = 0.03; // seconds the mouth starts early, because the Rive file takes 0.045 to change its shape
  const TOUCH = 75; // milliseconds that closed lips (b, m, p) and f, v stay at least, or they would not be seen

  // The sentences of a text with the gestures that fit: { sentence, names, at (letter in the text), plain }.
  function planOf(text) {
    text = text.replace(/[\u064b-\u0652]/g, ''); // Arabic vowel marks, which the words above do not have
    const sentences = [], moves = [];
    let from = 0;
    for (const sentence of text.match(/[^.!?।？！。؟]+[.!?।？！。؟]*/gu) || []) {
      const line = MEANINGS.findIndex(([about]) => about.test(sentence)), plain = line >= PLAIN || line < 0;
      const names = line < 0 ? HABITS.talking[0] : MEANINGS[line][1];
      // On the word itself. A question is offered to the child near its end, and any other sentence gets its gesture at the start.
      const inside = !plain ? sentence.search(MEANINGS[line][0]) : line === PLAIN ? sentence.length * 0.6 : Math.min(4, sentence.length / 2);
      moves.push({ sentence: sentences.length, names, at: from + inside, plain });
      if (plain && line !== PLAIN && sentence.length * LETTER > 4) moves.push({ sentence: sentences.length, names: HABITS.talking[0], at: from + sentence.length * 0.6, plain: true });
      sentences.push({ from, to: from + sentence.length }); from += sentence.length;
    }
    return { sentences, moves };
  }

  // When each sentence is heard: [[start, end], ...] in seconds of the sound. The mouth shapes [[second, shape], ...] show where the voice
  // begins, pauses and ends. The ends of the sentences are matched with the pauses, all together: long pauses count more, and the speech
  // between them should be as long as its letters need. end is the length of the sound, or 0 until all of it is here.
  function timesOf(sentences, mouths, end) {
    const first = mouths.find(([, shape]) => shape !== 'closed')?.[0] || 0, pauses = [];
    let quiet = null, silence = 0;
    for (const [at, shape] of mouths) {
      if (shape === 'closed') quiet ??= at;
      else {
        if (quiet > first && at - quiet >= 0.12) { silence += at - quiet; pauses.push({ from: quiet, to: at, silence }); }
        quiet = null;
      }
    }
    const last = Math.max(first, quiet > first ? Math.min(end, quiet) : end), letters = sentences.at(-1)?.to || 1;
    const pace = end ? Math.max(0.02, (last - first - silence) / letters) : SPOKEN;
    // Each way so far: the place it has reached (time, silence before it, letter), what it costs, and the times it gives.
    let ways = [{ at: first, silence: 0, letter: 0, used: -1, cost: 0, times: [] }];
    for (const { to } of sentences.slice(0, -1)) {
      const next = new Map(), keep = way => { if (!(next.get(way.used)?.cost <= way.cost)) next.set(way.used, way); };
      for (const way of ways) {
        const expected = (to - way.letter) * pace, guess = way.at + expected;
        keep({ ...way, cost: way.cost + 0.8, at: guess, letter: to, times: [...way.times, [way.at, guess]] }); // no pause was heard here
        pauses.forEach((pause, i) => {
          if (i <= way.used || pause.from <= way.at) return;
          const spoken = pause.from - way.at - (pause.silence - (pause.to - pause.from) - way.silence);
          keep({ at: pause.to, silence: pause.silence, letter: to, used: i, times: [...way.times, [way.at, pause.from]],
            cost: way.cost + Math.abs(spoken - expected) - Math.min(0.8, pause.to - pause.from) });
        });
      }
      ways = [...next.values()];
    }
    const best = ways.reduce((a, b) => b.cost < a.cost ? b : a);
    return [...best.times, [best.at, Math.max(best.at + 0.1, end ? last : best.at + (letters - best.letter) * pace)]];
  }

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
          let mode = 'idle', mood = 'happy', mouthNow = null, timers = [], recent = [], busy = 0, playing = '', beat = null, shapeNow = '', shapeSince = 0;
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
          const relax = () => { timers.forEach(clearTimeout); timers = []; clearInterval(beat); beat = null; };
          const habit = () => {
            const [names, least, most] = HABITS[mode] || [];
            if (names) later(least + Math.random() * (most - least), () => { gesture(pick(names)); habit(); });
          };
          const pose = () => { input.mode.value = calm.matches ? MODES.still : MODES[mode] ?? 0; };
          const mouth = shape => { input.mouth.value = MOUTHS[shape] ?? 0; };
          const follow = () => {
            if (!mouthNow) return;
            const shape = mouthNow(MOUTH_AHEAD), now = performance.now();
            if (shape !== shapeNow && !((shapeNow === 'closed' || shapeNow === 'fv') && now - shapeSince < TOUCH)) { mouth(shape); shapeNow = shape; shapeSince = now; }
            requestAnimationFrame(follow);
          };
          const fit = () => player.resizeDrawingSurfaceToCanvas();
          calm.addEventListener('change', pose); new ResizeObserver(fit).observe(canvas);
          fit(); pose();
          ready({
            gestures: Object.keys(GESTURES),
            gesture,
            setMode(m) { mode = m; pose(); relax(); habit(); },
            // Moves along with these words. The main point of each gesture comes on its word, by the clock of the voice, so it also fits when
            // the sound comes late. voice: { time, end, mouths }, functions for the second that is heard, the length (0 = not known yet) and the shapes.
            perform(text, voice) {
              relax();
              const began = performance.now(), { sentences, moves } = planOf(text);
              voice ??= { time: () => (performance.now() - began) / 1000, end: () => 0, mouths: () => [] };
              for (const move of moves) { move.name = pick(move.names); recent = [move.name, ...recent].slice(0, 3); }
              let times, known = ''; // worked out again only when more of the sound is here
              beat = setInterval(() => {
                const now = voice.time(), mouths = voice.mouths(), end = voice.end(), here = `${mouths.length} ${end}`;
                if (here !== known) { known = here; times = timesOf(sentences, mouths, end); }
                const startOf = ({ sentence, at, name }) => {
                  const [start, end] = times[sentence], { from, to } = sentences[sentence];
                  return start + (at - from) / (to - from) * (end - start) - PEAKS[name];
                };
                while (moves.length && now >= startOf(moves[0])) {
                  const move = moves[0], late = now - startOf(move);
                  if (left() && (late < 0.6 || move.name === 'wave')) return; // the one before ends first
                  moves.shift();
                  if (left() || late > 0.9 && move.name !== 'wave') continue; // its moment has passed
                  const next = moves.find(m => !m.plain); // a small hand beat does not take the place of a gesture with a meaning
                  if (move.plain && next && startOf(next) < now + GESTURES[move.name] + SETTLE) continue;
                  gesture(move.name);
                }
                if (!moves.length) { clearInterval(beat); beat = null; }
              }, 30);
            },
            setMood(m) { mood = m; input.mood.value = MOODS[m] ?? 0; },
            setMouth: mouth,
            // Draws only while it is on the screen. It goes on from where it stopped.
            show(on) { if (on) { player.lastRenderTime = 0; player.startRendering(); } else { relax(); player.stopRendering(); } },
            followMouth(fn) { const idle = !mouthNow; mouthNow = fn; shapeNow = ''; if (!fn) mouth('closed'); else if (idle) follow(); },
          });
        },
      });
    });
  }

  window.createCharacter = createCharacter;
  window.characterTiming = { planOf, timesOf }; // for the tests
  window.characterWords = { meanings: MEANINGS, letter: LETTER }; // the Blender character uses the same ones
})();
