// Lessons without the AI: Elvo writes on the board and points, like a teacher. Only the opening and the exercise are said, with recorded lines.
// Answers that can be known are checked here, so a lesson needs no AI and no new speech. A tapped answer needs no listening either.
// `show` draws the board, `say` says a recorded line and gives true when it was said to the end.
(root => {
  root.createLessons = ({ lines, words, show, say, gesture, listen, setTimer = setTimeout }) => {
    let teaching = null; // the lesson being explained
    let paused = null; // where the explaining stopped, so Next can go on from there
    let exercise = null; // { lesson, lang, prompt, at, wrong, solved }
    let go = () => {}, spoken = ''; // ends the reading time of this step, and what the loudspeaker button says
    const pick = list => list[Math.floor(Math.random() * list.length)];
    const wait = ms => new Promise(done => setTimer(done, ms));
    const readingTime = text => Math.max(4000, 2500 + text.length * 90); // children read slowly

    function read(text) {
      return new Promise(done => {
        let open = true;
        go = () => { if (open) { open = false; go = () => {}; done(); } };
        const mine = go;
        read.pause = () => { read.paused = mine; };
        setTimer(() => { if (read.paused !== mine) mine(); }, readingTime(text));
      });
    }
    // Stops explaining, for example because the child raises a hand. An exercise stays on the board.
    function stop() {
      if (teaching) {
        const { lesson, lang, at } = paused = teaching, step = lesson.steps[lang][at];
        show({ text: step.board, caption: step.say, aloud: true, next: true });
      }
      teaching = null; go();
    }
    function clear() { teaching = null; go(); exercise = null; paused = null; }

    async function teach(lesson, language, from = 0) {
      clear();
      const lang = lesson.steps[language] ? language : 'en', steps = lesson.steps[lang], last = steps.at(-1);
      const mine = teaching = { lesson, lang, at: from };
      for (const [i, step] of steps.slice(0, -1).entries()) {
        if (i < from) continue;
        mine.at = i; spoken = step.say;
        show({ text: step.board, caption: step.say, aloud: i > 0, next: i > 0 });
        if (i === 0) { await say(step.say); if (teaching === mine) await wait(900); }
        else { gesture(i % 2 ? 'offer' : 'idea'); await read(step.say); }
        if (teaching !== mine) return;
      }
      teaching = null;
      exercise = { lesson, lang, prompt: last.say, board: last.board, at: 0, wrong: [], solved: false };
      draw(); await say(last.say); listen();
    }

    const current = () => exercise?.lesson.exercises?.[exercise.at];
    const prompt = () => current()?.say?.[exercise.lang] || exercise.prompt; // an exercise without its own question has the one of the lesson
    function draw() {
      const now = current(); spoken = prompt();
      show({ text: now?.board || exercise.board, caption: spoken, aloud: true, choices: now?.choices, wrong: exercise.wrong });
    }

    async function choose(key) {
      const mine = exercise, now = current();
      if (!now || mine.solved) return;
      if (key !== now.right) {
        if (now.choices.includes(key)) mine.wrong.push(key);
        draw(); gesture('lean'); await say(pick(lines.retry[mine.lang]));
        if (exercise === mine) listen();
        return;
      }
      mine.solved = true; show({ text: now.solved }); gesture('cheer');
      const heard = await say(pick(lines.right[mine.lang]));
      if (exercise !== mine) return;
      await wait(900);
      if (exercise !== mine) return;
      if (mine.at + 1 < mine.lesson.exercises.length) {
        mine.at++; mine.wrong = []; mine.solved = false; draw(); return listen();
      }
      exercise = null; show({ text: '⭐ ⭐ ⭐' });
      if (heard) await say(pick(lines.finished[mine.lang]));
      listen();
    }

    // The word the child said for one of the answers, such as "it's five", or nothing when it said something else.
    function answerIn(text, lang) {
      const said = text.toLowerCase().match(/[\p{L}\p{M}]+|\d+/gu) || [];
      const found = Object.keys(words).filter(key => said.includes(key) || words[key][lang].some(word => said.includes(word)));
      return said.length <= 5 && found.length === 1 ? found[0] : undefined;
    }

    return {
      teach, stop, clear, choose,
      teaching: () => teaching !== null,
      working: () => exercise !== null, // the child is busy with an exercise
      choosing: () => Boolean(current()), // and its answer can be checked here
      // True when the words were an answer that is checked here. Anything else goes to the AI.
      hears(text) {
        const key = current() && !exercise.solved && answerIn(text, exercise.lang);
        if (!key) return false;
        choose(key); return true;
      },
      // What the AI should know when the child asks something during an exercise.
      about: () => exercise ? `${prompt()} (${current()?.board || exercise.board})` : '',
      next() { if (paused && !teaching) teach(paused.lesson, paused.lang, paused.at); else go(); },
      async aloud() {
        const mine = teaching, here = exercise, end = go;
        if (mine) read.pause?.();
        await say(spoken);
        if (mine && teaching === mine) end(); else if (!teaching && exercise === here) listen();
      },
      // "Teach me shapes": the lesson the child asks for, found without the AI.
      wanted(text, lessons, lang) {
        const low = text.toLowerCase();
        if (!/\b(teach|learn|lesson)|appren|leçon|علمني|علميني|درس|أتعلم|نتعلم/u.test(low)) return undefined;
        return lessons.find(lesson => (lesson.ask[lang] || lesson.ask.en).some(word => low.includes(word)));
      },
    };
  };
})(typeof window === 'undefined' ? globalThis : window);
