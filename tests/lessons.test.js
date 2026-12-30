// Run with: node tests/lessons.test.js. Plays the lessons with a pretend board and voice, without a browser.
const assert = require('node:assert'), fs = require('node:fs'), path = require('node:path');
const web = path.join(__dirname, '../web');
require(path.join(web, 'lessons.js'));
const { words, lessons } = JSON.parse(fs.readFileSync(path.join(web, 'lessons.json'))), lines = JSON.parse(fs.readFileSync(path.join(web, 'lines.json')));
const lesson = id => lessons.find(l => l.id === id), settle = async () => { for (let i = 0; i < 60; i++) await null; };

function start(manual = false) {
  const log = { said: [], shown: [], listens: 0, timers: [] };
  const it = createLessons({ lines, words, show: b => log.shown.push(b), say: async t => { log.said.push(t); return true; }, gesture() {}, listen: () => { log.listens++; },
    setTimer: (f, ms) => { if (manual && ms >= 4000) log.timers.push(f); else queueMicrotask(f); } });
  return { it, log };
}
(async () => {
  for (const lang of ['en', 'fr', 'ar']) for (const l of lessons) {
    const { it, log } = start();
    await it.teach(l, lang); await settle();
    assert.deepEqual(log.said, [l.steps[lang][0].say, l.steps[lang].at(-1).say]); // the steps between are silent
    assert(it.working());
    for (const e of l.exercises || []) {
      const wrong = e.choices.find(c => c !== e.right);
      assert(it.hears(words[wrong][lang][0])); await settle();
      assert.equal(log.said.at(-1), lines.retry[lang][0]);
      assert.deepEqual(log.shown.at(-1).wrong, [wrong]);
      it.choose(e.right); await settle();
    }
    if (l.exercises) { assert(!it.working()); assert.equal(log.said.at(-1), lines.finished[lang][0]); }
    else assert(!it.hears('a ball')); // open questions go to the AI
    assert(log.listens > 0);
  }
  { // whole sentences, and words that are not an answer
    const { it } = start(); await it.teach(lesson('add'), 'en');
    assert(!it.hears('why is it five or six?')); assert(!it.hears('I like fish')); assert(it.about().includes('🐟')); assert(it.hears("It's five!"));
  }
  { // raising a hand stops the explaining, and Next and the loudspeaker go on
    const { it, log } = start(true); it.teach(lesson('count'), 'en'); await settle();
    assert(log.shown.at(-1).next); it.next(); await settle(); assert.equal(log.shown.length, 3);
    it.aloud(); log.timers.forEach(f => f()); await settle(); assert(it.working()); assert(log.said.includes(lesson('count').steps.en[2].say));
    const other = start(true); other.it.teach(lesson('count'), 'en'); await settle(); other.it.stop(); await settle();
    assert(!other.it.teaching() && !other.it.working()); assert(other.log.shown.at(-1).next);
    const before = other.log.shown.at(-1).caption; other.it.next(); await settle();
    assert(other.it.teaching()); assert.equal(other.log.shown.at(-1).caption, before); // goes on where it stopped
  }
  { // each exercise asks about what is on the board, and closing the board ends the lesson
    const { it, log } = start(); await it.teach(lesson('count'), 'en'); it.choose('5'); await settle();
    assert.deepEqual([log.shown.at(-1).text, log.shown.at(-1).caption], ['🐸 🐸 🐸 🐸', 'How many frogs do you see?']);
    await it.aloud(); assert.equal(log.said.at(-1), 'How many frogs do you see?'); assert(it.about().includes('frogs'));
    it.stop(); it.clear(); assert(!it.working() && !it.teaching()); const said = log.said.length; it.next(); await settle(); assert.equal(log.said.length, said);
  }
  const { it } = start();
  for (const [text, lang, id] of [['Teach me shapes', 'en', 'shapes'], ['Je veux apprendre les couleurs', 'fr', 'colours'], ['علمني الجمع', 'ar', 'add'], ['I like colours', 'en', undefined], ['Teach me about lions', 'en', undefined]])
    assert.equal(it.wanted(text, lessons, lang)?.id, id, text);
  console.log('Lessons work.');
})().catch(error => { console.error(error); process.exit(1); });
