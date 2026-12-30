// Run with: node tests/character.test.js. Moves the Rive character with a pretend player and clock, without a browser.
const assert = require('node:assert'), path = require('node:path');
let clock = 0, jobs = [], frames = [];
const every = (f, ms, again) => { const job = { f, at: clock + ms, ms, again }; jobs.push(job); return job; };
Object.defineProperty(globalThis, 'performance', { value: { now: () => clock } });
globalThis.setTimeout = (f, ms) => every(f, ms); globalThis.setInterval = (f, ms) => every(f, ms, true);
globalThis.clearTimeout = globalThis.clearInterval = job => { jobs = jobs.filter(j => j !== job); };
globalThis.requestAnimationFrame = f => frames.push(f);
globalThis.matchMedia = () => ({ matches: false, addEventListener() {} });
globalThis.ResizeObserver = class { observe() {} };
function run(ms) {
  for (const stop = clock + ms; clock < stop; clock += 10) {
    for (const job of jobs.filter(j => j.at <= clock)) { if (!jobs.includes(job)) continue; if (job.again) job.at += job.ms; else clearTimeout(job); job.f(); }
    for (const f of frames.splice(0)) f();
  }
}
const fired = [], shapes = [];
class Rive {
  constructor(options) { queueMicrotask(options.onLoad); }
  stateMachineInputs() {
    const names = ['wave', 'nod', 'shake', 'open', 'offer', 'offer left', 'shrug', 'lean', 'cheer', 'idea', 'beat left', 'beat right', 'giggle', 'wink', 'look'];
    return [{ name: 'mode' }, { name: 'mood' }, { name: 'mouth', set value(v) { shapes.push([clock, v]); } }, ...names.map(name => ({ name, fire: () => fired.push([name, clock / 1000]) }))];
  }
  resizeDrawingSurfaceToCanvas() {}
}
globalThis.window = globalThis; window.rive = { Rive, RuntimeLoader: { setWasmUrl() {} }, Layout: class {}, Fit: {}, Alignment: {} };
require(path.join(__dirname, '../web/character.js'));

(async () => {
  const elvo = await createCharacter({}), { planOf, timesOf } = characterTiming;
  const first = text => planOf(text).moves[0].names[0];
  // The same meaning gives the same gesture in each language of the app.
  for (const [name, ...texts] of [
    ['wave', 'Goodbye!', 'Au revoir !', 'مع السلامة!'], ['shrug', "I don't know.", 'Je ne sais pas.', 'لا أعرف.'], ['cheer', 'Great job!', 'Bravo !', 'أحسنت!'],
    ['nod', 'Yes.', 'Oui.', 'نعم.'], ['shake', 'No.', 'Non.', 'لا.'], ['offer', 'Can you roar?', 'Tu veux jouer ?', 'هل تريد أن تلعب؟'], ['lean', "Don't worry.", 'Pas de souci.', 'لا تقلق.'],
  ]) for (const text of texts) assert.equal(first(text), name, text);
  assert.equal(first('الأزرق جميل.'), 'nod'); // "blue" has the letters of "button" in it

  // Sentences begin after the long pauses, not after the short one of a comma.
  const { sentences } = planOf('Hi! One, two and three apples. Bye!');
  const mouths = [[0, 'closed'], [0.1, 'ee'], [0.4, 'closed'], [1.4, 'ah'], [1.7, 'closed'], [1.85, 'oo'], [3.2, 'closed'], [3.9, 'aa'], [4.3, 'closed']];
  for (const end of [0, 4.6]) assert.deepEqual(timesOf(sentences, mouths, end).map(t => t[0]), [0.1, 1.4, 3.9]);

  // A gesture has its main point on its word, also when the sound begins late. The hand is up 0.75 s after a wave starts.
  let begin = clock / 1000 + 2;
  elvo.setMode('talking');
  elvo.perform('Hi! One, two and three apples. Bye!', { time: () => clock / 1000 - begin, end: () => 4.6, mouths: () => mouths });
  run(8000);
  const wave = fired.find(([name]) => name === 'wave');
  assert(Math.abs(wave[1] + 0.75 - begin - 3.9) < 0.6, `waved at ${wave[1] - begin}`);
  assert.equal(fired.filter(([name]) => name === 'wave').length, 1);

  // Nothing goes on after the talk was stopped.
  fired.length = 0; begin = clock / 1000;
  elvo.perform('Hello there my friend. Great job!', { time: () => clock / 1000 - begin, end: () => 0, mouths: () => [] });
  elvo.setMode('still'); run(5000); assert.deepEqual(fired, []);

  // Lips that close for only 20 ms can still be seen, and the mouth looks a little ahead.
  shapes.length = 0; begin = clock; let ahead;
  elvo.followMouth(early => { ahead = early; const t = clock - begin; return t < 100 ? 'aa' : t < 120 ? 'closed' : 'oh'; });
  run(400); elvo.followMouth(null);
  const [, closed, open] = shapes; assert.deepEqual([closed[1], open[1]], [0, 4]); assert(open[0] - closed[0] >= 75); assert(ahead > 0);
  console.log('character: ok');
})().catch(error => { console.error(error); process.exit(1); });
