// Live call, speech, and the buttons that set the character's moves, moods and mouth shapes.
(async () => {
  const $ = id => document.getElementById(id);
  const MODES = { idle: 'Resting', listening: 'Listening', thinking: 'Thinking', talking: 'Talking' };
  const MOODS = { happy: 'Happy', excited: 'Excited', caring: 'Caring', surprised: 'Surprised' };
  const MOUTHS = { closed: 'Closed', aa: 'aa', ah: 'ah', ee: 'ee', oh: 'oh', oo: 'oo', fv: 'f v', ll: 'l', ss: 's', rr: 'r', kk: 'k' };
  const TALK = ['ah', 'll', 'oh', 'closed', 'ee', 'ss', 'aa', 'rr', 'oo', 'closed', 'fv', 'aa', 'kk', 'oh', 'closed', 'closed'];
  const TOUR = [ // move, mood, seconds, gesture. The Blender character has a list of its own
    ['idle', 'happy', 2.6, 'wave'], ['listening', 'happy', 2.2], ['thinking', 'happy', 2.2], ['talking', 'happy', 3],
    ['talking', 'excited', 3], ['idle', 'surprised', 2], ['talking', 'caring', 3], ['idle', 'happy', 2.4, 'wave'],
  ];
  const RING = 2300; // milliseconds from one ring to the next. The call is answered after the second
  const FACE = { x: 20, y: -385, r: 400 }; // the face in the Rive character's picture, measured from its middle
  let character, tourTimer = null;
  // Said on the home page, one after another, until the child calls. The first is the hello. Elvo cannot hear yet, so these are
  // things to play along with, not questions that need an answer. Each is bought from ElevenLabs once and saved in fixed_lines/.
  // Said when the child is quiet for a while in a call, because it may be reading or thinking. Twice at most, then Elvo waits
  // silently. Quiet time costs nothing: no sound is sent anywhere until the child speaks, and these lines are recorded.
  const QUIET = [45000, 180000]; // milliseconds without a word before each of the two waiting lines
  const WORKING = [120000, 300000]; // the same while the child does the exercise of a lesson
  const CODES = { English: 'en', French: 'fr', Arabic: 'ar', Hindi: 'hi', Gujarati: 'gu' };
  const OWN = { en: 'English', fr: 'Français', ar: 'العربية', hi: 'हिन्दी', gu: 'ગુજરાતી' }; // each language in its own words
  let lang = 'en', languages = ['en']; // the language chosen for the call, and the ones to choose from. The call stays in it, so English is never taken for French
  const RESTS = [5, 12, 25]; // seconds of quiet after a line: the first time through the list, the second, and later
  let sound = null, speech = null, resting = ''; // audio player, the line being fetched or played, the note between lines

  // A silent stand-in for speech: a new mouth shape every 110 ms.
  const pretendTalk = () => TALK[Math.floor(performance.now() / 110) % TALK.length];

  let fullBody = true;
  const press = (group, name) => { for (const b of $(group).children) b.setAttribute('aria-pressed', String(b.dataset.name === name)); };
  function setMode(name, talk = pretendTalk) {
    stopSmile();
    character.setMode(name); character.followMouth(name === 'talking' ? talk : null);
    $('state').textContent = MODES[name]; press('mode', name); press('mouth', name === 'talking' ? null : 'closed');
    if (name === 'idle' || name === 'listening') smileLater();
  }
  let mood = 'happy';
  function setMood(name) { mood = name; character.setMood(name); press('mood', name); }

  // A big smile now and then while Elvo rests or listens, and after talking. After a joke it is a laugh.
  // Never when the talk is about something sad, and not among the test buttons.
  const FUNNY = /haha|هاها|हाहा|હાહા/iu;
  let smiling = false, smileTimer = null;
  function smileLater() { smileTimer = setTimeout(smile, 4000 + Math.random() * 4000); }
  function smile(laugh = false) {
    if (speech || tourTimer || mood === 'caring' || $('stage').dataset.view === 'controls') return;
    stopSmile(); smiling = true;
    const start = performance.now();
    character.setMood('excited'); if (laugh) character.gesture('giggle');
    character.followMouth(() => laugh && performance.now() - start < 1400 && Math.floor((performance.now() - start) / 140) % 2 === 0 ? 'ah' : 'ee');
    smileTimer = setTimeout(() => { stopSmile(); smileLater(); }, laugh ? 3200 : 2200);
  }
  function stopSmile() {
    clearTimeout(smileTimer);
    if (smiling) { smiling = false; character.followMouth(null); character.setMood(mood); }
  }
  function setMouth(name) { setMode('idle'); character.setMouth(name); press('mouth', name); }

  function stopTour() { clearTimeout(tourTimer); tourTimer = null; $('show').textContent = 'Play all moves'; $('show').setAttribute('aria-pressed', 'false'); }
  function tour(step = 0) {
    const steps = character.tour || TOUR;
    if (step === steps.length) return stopTour();
    const [mode, mood, seconds, gesture] = steps[step];
    setMode(mode); setMood(mood); if (gesture) character.gesture(gesture);
    $('show').textContent = 'Stop'; $('show').setAttribute('aria-pressed', 'true');
    tourTimer = setTimeout(tour, seconds * 1000, step + 1);
  }

  let voiceMeter = null, volume = null;
  // Passes the sound of the microphone on, in pieces of about 40 ms.
  const TAPE = `registerProcessor('tape', class extends AudioWorkletProcessor {
    constructor() { super(); this.part = new Float32Array(2048); this.at = 0; }
    process([[sound]]) {
      if (sound) { this.part.set(sound, this.at); this.at += sound.length; }
      if (this.at >= 2048) { this.port.postMessage(this.part.slice()); this.at = 0; }
      return true;
    }
  })`;
  let tapeReady = null;
  function wakeSound() {
    if (!sound) { sound = new AudioContext(); voiceMeter = sound.createAnalyser(); volume = sound.createGain(); volume.connect(sound.destination); volume.connect(voiceMeter);
      tapeReady = sound.audioWorklet.addModule(URL.createObjectURL(new Blob([TAPE], { type: 'text/javascript' }))); }
    sound.resume();
  }

  // How loud the sound is now, from 0 to 1.
  function loudness(meter) {
    const wave = new Float32Array(1024); meter.getFloatTimeDomainData(wave);
    return Math.sqrt(wave.reduce((sum, x) => sum + x * x, 0) / wave.length);
  }

  // The mouth shape for this moment of the sound. mouths is [[start second, shape], ...] in time order.
  function mouthAt(mouths, seconds) {
    let shape = 'closed';
    for (const [start, name] of mouths) { if (start > seconds) break; shape = name; }
    return shape;
  }

  // Reads one JSON object per line, as they arrive.
  async function* lines(body) {
    const reader = body.pipeThrough(new TextDecoderStream()).getReader();
    let text = '';
    for (;;) {
      const { value, done } = await reader.read();
      if (done) return;
      text += value;
      const ready = text.split('\n'); text = ready.pop();
      for (const line of ready) yield JSON.parse(line);
    }
  }

  async function decode({ audio, format }) {
    const { buffer } = Uint8Array.from(atob(audio), c => c.charCodeAt(0));
    if (format === 'file') return sound.decodeAudioData(buffer);
    const samples = Float32Array.from(new Int16Array(buffer), x => x / 32768); // such as pcm_24000
    const result = sound.createBuffer(1, samples.length, Number(format.split('_')[1]));
    result.copyToChannel(samples, 0);
    return result;
  }

  function stopSpeech(finished = false) {
    if (!speech) return;
    const { request, sources, done } = speech; speech = null;
    request.abort(); for (const source of sources) source.stop();
    $('speak').disabled = false; $('stop').disabled = true;
    setMode('idle'); done(finished);
  }

  // Says the text. Gives true when it was said to the end, false when it was stopped or failed.
  // `kept`: an empty list is filled with the sound, and a full one is played again without asking the server.
  // The server also keeps these lines, so ElevenLabs is asked only once for all visits.
  function speak(text, kept, mood) {
    return new Promise(done => { say(text, done, kept, mood); });
  }
  async function* fetchSpeech(text, signal, keep, mood) {
    const reply = await fetch('api/speak', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text, keep, mood }), signal,
    }).catch(error => { throw signal.aborted ? error : new Error('The server is not running. Start it with "python server.py".'); });
    if (!reply.ok) throw new Error((await reply.json()).error);
    for await (const part of lines(reply.body)) {
      if (part.error) throw new Error(part.error);
      yield { audio: await decode(part), mouths: part.mouths };
    }
  }
  async function say(text, done, kept, mood) {
    stopTour(); stopSpeech(); setMode(call ? 'thinking' : 'idle');
    const mine = speech = { request: new AbortController(), sources: [], done };
    $('speak').disabled = true; $('stop').disabled = false;
    note(); if (!call) $('state').textContent = 'Getting ready';
    try {
      // Started inside the click, because browsers block sound that starts later.
      wakeSound();
      let mouths = [], length = 0, begin = 0, next = 0, playing = 0, complete = false;
      const finish = () => { if (speech === mine && complete && !playing) stopSpeech(true); };
      const parts = [];
      for await (const part of kept?.length ? kept : fetchSpeech(text, mine.request.signal, Boolean(kept), mood)) {
        if (speech !== mine) return;
        const { audio } = part; mouths = part.mouths; parts.push(part);
        const source = sound.createBufferSource();
        source.buffer = audio; source.connect(volume);
        source.onended = () => { playing--; finish(); };
        const start = Math.max(next, sound.currentTime + (next ? 0.02 : 0.1)); // straight after the piece before
        if (next) begin += start - next; // the next piece came late, so the mouth waits too
        else begin = start + (sound.outputLatency || 0); // when the first sound is heard
        source.start(start); next = start + audio.duration; length += audio.duration; playing++;
        mine.sources.push(source);
        if (mine.sources.length === 1) {
          const time = () => sound.currentTime - begin; // the second of the speech that is heard now
          setMode('talking', (ahead = 0) => mouthAt(mouths, time() + ahead)); character.perform(text, { time, end: () => complete ? length : 0, mouths: () => mouths });
        }
      }
      if (kept && !kept.length) kept.push(...parts); // only a whole line is kept
      complete = true; finish();
    } catch (error) {
      if (speech !== mine) return; // stopped on purpose
      stopSpeech(); note(error.message);
    }
  }

  // ---- live call

  const TICK = 50, SPEECH = 100, INTERRUPT = 150, LONGEST = 15000, BEFORE = 400; // milliseconds
  const PAUSE = 500; // milliseconds of quiet before the words are sent. A child who goes on while they are being read is still heard as one, see watchCutIn
  const EARLY = 150; // milliseconds of silence before the words are already sent, to be read during the rest of the pause. Thrown away if the child goes on
  const VOICE = 0.5; // how clear a voice must be, from 0 to 1. Higher ignores more noise, but may miss a soft voice
  const SOFTEST = 0.003; // the quietest sound that can be a child talking. Many microphones are soft, so noise is told by its pitch instead
  const READY = 'Just talk, I am listening'; // shown while Elvo waits for the child, so nobody looks for a button
  let call = null, history = [], turn = null;
  let mic = null; // { stream, meter, muted, levels, floor, near, leak, tape, length }: tape holds the last seconds of sound, near is how loud the child was
  let ear = null; // what the child is saying now: { from, spoken, sure, quiet, age, loud, run }. from is its place on the tape, run counts the ticks with a voice in a row
  let cutIn = null; // the same, while the child may be starting to talk over the character
  let hearing = null; // what is being turned into text now
  let holding = null; // what is said while "Hold to talk" is pressed, like ear
  let tongue = ''; // the language the child spoke last in this call. It helps when the next words are short or unclear
  let raised = null; // the timer that lowers the hand when nothing is said
  let echo = 0; // how loud the character was just now

  // "Stop" in the languages we know. It ends the talking, and gets no answer. Other languages go to the AI.
  const STOP = new Set(('stop stopp wait quiet enough hush shush shh pause shut halt para basta silencio arrête arrêtez chut قف توقف توقفي كفى اسكت اسكتي ' +
    'रुको रुक रुकिए रुकिये बस चुप ठहरो स्टॉप બસ રોકો રોકાઓ થોભો ચૂપ ઊભા ઉભા સ્ટોપ').split(' '));
  const POLITE = new Set(('please talking now it ok okay hey be up just a moment minute no por favor ' +
    'जाओ जाइए करो हो अब प्लीज़ प्लीज જાઓ રહો થાઓ કરો હવે પ્લીઝ').split(' '));
  function meansStop(text) {
    const words = text.toLowerCase().match(/[\p{L}\p{M}]+/gu) || [];
    return words.some(word => STOP.has(word)) && words.every(word => STOP.has(word) || POLITE.has(word));
  }

  function show(view) {
    for (const id of ['home', 'call', 'controls']) $(id).hidden = id !== view;
    $('stage').dataset.view = view;
    $('stage').classList.toggle('full', view === 'call' && fullBody);
  }
  function note(text) { for (const id of ['note', 'call-note']) $(id).textContent = text || resting; }

  function bubble(who, text) {
    const p = document.createElement('p');
    p.className = who; p.dir = 'auto'; p.textContent = text;
    $('log').append(p); $('log').scrollTop = $('log').scrollHeight;
    $(who === 'child' ? 'said' : 'answer').textContent = text;
    if (who === 'child') $('answer').textContent = '';
  }

  // The board shows what is easier to see than to hear, such as a sum. It stays until the next one or the end of the call.
  function board(text = '') { lessons?.clear(); drawBoard({ text }); }
  function drawBoard({ text = '', caption = '', aloud = false, next = false, choices = [], wrong = [] }) {
    $('board').hidden = !text; $('board-text').textContent = text; $('board-caption').textContent = caption;
    $('aloud').hidden = !aloud; $('next').hidden = !next;
    $('choices').replaceChildren(...choices.map(key => {
      const b = document.createElement('button');
      b.type = 'button'; b.textContent = key; b.disabled = wrong.includes(key);
      b.onclick = () => { if (!call?.connected) return; quiet(); wakeSound(); call.silent = 0; lessons.choose(key); };
      return b;
    }));
    $('log').scrollTop = $('log').scrollHeight; // the chat box gets smaller or bigger with the board
  }

  // Closing the board also ends the lesson on it. An ordinary answer that only shows something there is still said to its end.
  function closeBoard() {
    if (lessons.teaching() || lessons.working()) quiet();
    board(); if (call) { call.silent = 0; listen(); }
  }

  // Stops thinking, talking and listening.
  function quiet() {
    if (turn) { turn.abort(); turn = null; }
    lessons?.stop(); dropEarly(ear); ear = null; holding = null; showHold(); dropCutIn(); stopSpeech(); setMode('idle');
  }

  function showHold() {
    $('hold').setAttribute('aria-pressed', String(!!holding)); $('hold-text').textContent = holding ? 'Let go to send' : 'Noisy? Hold';
  }
  function micReady() {
    if (!call?.connected) return false;
    if (!mic) { note('The microphone is off. Allow it in your browser and call again, or press Type.'); return false; }
    if (mic.muted) mute();
    return true;
  }
  // Hold to talk: listens from the press until the button is let go, however noisy the room is.
  // Nobody has to use it: Elvo listens by itself all the time, also after a hold.
  function holdStart() {
    if (holding || !micReady()) return;
    lowerHand(); quiet(); note(); wakeSound();
    holding = begin(); showHold(); setMode('listening');
  }
  function holdEnd() {
    const mine = holding;
    if (!mine || mine.over) return;
    mine.over = true;
    setTimeout(() => { // the end of the last word is still on its way
      if (holding !== mine) return;
      holding = null; showHold();
      if (mine.age < 400) return listen(); // only a tap: just go on listening
      hear(mine, true);
    }, 200);
  }

  // Raise hand: Elvo stops, looks at the child and listens to one thing. The hand goes down when the child has spoken.
  function raiseHand() {
    if (raised) return lowerHand();
    if (!micReady()) return;
    if (speech || turn || lessons.teaching()) quiet();
    note(); wakeSound(); character.gesture('nod');
    raised = setTimeout(() => { if (!ear?.spoken) lowerHand(); }, 10000);
    $('raise').setAttribute('aria-pressed', 'true');
    listen(); $('state').textContent = 'Yes? I am listening';
  }
  function lowerHand() {
    if (raised && ear) $('state').textContent = READY;
    clearTimeout(raised); raised = null; $('raise').setAttribute('aria-pressed', 'false');
  }

  async function post(path, type, body, signal, headers) {
    const reply = await fetch(path, { method: 'POST', headers: { 'Content-Type': type, ...headers }, body, signal })
      .catch(error => { throw signal.aborted ? error : new Error('The server is not running. Start it with "python server.py".'); });
    const answer = await reply.json();
    if (!reply.ok) throw new Error(answer.error);
    return answer;
  }

  // Runs one step of the call that Stop can cancel. Gives nothing if it was cancelled or failed.
  async function step(work) {
    const mine = turn = new AbortController();
    note(); setMode('thinking');
    try {
      const result = await work(mine.signal);
      if (turn === mine) { turn = null; return result; }
    } catch (error) {
      if (turn !== mine) return; // stopped on purpose
      turn = null; setMode('idle'); note(error.message); setTimeout(listen, 1500);
    }
  }

  // `language` is known when the child spoke, not when the text was typed.
  async function ask(text, language) {
    text = text.trim().slice(0, 300);
    if (!text) return;
    if (call) call.silent = 0;
    quiet(); wakeSound(); bubble('child', text);
    if (meansStop(text)) return listen();
    if (lessons.hears(text)) return; // an answer that is known here, without the AI
    const lesson = lessons.wanted(text, LESSONS, CODES[language] || lang);
    if (lesson) return startLesson(lesson);
    const about = lessons.about(); // sent only with this question, so the chat stays short
    const messages = [...history, ...(about ? [{ role: 'assistant', text: about }] : []), { role: 'user', text }].slice(-12);
    history = [...history, { role: 'user', text }].slice(-12); // kept even if the child goes on talking before the answer
    const reply = await step(signal => post('api/chat', 'application/json', JSON.stringify({ messages, language }), signal));
    if (!reply) return;
    history = [...history, { role: 'assistant', text: reply.text }];
    bubble('friend', reply.text); setMood(reply.mood); if (reply.board && !lessons.choosing()) board(reply.board);
    const finished = await speak(reply.text, undefined, reply.mood);
    listen();
    if (finished) smile(FUNNY.test(reply.text));
  }

  // Listens until the child has spoken and then paused.
  function listen() {
    if (!call?.connected || !mic || mic.muted || turn || speech || ear || holding) return;
    ear = cutIn?.sure ? cutIn : begin(); // the child may have begun just before the character finished
    dropCutIn();
    if ($('state').textContent !== READY) { setMode('listening'); $('state').textContent = READY; }
  }
  function begin() { return { from: mic.length, spoken: 0, sure: 0, quiet: 0, age: 0, loud: 0, run: 0 }; }
  function startsNow(talk) { talk.from = Math.max(0, mic.length - BEFORE / 1000 * sound.sampleRate); } // a little earlier, for the first letter

  // The tape from one place until now, as 16-bit samples behind `head` empty bytes. 16,000 samples a second are enough for speech.
  function samples(from, head = 0) {
    const all = new Float32Array(mic.tape.reduce((sum, part) => sum + part.length, 0));
    let at = 0; for (const part of mic.tape) { all.set(part, at); at += part.length; }
    const talk = all.subarray(Math.max(0, all.length - (mic.length - from))), begin = mic.length - talk.length;
    const step = Math.max(1, Math.floor(sound.sampleRate / 16000)), rate = Math.round(sound.sampleRate / step), count = Math.floor(talk.length / step);
    const file = new DataView(new ArrayBuffer(head + count * 2));
    for (let i = 0; i < count; i++) {
      let sum = 0; for (let j = 0; j < step; j++) sum += talk[i * step + j];
      file.setInt16(head + i * 2, Math.max(-1, Math.min(1, sum / step)) * 32767, true);
    }
    return { file, rate, count, next: begin + count * step }; // next is where the piece after it begins
  }
  function wav(from) {
    const { file, rate, count } = samples(from, 44);
    const words = (place, text) => [...text].forEach((c, i) => file.setUint8(place + i, c.charCodeAt(0)));
    words(0, 'RIFF'); file.setUint32(4, 36 + count * 2, true); words(8, 'WAVEfmt '); file.setUint32(16, 16, true);
    file.setUint16(20, 1, true); file.setUint16(22, 1, true); file.setUint32(24, rate, true); file.setUint32(28, rate * 2, true);
    file.setUint16(32, 2, true); file.setUint16(34, 16, true); words(36, 'data'); file.setUint32(40, count * 2, true);
    return new Blob([file], { type: 'audio/wav' });
  }

  function dropCutIn() { cutIn = null; volume?.gain.setTargetAtTime(1, sound.currentTime, 0.05); }

  // True if the sound is a voice. A voice repeats itself 80 to 500 times a second, which is its pitch. Bangs, wind, water,
  // traffic and rustling do not. Children's voices are at about 200 to 450, and adults are heard too.
  function isVoice(meter) {
    const wave = new Float32Array(2048); meter.getFloatTimeDomainData(wave);
    const step = Math.max(1, Math.round(sound.sampleRate / 8000)), rate = sound.sampleRate / step;
    const x = Array.from({ length: Math.floor(wave.length / step) }, (_, i) => { let sum = 0; for (let j = 0; j < step; j++) sum += wave[i * step + j]; return sum / step; });
    // How much the sound is like itself a little later, from -1 to 1.
    const alike = lag => {
      let both = 0, a = 0, b = 0;
      for (let i = 0; i + lag < x.length; i++) { both += x[i] * x[i + lag]; a += x[i] ** 2; b += x[i + lag] ** 2; }
      return both / (Math.sqrt(a * b) || 1);
    };
    let lowest = 1;
    for (let lag = 2; lag <= rate / 80; lag++) {
      const now = alike(lag);
      lowest = Math.min(lowest, now);
      if (lag >= rate / 500 && now > VOICE && now - lowest > 0.4) return true; // it went away and came back
    }
    return false;
  }
  // Louder than the room, not much further away than the child who was heard before, and a voice.
  function hearsVoice(level) {
    mic.near *= 0.997; // forgotten in about 20 seconds, so a quieter child is heard too
    // The room still sounds of Elvo for a moment after it stops, so that is not taken for the child.
    return level > Math.max(SOFTEST, mic.floor * 2.5, mic.near * 0.2, echo * mic.leak * 2) && isVoice(mic.meter);
  }

  // Lets the child talk over the character, or go on talking while it thinks.
  function watchCutIn(level) {
    if (!call?.connected || !mic || mic.muted || holding || !(turn || speech?.sources.length)) return cutIn && dropCutIn();
    // The microphone may still hear the character. How much differs between computers, so it is measured while it talks.
    // While Elvo only thinks there is nothing to talk over, so a soft voice that goes on after a pause is heard too.
    const loud = level > Math.max(speech?.sources.length ? 0.012 : SOFTEST, mic.floor * 2.5, echo * mic.leak * 2);
    if (echo > 0.05 && !loud) mic.leak = Math.max(0.03, level / echo, mic.leak * 0.97);
    if (loud && hearsVoice(level)) {
      if (!cutIn) {
        cutIn = begin(); startsNow(cutIn);
        // Talk softly at once, because the browser mutes the microphone when both are loud.
        volume.gain.setTargetAtTime(0.15, sound.currentTime, 0.01);
      }
      cutIn.spoken += TICK; cutIn.sure += TICK; cutIn.quiet = 0;
      if (cutIn.sure < INTERRUPT) return;
      const mine = cutIn;
      if (hearing) mine.from = hearing.from; // the child only paused, so both parts belong together
      quiet(); ear = mine; ear.spoken = SPEECH; setMode('listening'); // even one short word counts, such as "stop"
    } else if (cutIn && (cutIn.quiet += TICK) >= 300) dropCutIn(); // a click or a bump: talk on
  }

  function read(talk, signal) { return post('api/listen', 'audio/wav', wav(talk.from), signal, { 'X-Language': tongue, 'X-Only': lang }); }

  // Sends the words on while the child still speaks, so they are read almost at once after the last one. One piece goes after the other.
  let canStream = false; // Inworld can do this. The other services get the whole sound at the end
  function sendPiece(live, end = '') {
    const { file, rate, next } = samples(live.at); live.at = next;
    return post('api/listen', 'audio/pcm', file, live.stop.signal, { 'X-Talk': live.id, 'X-Part': live.part++, 'X-Rate': rate, 'X-Language': tongue, 'X-Only': lang, 'X-End': end });
  }
  function stream(talk) {
    const live = talk.live ??= { id: crypto.randomUUID(), at: talk.from, part: 0, stop: new AbortController(), sending: null, failed: false };
    if (live.sending || live.failed || live.part && mic.length - live.at < sound.sampleRate / 10) return;
    live.sending = sendPiece(live).catch(() => { live.failed = true; }).finally(() => { live.sending = null; });
  }
  async function endStream(talk, live, signal) {
    await live.sending;
    if (!live.failed) try { return await sendPiece(live, 'yes'); } catch (error) { if (signal.aborted) throw error; }
    if (signal.aborted || !mic) throw new Error('stopped');
    return read(talk, signal); // it did not work, so the whole sound is sent
  }
  function readEarly(talk) {
    const live = talk.live, stop = live?.stop || new AbortController(), words = live ? endStream(talk, live, stop.signal) : read(talk, stop.signal);
    words.catch(() => {}); // handled in hear(), if it is still wanted then
    talk.live = null; talk.early = { stop, words }; talk.tries = (talk.tries || 0) + 1;
  }
  function dropEarly(talk) {
    talk?.early?.stop.abort();
    if (talk?.live?.part) fetch('api/listen', { method: 'POST', headers: { 'Content-Type': 'audio/pcm', 'X-Talk': talk.live.id, 'X-Part': talk.live.part, 'X-Rate': 16000, 'X-End': 'drop' }, body: '' }).catch(() => {});
    talk?.live?.stop.abort();
    if (talk) talk.early = talk.live = null;
  }

  async function hear(talk, held = false) {
    hearing = talk; lowerHand();
    const heard = await step(signal => {
      if (!talk.early) readEarly(talk);
      signal.addEventListener('abort', () => dropEarly(talk));
      return talk.early.words;
    });
    if (hearing === talk) hearing = null;
    if (!heard) return;
    if (!heard.text) { listen(); if (held) note('I did not hear you. Please say it again.'); return; }
    if (mic) mic.near = Math.max(mic.near, talk.loud);
    tongue = heard.language || tongue;
    ask(heard.text, heard.language);
  }

  // ---- lessons, see lessons.js
  let lessons = null;
  const language = () => CODES[tongue] || lang;
  function pickLesson() {
    if (!call?.connected) return;
    quiet(); note(); // no talking behind the question
    $('lesson-list').replaceChildren(...LESSONS.map(lesson => {
      const b = document.createElement('button'), name = document.createElement('b');
      b.type = 'button'; b.className = 'pick'; b.dir = 'auto'; name.textContent = `${lesson.icon} ${lesson.title[language()] || lesson.title.en}`;
      b.append(name); b.onclick = () => { $('lessons').close('picked'); startLesson(lesson); };
      return b;
    }));
    $('lessons').returnValue = ''; $('lessons').showModal();
  }
  function startLesson(lesson) {
    if (!call?.connected) return;
    quiet(); wakeSound(); setMood('happy'); call.silent = 0; call.waits = 0;
    $('said').textContent = $('answer').textContent = '';
    lessons.teach(lesson, language());
  }

  // Counts the quiet time while Elvo listens, and says one of the waiting lines when it gets long.
  async function waiting() {
    call.silent += TICK;
    if (!(call.silent >= (lessons.working() ? WORKING : QUIET)[call.waits]) || !$('typing').hidden) return; // nobody is interrupted while typing
    const words = LINES.waiting[language()] || LINES.waiting.en;
    dropEarly(ear); ear = null; setMood('happy');
    await sayFixed(words[call.waits++]); listen();
  }

  // Watches the microphone and moves the sound meters.
  function tick() {
    const voice = speech?.sources.length ? loudness(voiceMeter) : 0;
    echo = Math.max(voice, echo * 0.85);
    $('stage').style.setProperty('--talking', speech?.sources.length ? Math.min(1, voice * 5).toFixed(2) : 0);
    const level = mic && !mic.muted ? loudness(mic.meter) : 0;
    $('you').style.setProperty('--mic', ear || holding ? Math.min(1, level * 7).toFixed(2) : 0);
    $('you').className = `you ${!mic || mic.muted ? 'off' : ear || holding ? 'on' : ''}`;
    $('hold').style.setProperty('--mic', holding ? Math.min(1, level * 7).toFixed(2) : 0);
    if (mic) { // the quietest moment of the last 3 seconds is the noise of the room
      mic.levels = [...mic.levels, level].slice(-60);
      mic.floor = Math.min(...mic.levels);
    }
    if (holding) { holding.age += TICK; holding.loud = Math.max(holding.loud, level); if (holding.age >= LONGEST) holdEnd(); return; }
    if (!ear) return watchCutIn(level);
    ear.age += TICK;
    if (hearsVoice(level)) {
      if (!ear.spoken) startsNow(ear);
      ear.spoken += TICK; ear.loud = Math.max(ear.loud, level);
      if (++ear.run > 1) ear.quiet = 0; // one short blip of noise does not start the pause again
    } else { ear.run = 0; ear.quiet += TICK; }
    const enough = ear.spoken >= SPEECH;
    // Real silence, not only no voice: the "s" at the end of "yes" has no pitch, but it must not be cut off.
    ear.still = level > Math.max(SOFTEST, mic.floor * 2.5) ? 0 : (ear.still || 0) + TICK;
    if (!ear.still && ear.early) dropEarly(ear); // the child goes on
    if (enough && !ear.early && (ear.tries || 0) < 3) { if (ear.still >= EARLY) readEarly(ear); else if (canStream) stream(ear); }
    if (enough && (ear.quiet >= PAUSE || ear.age >= LONGEST)) { const mine = ear; ear = null; return hear(mine); }
    if (!enough && ear.quiet >= PAUSE) ear.spoken = 0; // a click or a bump
    if (!ear.spoken) { ear.age = 0; if (!raised) waiting(); }
  }

  async function openMic(current) {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, voiceIsolation: true } });
      await tapeReady;
      if (call !== current) return stream.getTracks().forEach(track => track.stop());
      const meter = sound.createAnalyser();
      const source = sound.createMediaStreamSource(stream), mine = { stream, meter, muted: false, levels: [], floor: 0, near: 0, leak: 0.12, tape: [], length: 0 };
      const clean = sound.createBiquadFilter(); clean.type = 'highpass'; clean.frequency.value = 120; // no rumble or hum
      source.connect(clean).connect(meter);
      const recorder = new AudioWorkletNode(sound, 'tape', { numberOfOutputs: 0, channelCount: 1, channelCountMode: 'explicit' });
      recorder.port.onmessage = ({ data }) => {
        mine.tape.push(data); mine.length += data.length;
        while (mine.tape.length * data.length > sound.sampleRate * (LONGEST / 1000 + 5)) mine.tape.shift();
      };
      clean.connect(recorder);
      mic = mine;
    } catch {
      return 'The microphone is off. Allow it in your browser and call again, or press Type.';
    }
  }

  function answerTone() {
    for (const [at, pitch] of [[0, 523], [0.18, 659], [0.36, 784]]) {
      const tone = sound.createOscillator(), fade = sound.createGain(), start = sound.currentTime + at;
      tone.frequency.value = pitch; tone.connect(fade).connect(sound.destination);
      fade.gain.setValueAtTime(0.08, start); fade.gain.exponentialRampToValueAtTime(0.001, start + 0.3);
      tone.start(start); tone.stop(start + 0.3);
    }
  }

  // One "ring-ring", like the sound a caller hears on a phone.
  function ringOnce(out) {
    for (const at of [0, 0.6]) for (const pitch of [400, 425]) {
      const tone = sound.createOscillator(), fade = sound.createGain(), start = sound.currentTime + at;
      tone.frequency.value = pitch; tone.connect(fade).connect(out);
      fade.gain.setValueAtTime(0, start); fade.gain.linearRampToValueAtTime(0.06, start + 0.02);
      fade.gain.setValueAtTime(0.06, start + 0.38); fade.gain.linearRampToValueAtTime(0, start + 0.4);
      tone.start(start); tone.stop(start + 0.4);
    }
  }

  // Puts the round picture around the character's face, wherever the face is on this screen.
  function placeRing() {
    const canvas = $(MODELS[shown]?.canvas || 'character'), { clientWidth: width, clientHeight: height } = $('stage');
    const size = Math.min(canvas.offsetWidth / 1536, canvas.offsetHeight / 1618); // screen pixels for one picture pixel
    const face = character.face?.() || { x: canvas.offsetWidth / 2 + FACE.x * size, y: canvas.offsetHeight / 2 + FACE.y * size, r: FACE.r * size };
    const r = Math.min(width * 0.27, height * 0.18);
    const places = {
      x: canvas.offsetLeft + face.x, y: canvas.offsetTop + face.y,
      cx: width / 2, cy: height * 0.36, r,
    };
    for (const [name, value] of Object.entries(places)) $('stage').style.setProperty(`--${name}`, `${value}px`);
    $('stage').style.setProperty('--s', r / face.r);
  }

  // Talks to the child on the home page until they call, and again after a call. Browsers block sound until the first click
  // on a page, so until then Elvo only shows the words in a bubble. A click anywhere lets Elvo say them.
  let inviting = 0, line = 0, voice = true; // the newest invite(), the next line, false when the voice does not work
  const said = new Map(); // the sound of each fixed line, only while the page is open
  function sayFixed(text) {
    if (!said.has(text)) said.set(text, []);
    return speak(text, said.get(text));
  }
  let clicked = false, onClick = () => {};
  function firstClick(event) {
    if (event.target.closest('button')) return; // a button does its own thing
    removeEventListener('click', firstClick); wakeSound(); clicked = true; onClick();
  }
  async function invite(pause = 0.4) {
    const mine = ++inviting, home = () => mine === inviting && $('stage').dataset.view === 'home' && !call;
    const wait = seconds => new Promise(done => setTimeout(done, seconds * 1000));
    const canSpeak = () => voice && (clicked || sound.state === 'running');
    const words = LINES.invite[lang] || LINES.invite.en;
    $('invite').textContent = ''; wakeSound(); await wait(pause);
    while (home()) {
      if (document.hidden) { await wait(0.5); continue; }
      const text = words[line % words.length], round = Math.floor(line / words.length);
      $('invite').textContent = text;
      if (line % words.length === 0) character.gesture('wave');
      else if (!canSpeak() && FUNNY.test(text)) smile(true);
      else if (!canSpeak()) character.gesture(['open', 'offer', 'lean'][line % 3]);
      if (!canSpeak()) await Promise.race([wait(8), new Promise(done => { onClick = done; })]);
      if (!home()) break;
      if (canSpeak()) {
        const finished = await sayFixed(text);
        if (!home()) break;
        if (!finished) voice = false; // no credits or no internet: only the bubble from now on
        else smile(FUNNY.test(text));
      }
      line++;
      await wait(RESTS[Math.min(round, RESTS.length - 1)]);
    }
    if (mine === inviting) $('invite').textContent = '';
  }

  let ringing = null;
  function startRinging() {
    const out = sound.createGain(); out.connect(sound.destination);
    $('ring-state').innerHTML = 'Calling<span>.</span><span>.</span><span>.</span>';
    $('stage').classList.remove('answered'); $('stage').classList.add('ringing');
    placeRing(); addEventListener('resize', placeRing); ringOnce(out);
    ringing = { out, timer: setInterval(ringOnce, RING, out), hint: setTimeout(() => { $('ring-state').textContent = 'Allow the microphone to start'; }, RING * 2 + 600) };
  }
  function stopRinging() {
    if (!ringing) return;
    clearInterval(ringing.timer); clearTimeout(ringing.hint); ringing.out.disconnect(); ringing = null;
    removeEventListener('resize', placeRing); $('stage').classList.remove('ringing');
  }

  async function startCall() {
    stopTour(); quiet(); wakeSound(); show('call'); note();
    const mine = call = { connected: false, seconds: 0, silent: 0, waits: 0 }; board();
    stayAwake();
    for (const id of ['log', 'said', 'answer']) $(id).replaceChildren();
    $('clock').textContent = 'Calling';
    tongue = Object.keys(CODES).find(name => CODES[name] === lang); showTongue();
    setMode('idle'); setMood('happy'); startRinging();
    const [problem] = await Promise.all([openMic(mine), new Promise(done => setTimeout(done, RING + 1100))]);
    if (call !== mine) return;
    mine.connected = true; stopRinging(); $('stage').classList.add('answered'); answerTone(); navigator.vibrate?.(60);
    const clock = () => { $('clock').textContent = `${Math.floor(mine.seconds / 60)}:${String(mine.seconds++ % 60).padStart(2, '0')}`; };
    clock(); mine.timers = [setInterval(clock, 1000), setInterval(tick, TICK)];
    const [hello] = LINES.hello[lang] || LINES.hello.en;
    history = [{ role: 'assistant', text: hello }];
    bubble('friend', hello); character.gesture('wave');
    if (problem) typing(true);
    const greeting = sayFixed(hello);
    if (problem) note(problem);
    const finished = await greeting;
    if (call === mine) { listen(); if (finished) smile(); }
  }

  // Keeps a phone's screen on during a call. The browser drops this when the page is hidden, so it is asked again.
  let awake = null;
  async function stayAwake() {
    if (!call || awake || document.hidden || !navigator.wakeLock) return;
    try {
      const lock = await navigator.wakeLock.request('screen');
      if (!call || awake) return lock.release();
      awake = lock; lock.onrelease = () => { if (awake === lock) awake = null; };
    } catch { /* low battery, or not allowed: the call goes on */ }
  }
  document.addEventListener('visibilitychange', stayAwake);

  function endCall() {
    const old = call; call = null;
    awake?.release(); awake = null; navigator.vibrate?.(30);
    lowerHand(); quiet(); setMood('happy'); note();
    old?.timers?.forEach(clearInterval);
    mic?.stream.getTracks().forEach(track => track.stop()); mic = null;
    $('mute').setAttribute('aria-pressed', 'false'); stopRinging(); $('stage').classList.remove('answered');
    typing(false); board(); $('lessons').close(); history = []; show('home'); invite(8);
  }

  function zoom() {
    fullBody = !fullBody;
    $('stage').classList.toggle('full', fullBody);
    $('zoom').textContent = fullBody ? 'Close up' : 'Full body';
  }

  function showTongue() { $('tongue').textContent = OWN[lang]; $('tongue').disabled = languages.length < 2; press('language', lang); }
  function setLanguage(code) {
    lang = code; tongue = Object.keys(CODES).find(name => CODES[name] === code); showTongue();
    try { localStorage.setItem('language', code); } catch { /* not allowed: only for this visit */ }
  }
  // In a call, a tap on the language goes to the next one.
  function nextLanguage() {
    setLanguage(languages[(languages.indexOf(lang) + 1) % languages.length]);
    if (call?.connected) { quiet(); listen(); }
  }

  function typing(open) { $('typing').hidden = !open; $('type').setAttribute('aria-pressed', String(open)); if (open) { $('log').scrollTop = $('log').scrollHeight; $('question').focus(); } }
  function mute() {
    if (!mic) return note('The microphone is off. Allow it in your browser and call again.');
    mic.muted = !mic.muted; mic.stream.getTracks().forEach(track => { track.enabled = !mic.muted; });
    $('mute').setAttribute('aria-pressed', String(mic.muted));
    if (mic.muted) { lowerHand(); if (ear || holding) { dropEarly(ear); ear = null; holding = null; showHold(); setMode('idle'); } } else listen();
  }
  function interrupt() { if (call && (speech || turn || lessons.teaching())) { quiet(); listen(); } }

  function addButtons(group, names, choose) {
    for (const [name, label] of Object.entries(names)) {
      const b = document.createElement('button');
      b.type = 'button'; b.dataset.name = name; b.textContent = label; b.onclick = () => { stopTour(); choose(name); };
      $(group).append(b);
    }
  }

  // The character is chosen when a call starts, and on the test page. Rive is loaded with the page, the others when they are first needed.
  const MODELS = {
    rive: { canvas: 'character', label: 'Rive character', load: () => createCharacter($('character')) },
    blender: { canvas: 'mascot', label: 'Blender character', load: () => import('./blender/character3d.js').then(file => file.createCharacter3D($('mascot'), characterWords)) },
    '3d': { canvas: 'elvo3d', label: 'still 3D character', load: () => import('./elvo/character3d.js').then(file => file.createCharacter3D($('elvo3d'))) },
  };
  const ready = {}, loading = {};
  let engine = 'rive', shown = 'rive'; // the one that was asked for, and the one on the screen
  function load(name) { return loading[name] ??= MODELS[name].load().catch(error => { loading[name] = null; throw error; }); }
  function gestureButtons() {
    $('gesture').replaceChildren();
    addButtons('gesture', Object.fromEntries(character.gestures.map(name => [name, (name[0].toUpperCase() + name.slice(1)).replaceAll('_', ' ')])), name => character.gesture(name));
  }
  // Gives true when this character is on the screen, false when it did not load or another one was chosen meanwhile.
  async function useEngine(name) {
    engine = name; press('engine', name);
    if (!ready[name]) {
      note(`Loading the ${MODELS[name].label}`);
      try { ready[name] = await load(name); }
      catch (error) {
        console.error(error);
        if (engine === name) { engine = shown; press('engine', shown); note(`The ${MODELS[name].label} did not load. Check the internet and that this browser has WebGL.`); }
        return false;
      }
      if (engine !== name) return false;
    }
    note();
    if (name === shown) return true;
    stopTour(); quiet(); character.show?.(false); // the one that leaves comes to rest
    for (const [key, { canvas }] of Object.entries(MODELS)) $(canvas).hidden = key !== name && key !== 'rive'; // before show(), which measures it. Rive only turns invisible
    $('stage').classList.toggle('blender', name === 'blender'); $('stage').classList.toggle('still', name === '3d');
    character = ready[name]; shown = name; character.show?.(true);
    gestureButtons(); setMode('idle'); setMood(mood);
    return true;
  }

  // "Tap to call" first asks which character to call.
  let picked = null;
  function choose() {
    stopTour(); inviting++; stopSpeech(); $('invite').textContent = ''; // no talking behind the question
    load('blender').catch(() => {}); // starts early, so the call does not have to wait
    picked = null; $('choose').showModal();
  }
  async function chosen() {
    if (!picked) return invite(8); // closed without a choice
    $('start').disabled = true;
    const here = await useEngine(picked);
    $('start').disabled = false;
    if (call || $('stage').dataset.view !== 'home') return; // the test page was opened while it loaded
    if (here) startCall(); else invite(8);
  }

  if (self !== top) $('screens').hidden = true; // already inside screens.html

  // Android and desktop Chrome or Edge offer to install the page as an app. On an iPhone it is Share, then Add to Home Screen.
  let installer = null;
  addEventListener('beforeinstallprompt', event => { event.preventDefault(); installer = event; $('install').hidden = false; });
  addEventListener('appinstalled', () => { $('install').hidden = true; });
  $('install').onclick = () => { installer?.prompt(); installer = null; $('install').hidden = true; };

  // RIVA_ANIMATION in .env: true is only Rive, false is only Blender. Without it, Rive is on the home page and each call asks.
  const texts = Promise.all(['lines.json', 'lessons.json'].map(file => fetch(file).then(r => r.json()))); // at the same time as the status
  texts.catch(() => {}); // handled below
  const status = await fetch('api/status').then(r => r.json()).catch(() => ({}));
  const [LINES, { words: WORDS, lessons: LESSONS }] = await texts
    .catch(() => [{ hello: { en: ['Hi!'] }, invite: { en: ['Hi!'] }, waiting: { en: [] } }, { words: {}, lessons: [] }]);
  lessons = createLessons({
    lines: LINES, words: WORDS, show: drawBoard, listen,
    say: text => { dropEarly(ear); ear = null; return sayFixed(text); },
    gesture: name => { setMode('idle'); $('state').textContent = 'Teaching'; character.gesture(name); },
  });
  canStream = Boolean(status.live);
  if (status.languages?.length) languages = status.languages.filter(code => OWN[code]);
  let before; try { before = localStorage.getItem('language'); } catch { /* not allowed */ }
  lang = [before, navigator.language.slice(0, 2), 'en'].find(code => languages.includes(code)) || languages[0];
  addButtons('language', Object.fromEntries(languages.map(code => [code, OWN[code]])), code => { setLanguage(code); if (!character) return; inviting++; stopSpeech(); line = 0; wakeSound(); clicked = true; invite(0.2); });
  for (const b of $('language').children) b.lang = b.dataset.name;
  $('language').hidden = languages.length < 2; showTongue(); $('tongue').onclick = nextLanguage;
  let only = { true: 'rive', false: 'blender' }[status.riva_animation];
  $('engine').parentElement.hidden = Boolean(only);
  const SHOW_NAME = false; // true shows the name of the character in the bottom right corner, and a tap on it changes the character
  const nameIt = () => { $('which').textContent = { rive: 'Riva', blender: 'blender' }[only] || ''; $('which').hidden = !SHOW_NAME || !only; }; // to compare the two
  nameIt();
  try {
    if (only === 'blender') {
      $('stage').classList.add('blender'); $('mascot').hidden = false;
      character = ready.blender = await load('blender'); engine = shown = 'blender'; character.show(true);
    } else character = ready.rive = await createCharacter($('character'));
  } catch (error) {
    console.error(error);
    $('state').textContent = 'Not loaded'; $('waiting').firstElementChild.textContent = 'Elvo could not come. Please reload the page.'; $('note').textContent = 'The character did not load. Start the page with "python server.py", then reload. The 3D character also needs a browser with WebGL.'; return;
  }

  // The waiting face leaves when the character has been drawn.
  requestAnimationFrame(() => requestAnimationFrame(() => { $('waiting').classList.add('gone'); setTimeout(() => $('waiting').remove(), 500); }));

  $('start').onclick = only ? () => startCall() : choose; $('start').disabled = false;
  for (const b of document.querySelectorAll('#choose [data-name]')) b.onclick = () => { picked = b.dataset.name; wakeSound(); $('choose').close(); };
  // A tap on the name changes to the other character until the page is reloaded, also during a call.
  $('which').onclick = async () => {
    if (call && !call.connected) return; // the ringing picture is fitted to the face of this one
    const next = only === 'rive' ? 'blender' : 'rive';
    inviting++; wakeSound(); $('which').disabled = $('start').disabled = true;
    if (await useEngine(next)) { only = next; nameIt(); }
    $('which').disabled = $('start').disabled = false;
    if (call) listen(); else if ($('stage').dataset.view === 'home') invite(0.5);
  };
  $('choose-cancel').onclick = () => $('choose').close();
  $('choose').onclose = chosen;
  $('end').onclick = endCall; $('mute').onclick = mute;
  $('type').onclick = () => typing($('typing').hidden);
  $('zoom').onclick = zoom;
  $('close-board').onclick = closeBoard;
  $('learn').onclick = pickLesson; for (const name of ['aloud', 'next']) $(name).onclick = () => { if (!call?.connected) return; if (!lessons.teaching()) quiet(); wakeSound(); lessons[name](); }; $('learn').hidden = !LESSONS.length;
  $('lessons-cancel').onclick = () => $('lessons').close();
  $('lessons').onclose = () => { if ($('lessons').returnValue !== 'picked') listen(); };
  const hold = $('hold');
  hold.onpointerdown = event => { if (event.button) return; hold.setPointerCapture(event.pointerId); holdStart(); };
  hold.onpointerup = hold.onpointercancel = hold.onlostpointercapture = holdEnd;
  hold.onkeydown = event => { if (event.key === ' ' || event.key === 'Enter') { event.preventDefault(); if (!event.repeat) holdStart(); } };
  hold.onkeyup = hold.onblur = holdEnd;
  hold.oncontextmenu = event => event.preventDefault(); // a long press on a phone
  $('raise').onclick = raiseHand;
  $('hush').onclick = $('character').onclick = $('mascot').onclick = interrupt;
  $('ask').onsubmit = event => { event.preventDefault(); const text = $('question').value; $('question').value = ''; if (call?.connected) ask(text); };
  if ($('open-controls')) $('open-controls').onclick = () => { stopSpeech(); show('controls'); spent(); }; // the link may be left out of the page
  $('close-controls').onclick = () => { stopTour(); quiet(); useEngine(only || 'rive'); note(); show('home'); invite(8); };

  // How much of the voice came from recordings, which is what decides the cost.
  async function spent() {
    const { letters } = await fetch('api/status').then(r => r.json()).catch(() => ({}));
    if (letters) $('letters').textContent = `Voice since the server started: ${letters.bought} letters bought, ${letters.recorded} from recordings.`;
  }

  const quietly = choose => name => { stopSpeech(); choose(name); };
  addButtons('mode', MODES, quietly(setMode)); addButtons('mood', MOODS, setMood); addButtons('mouth', MOUTHS, quietly(setMouth));
  gestureButtons();
  for (const b of $('engine').children) b.onclick = () => useEngine(b.dataset.name);
  $('show').onclick = () => { if (tourTimer) { stopTour(); setMode('idle'); setMood('happy'); } else { stopSpeech(); tour(); } };
  $('say').onsubmit = event => { event.preventDefault(); speak($('text').value); };
  $('stop').onclick = () => stopSpeech();
  $('text').onkeydown = event => { if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) { event.preventDefault(); if (!speech) $('say').requestSubmit(); } };
  setMode('idle'); setMood('happy');
  const missing = [status.demo && (status.voice || 'ElevenLabs'), status.chat_demo && 'OpenAI'].filter(Boolean);
  if (missing.length) resting = `Demo mode: add your ${missing.join(' and ')} key${missing[1] ? 's' : ''}`;
  if (!speech && !$('note').textContent) note();
  addEventListener('click', firstClick);
  if (!inviting && !call) invite();
})();
