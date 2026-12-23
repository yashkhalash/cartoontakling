// The short story when the page opens: a bored child, "Study!", then the child opens Elvo and Elvo jumps out of the tablet.
// app.js calls intro.ready() when the character is loaded, and waits for intro.done before Elvo says hello.
(() => {
  const WORDS = {
    en: ['Homework again… so boring!', 'Study! Study! Study!', 'What if learning was fun?', 'Elvo is here!', 'Study!', 'Skip', 'Tap to start'],
    hi: ['फिर से होमवर्क… कितना बोरिंग!', 'पढ़ो! पढ़ो! पढ़ो!', 'अगर सीखना मज़ेदार हो तो?', 'एल्वो आ गई!', 'पढ़ो!', 'आगे बढ़ो', 'शुरू करो'],
    gu: ['ફરીથી હોમવર્ક… કેટલું બોરિંગ!', 'ભણો! ભણો! ભણો!', 'જો શીખવાની મજા આવે તો?', 'એલ્વો આવી ગઈ!', 'ભણો!', 'આગળ વધો', 'શરૂ કરો'],
  };
  const STEPS = [2700, 2700, 2500, 1100]; // milliseconds for each part of the story, or longer until its words are said
  const ALONE = 10000; // without a tap, the story starts by itself after this time, and is silent until one comes
  const words = WORDS[navigator.language.slice(0, 2)] || WORDS.en;
  const stage = document.getElementById('stage');
  let finish, timer, loaded = false, over = false;
  const done = new Promise(resolve => { finish = resolve; });
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) { finish(); window.intro = { done, ready() {}, skip() {} }; return; }

  const star = (x, y, s, color) => `<path d="M${x} ${y - s}l${s * .3} ${s * .7} ${s * .7} ${s * .3}-${s * .7} ${s * .3}-${s * .3} ${s * .7}-${s * .3}-${s * .7}-${s * .7}-${s * .3} ${s * .7}-${s * .3}z" fill="${color}"/>`;
  const book = (x, y, w, color) => `<rect x="${x}" y="${y}" width="${w}" height="22" rx="4" fill="${color}"/><rect x="${x + 8}" y="${y + 5}" width="${w - 8}" height="12" fill="#fff6e8"/>`;
  const box = document.createElement('div');
  box.id = 'intro'; box.dataset.step = 1;
  box.innerHTML = `
<svg viewBox="0 0 640 520" preserveAspectRatio="xMidYMid meet" aria-hidden="true">
  <g><rect x="60" y="110" width="130" height="120" rx="12" fill="#fffaf7"/><rect x="70" y="120" width="110" height="100" rx="6" fill="#bcd8ea"/><circle cx="150" cy="148" r="15" fill="#ffd75e"/><path d="M125 120v100M70 170h110" stroke="#fffaf7" stroke-width="6"/></g>
  <circle cx="256" cy="112" r="28" fill="#fffaf7" stroke="#8b6fb8" stroke-width="6"/><path d="M256 112h12" stroke="#2e2150" stroke-width="5" stroke-linecap="round"/><path class="part i-hand" d="M256 112v-19" stroke="#d6325c" stroke-width="4" stroke-linecap="round"/>
  <g class="i-parent">
    <path d="M455 420c-6-120 10-190 72-190s82 70 76 190z" fill="#4f8f9c"/>
    <g class="i-arm"><path d="M480 268C458 260 438 262 416 268" fill="none" stroke="#4f8f9c" stroke-width="28" stroke-linecap="round"/><circle cx="408" cy="270" r="14" fill="#c98a5e"/><path d="M402 271l-19 5" stroke="#c98a5e" stroke-width="9" stroke-linecap="round"/></g>
    <path d="M471 178c0-46 24-72 58-72s60 28 58 74c-1 32 10 40 4 62h-124c-8-22 4-34 4-64z" fill="#3b2733"/>
    <rect x="513" y="205" width="30" height="36" fill="#b97b50"/><circle cx="527" cy="176" r="45" fill="#c98a5e"/><path d="M482 170c8-34 30-42 48-42 24 0 42 18 43 40-30 2-52-8-60-20-6 12-18 20-31 22z" fill="#3b2733"/>
    <circle cx="507" cy="180" r="5" fill="#2e2150"/><circle cx="541" cy="180" r="5" fill="#2e2150"/>
    <g class="i-sad"><path d="M497 165l15 1M552 165l-15 1" stroke="#3b2733" stroke-width="5" stroke-linecap="round"/><ellipse cx="523" cy="203" rx="8" ry="6" fill="#7a2f3f"/></g>
    <path class="i-smile" d="M508 198q15 15 31 0" fill="none" stroke="#7a2f3f" stroke-width="5" stroke-linecap="round"/>
    <g class="i-shout"><path d="M372 158h92a22 22 0 0 1 22 22v18a22 22 0 0 1-22 22h-6l10 16-30-16h-66a22 22 0 0 1-22-22v-18a22 22 0 0 1 22-22z" transform="translate(-6 -2)" fill="#d6325c"/><text x="412" y="196" text-anchor="middle" font-size="26" font-weight="600" fill="#fff"></text></g>
  </g>
  <g class="i-kid">
    <path d="M205 420c-4-74 22-116 75-116s79 42 75 116z" fill="#f2994a"/>
    <g class="i-head">
      <rect x="266" y="282" width="28" height="34" fill="#c88a5c"/><circle cx="219" cy="242" r="11" fill="#dba071"/><circle cx="341" cy="242" r="11" fill="#dba071"/><circle cx="280" cy="238" r="62" fill="#dba071"/>
      <path d="M216 236c-6-48 28-74 66-74 40 0 70 28 62 74-12-6-18-20-22-32-22 10-66 10-84-2-4 14-12 28-22 34z" fill="#2f2230"/><path d="M270 166q10-20 26-14" stroke="#2f2230" stroke-width="7" fill="none" stroke-linecap="round"/>
      <g class="i-sad"><circle cx="257" cy="246" r="7" fill="#2e2150"/><circle cx="305" cy="246" r="7" fill="#2e2150"/><path d="M246 238h22v7h-22zM294 238h22v7h-22z" fill="#dba071"/><path d="M247 245h20M295 245h20M246 229l18-5M316 229l-18-5" stroke="#2f2230" stroke-width="4" stroke-linecap="round"/><path d="M267 276q14-11 28 0" fill="none" stroke="#7a2f3f" stroke-width="5" stroke-linecap="round"/></g>
      <g class="i-glad"><circle cx="257" cy="243" r="10" fill="#2e2150"/><circle cx="305" cy="243" r="10" fill="#2e2150"/><circle cx="260" cy="239" r="3.500" fill="#fff"/><circle cx="308" cy="239" r="3.500" fill="#fff"/><path d="M246 224q10-8 20-2M296 222q10-6 20 2" stroke="#2f2230" stroke-width="4" fill="none" stroke-linecap="round"/><path d="M260 264h42q-3 24-21 24t-21-24z" fill="#7a2f3f"/><path d="M270 282q11-9 22 0-11 9-22 0z" fill="#f08a9b"/><circle cx="240" cy="264" r="8" fill="#f08a7a88"/><circle cx="322" cy="264" r="8" fill="#f08a7a88"/></g>
    </g>
    <g class="i-cheek"><path d="M345 410q22-50-2-106" fill="none" stroke="#f2994a" stroke-width="26" stroke-linecap="round"/><circle cx="336" cy="288" r="16" fill="#dba071"/></g>
  </g>
  <g><text class="part i-sigh" x="352" y="190" font-size="30" font-weight="600" fill="#8b6fb8">z</text><text class="part i-sigh" x="372" y="170" font-size="38" font-weight="600" fill="#8b6fb8">z</text></g>
  <path d="M-3000 400H4000V3000H-3000z" fill="#b98362"/><path d="M-3000 400H4000v14H-3000z" fill="#d6a27e"/>
  <g>${book(92, 378, 118, '#5b7fc7')}${book(100, 356, 104, '#d6325c')}${book(90, 334, 112, '#4f9d76')}</g>
  <g class="i-more">${book(98, 312, 104, '#e0a030')}${book(104, 290, 96, '#8b6fb8')}</g>
  <g class="i-notes"><path d="M226 402l12-26q24-8 44 2 20-10 44-2l12 26q-28-6-56 2-28-8-56-2z" fill="#fffaf7" stroke="#cbb7a6" stroke-width="2"/><path d="M244 386h30M242 393h32M290 386h30M290 393h32" stroke="#b7a5c8" stroke-width="2"/></g>
  <g class="i-tablet" id="intro-tablet"><rect x="212" y="296" width="136" height="112" rx="14" fill="#2e2150"/><rect x="221" y="305" width="118" height="94" rx="7" fill="#ffe9a8"/>
    <svg x="221" y="305" width="118" height="94" viewBox="0 0 118 94" style="position:static;filter:none;overflow:hidden"><circle cx="59" cy="52" r="46" fill="#fff8" /><g class="i-elvo"><g class="i-wave"><path d="M36 74Q18 66 20 40" fill="none" stroke="#cdb8ee" stroke-width="13" stroke-linecap="round"/><circle cx="20" cy="36" r="9" fill="#cdb8ee"/></g><path d="M82 74q16 2 18 16" fill="none" stroke="#cdb8ee" stroke-width="13" stroke-linecap="round"/><path d="M28 100q0-40 31-40t31 40z" fill="#cdb8ee"/><circle cx="59" cy="42" r="27" fill="#d9c8f5"/><circle cx="50" cy="41" r="3.500" fill="#352a5c"/><circle cx="68" cy="41" r="3.500" fill="#352a5c"/><path d="M52 50h14q-1 9-7 9t-7-9z" fill="#352a5c"/></g></svg>
    <circle cx="211" cy="360" r="13" fill="#dba071"/><circle cx="349" cy="360" r="13" fill="#dba071"/></g>
  <g class="i-stars">${star(196, 282, 17, '#ffd75e')}${star(372, 268, 20, '#ffd75e')}${star(180, 330, 11, '#e58ac0')}${star(392, 322, 13, '#e58ac0')}${star(362, 220, 11, '#8b6fb8')}${star(204, 208, 12, '#8b6fb8')}</g>
</svg>
<p role="status"></p><button type="button" class="skip"></button><div class="veil" aria-hidden="true"><b></b><b></b><b></b>${Array.from({ length: 14 }, (_, i) => `<i style="left:${(i * 37 + 6) % 97}%;--size:${14 + i * 7 % 26}px;--long:${7 + i * 3 % 6}s;--late:${-(i * 1.7 % 11).toFixed(1)}s"></i>`).join('')}</div>
<button type="button" class="play"><u></u><u></u><u></u><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4.500v15l12.500-7.500z" fill="currentColor"/></svg><span></span></button>`.replaceAll('.500', '.5').replaceAll('3.500', '3.5');
  const title = box.querySelector('p');
  box.querySelector('text[text-anchor]').textContent = words[4];
  box.querySelector('.skip').textContent = words[5]; box.querySelector('.play span').textContent = words[6];

  // ---- sound: music and effects are made here, and Elvo's voice reads the words. Nothing is saved.

  let audio = null, out = null, scene = null, talking = null; // scene holds the effects of one step, so they end with it
  const stopped = new AbortController(), voices = [];
  function wake() {
    if (audio?.state === 'running' || over) return;
    if (!audio) { audio = new AudioContext(); out = audio.createGain(); out.connect(audio.destination); }
    audio.resume();
  }
  // One note. It can slide to another pitch.
  function note(at, pitch, length, loud = 0.05, type = 'triangle', to = pitch) {
    const tone = audio.createOscillator(), fade = audio.createGain(), start = audio.currentTime + at;
    tone.type = type; tone.frequency.setValueAtTime(pitch, start); tone.frequency.exponentialRampToValueAtTime(to, start + length);
    fade.gain.setValueAtTime(0, start); fade.gain.linearRampToValueAtTime(loud, start + 0.015); fade.gain.exponentialRampToValueAtTime(0.0001, start + length);
    tone.connect(fade).connect(scene); tone.start(start); tone.stop(start + length);
  }
  const EFFECTS = {
    1() { // a slow clock, a sleepy tune and a sigh
      for (let i = 0; i < 10; i++) note(i * 0.5, i % 2 ? 1500 : 1900, 0.04, 0.035, 'square');
      [220, 208, 196, 175].forEach((pitch, i) => note(0.1 + i * 0.65, pitch, 0.75, 0.07)); note(2, 420, 0.7, 0.04, 'sine', 190);
    },
    2() { // steps, two books falling, and a tune that does not stop
      for (const at of [0, 0.2, 0.4]) note(at, 130, 0.12, 0.14, 'sine', 70);
      for (const at of [1.3, 1.5]) note(at, 170, 0.22, 0.28, 'sine', 45);
      for (let i = 0; i < 9; i++) note(0.6 + i * 0.25, i % 2 ? 165 : 156, 0.16, 0.045);
    },
    3() { // sparkles, then a happy tune
      [523, 659, 784, 1047, 1319, 1568].forEach((pitch, i) => note(i * 0.07, pitch, 0.5, 0.05, 'sine'));
      [523, 659, 784, 659, 698, 880, 784, 1047].forEach((pitch, i) => note(0.6 + i * 0.22, pitch, 0.24, 0.05));
      [262, 392, 349, 392].forEach((pitch, i) => note(0.6 + i * 0.44, pitch, 0.4, 0.05));
    },
    4() { // hooray
      note(0, 200, 0.4, 0.09, 'sine', 900); [523, 659, 784, 1047].forEach(pitch => note(0.4, pitch, 0.9, 0.045));
    },
  };

  // Elvo's voice for one line, or null when there is none: then the story goes on with the effects.
  async function fetchVoice(text) {
    try {
      const reply = await fetch('api/speak', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }), signal: stopped.signal });
      if (!reply.ok) return null;
      const parts = (await reply.text()).trim().split('\n').map(line => JSON.parse(line));
      if (parts.some(part => part.error)) return null;
      const bytes = parts.map(part => Uint8Array.from(atob(part.audio), c => c.charCodeAt(0)));
      if (parts[0].format === 'file') return await audio.decodeAudioData(bytes[0].buffer);
      const samples = bytes.flatMap(part => [...new Int16Array(part.buffer)]), sound = audio.createBuffer(1, samples.length, 24000);
      sound.copyToChannel(Float32Array.from(samples, x => x / 32768), 0);
      return sound;
    } catch { return null; }
  }
  const voice = number => voices[number] ??= fetchVoice(words[number - 1]);

  // Plays the sound of this step. Ends when the words are said, or after 4 seconds without an answer.
  async function sing(number) {
    scene?.disconnect(); scene = null;
    if (audio?.state !== 'running') return;
    scene = audio.createGain(); scene.gain.value = 1.8; scene.connect(out); EFFECTS[number]();
    const sound = await Promise.race([voice(number), new Promise(wait => setTimeout(wait, 4000))]);
    if (number < 4) voice(number + 1); // the next line is ready in time
    if (!sound || over || box.dataset.step !== String(number)) return;
    scene.gain.setTargetAtTime(0.7, audio.currentTime, 0.05); // the music is softer under the voice
    talking = audio.createBufferSource(); talking.buffer = sound; talking.connect(out); talking.start();
    await new Promise(end => { talking.onended = end; });
  }

  function step(number) {
    box.dataset.step = number;
    title.textContent = words[number - 1]; title.classList.remove('new'); void title.offsetWidth; title.classList.add('new');
    timer = true;
    Promise.all([sing(number), new Promise(wait => setTimeout(wait, STEPS[number - 1]))]).then(() => {
      if (over) return;
      if (number < 4) step(number + 1); else if (loaded) leave(); else timer = null;
    });
  }
  async function start() {
    if (!box.classList.contains('wait')) return;
    clearTimeout(alone); box.classList.remove('wait'); step(1);
  }
  // Opens a round hole from the tablet until the whole page is seen.
  function leave() {
    if (over) return;
    over = true; clearTimeout(alone); removeEventListener('keydown', escape);
    stopped.abort(); out?.gain.setTargetAtTime(0, audio.currentTime + 0.3, 0.15); setTimeout(() => audio?.close(), 1200); // the last notes fade
    const at = box.querySelector('#intro-tablet').getBoundingClientRect();
    box.style.setProperty('--tx', `${at.x + at.width / 2}px`); box.style.setProperty('--ty', `${at.y + at.height / 2}px`);
    box.classList.add('leave'); stage.classList.add('entering'); stage.inert = false;
    finish();
    setTimeout(() => { box.remove(); stage.classList.remove('entering'); }, 1200);
  }
  function escape(event) { if (event.key === 'Escape') leave(); }

  box.querySelector('.skip').onclick = event => { event.stopPropagation(); leave(); }; addEventListener('keydown', escape);
  // A tap anywhere starts the story with sound, or turns the sound on if it has already started.
  box.onclick = async () => { wake(); await Promise.race([audio.resume(), new Promise(wait => setTimeout(wait, 500))]); start(); };
  const alone = setTimeout(start, ALONE);
  box.classList.add('wait'); title.textContent = '';
  stage.inert = true; document.body.append(box); box.querySelector('.play').focus({ preventScroll: true });
  window.intro = { done, skip: leave, ready() { loaded = true; if (timer === null) leave(); } };
})();
