// The 3D character made in Blender, played by three.js. It has the same functions as the Rive one in character.js,
// so app.js can use either. mascot.js, mascot.glb and mascot_clips.json are unchanged copies from "Final Blender Mascot".
import * as THREE from 'three';
import { Mascot, EMOTIONS } from './mascot.js';

const MODES = { idle: 'Idle', listening: 'Listen', thinking: 'Think', talking: 'Talk' };
const LEVELS = { happy: 0.6, excited: 0.85, caring: 0.85, surprised: 0.8 }; // how strong each mood shows on the face
// The app's mouth shapes, as the model's. "closed" is both the letters b, m, p and a pause: see visemeOf.
const MOUTHS = { aa: 'aa', ah: 'E', ee: 'ih', oh: 'oh', oo: 'ou', fv: 'FF', ll: 'nn', ss: 'SS', rr: 'RR', kk: 'kk' };
// mascot.js wants a list of mouth shapes with times. Here the "time" is only the place in this list. 'sil' is last, because
// mascot.js nods at each shape that comes after it.
const VISEMES = ['PP', ...Object.values(MOUTHS), 'sil'];
const CUES = VISEMES.map((viseme, time) => ({ time, viseme }));
const PRESS = 180; // milliseconds the lips stay pressed for b, m and p. After that it is a pause and they relax

// The clips for each gesture name of the Rive character. Small hand beats are already part of Talk.
const CLIPS = {
  wave: ['Wave'], nod: ['Nod_Yes'], shake: ['Shake_No'], open: ['Present', 'Welcome'], offer: ['Present'], 'offer left': ['Curious'], shrug: ['Confused'],
  lean: ['Curious'], cheer: ['Celebrate', 'Happy'], idea: ['Idea'], giggle: ['Laugh'], wink: ['Smile'], look: ['Curious'], 'beat left': [], 'beat right': [],
};
// Clips that Rive has no gesture for. Looked at first, then the list of the Rive character.
const MEANINGS = [
  [/\b(sorry|sad|hurt|lost|scared|afraid)\b|दुख|माफ़|डर|દુઃખ|માફ|ડર|lo siento|triste/iu, ['Comfort']],
  [/one, two, three|\bcount\b|एक, दो, तीन|गिन|એક, બે, ત્રણ|ગણીએ|uno, dos, tres/iu, ['Count_123']],
  [/\bthank|शुक्रिया|धन्यवाद|આભાર|gracias/iu, ['Thank_You']],
  [/\bproud\b|गर्व|ગર્વ|orgullos/iu, ['Proud']],
  [/\b(well done|good job|great job|bravo|correct|that.s right)\b|शाबाश|શાબાશ|muy bien/iu, ['Good_Job', 'Clap']],
  [/\b(hooray|hurray|yay|birthday|jump)\b|जन्मदिन|कूद|જન્મદિવસ|કૂદ/iu, ['Celebrate', 'Happy']],
  [/\b(dance|dancing|music)\b|नाच|નાચ|bailar/iu, ['Dance']],
  [/\b(sleep|sleeping|sleepy|tired|good night)\b|नींद|ઊંઘ|dormir/iu, ['Sleepy']],
  [/\b(try again|almost|not quite)\b|फिर से|ફરીથી/iu, ['Try_Again']],
  [/\b(wow|guess what)\b|अरे वाह|અરે વાહ/iu, ['Surprised']],
];
const FIDGETS = ['Smile', 'Curious', 'Finger_Wiggle', 'Shy', 'Happy', 'Dance']; // now and then while resting
const CHEERFUL = new Set(['Celebrate', 'Happy', 'Dance', 'Laugh', 'Clap', 'Surprised', 'Smile']); // not when the talk is about something sad
const anyOf = list => list[Math.floor(Math.random() * list.length)];

export async function createCharacter3D(canvas, { meanings, letter }) {
  const get = async file => {
    const reply = await fetch(new URL(file, import.meta.url));
    if (!reply.ok) throw new Error(`${file} did not load (${reply.status})`);
    return reply;
  };
  const [info, model] = await Promise.all([get('mascot_clips.json').then(r => r.json()), get('mascot.glb').then(r => r.arrayBuffer())]);
  const mascot = await Mascot.load(model, info);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));

  // The light of the package's example.
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(26, 1, 0.1, 20);
  const light = new THREE.DirectionalLight(0xffffff, 1.5); light.position.set(-1.2, 3, 3);
  scene.add(new THREE.HemisphereLight(0xffffff, 0xc9b6e6, 2), light);
  const turntable = new THREE.Group(); turntable.add(mascot.object); scene.add(turntable);
  const view = { turn: 0, tilt: 0, toTurn: 0, toTilt: 0, far: 3 }; // how far the character is turned, and the camera raised, in radians

  function look() {
    turntable.rotation.y = view.turn;
    camera.position.set(0, 0.69 + view.far * Math.sin(view.tilt), view.far * Math.cos(view.tilt)); camera.lookAt(0, 0.69, 0);
  }
  function faceFront() { view.turn %= 2 * Math.PI; if (Math.abs(view.turn) > Math.PI) view.turn -= Math.sign(view.turn) * 2 * Math.PI; view.toTurn = view.toTilt = 0; } // the short way round

  // Drag with a finger or the mouse to turn the character all the way round, or to look from above. A double tap turns it to the front.
  let drag = null, dragged = false;
  canvas.addEventListener('pointerdown', event => {
    if (drag || event.button) return;
    drag = { id: event.pointerId, x: event.clientX, y: event.clientY }; dragged = false; canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener('pointermove', event => {
    if (event.pointerId !== drag?.id) return;
    const x = event.clientX - drag.x, y = event.clientY - drag.y;
    if (!dragged && Math.hypot(x, y) < 8) return; // still a tap
    dragged = true; drag.x = event.clientX; drag.y = event.clientY;
    view.toTurn += x * 0.01; view.toTilt = THREE.MathUtils.clamp(view.toTilt + y * 0.005, -0.1, 0.7);
  });
  for (const end of ['pointerup', 'pointercancel', 'lostpointercapture']) canvas.addEventListener(end, event => { if (event.pointerId === drag?.id) drag = null; });
  canvas.addEventListener('click', event => { if (dragged) event.stopImmediatePropagation(); }, true); // only a tap stops the talking
  canvas.addEventListener('dblclick', () => { if (!dragged) faceFront(); });

  function fit() {
    const { clientWidth: width, clientHeight: height } = canvas;
    if (!width || !height) return; // hidden
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    const tall = Math.max(1.5, 1.46 / camera.aspect); // room for the highest jump and the widest arms
    view.far = tall / 2 / Math.tan(camera.fov * Math.PI / 360); look();
    camera.updateProjectionMatrix(); renderer.render(scene, camera);
  }
  new ResizeObserver(fit).observe(canvas);

  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  let mode = 'idle', mood = 'happy', timers = [], closedAt = null;
  let acting = null, loopEnd = null; // the gesture that plays now: { clip, soft, started }. A soft one stops when the child talks

  const lasts = clip => { const { seconds, loop } = info.clips[clip]; return loop ? Math.max(1, Math.round(4 / seconds)) * seconds : seconds; }; // a loop is played for about 4 seconds
  const rest = () => { clearTimeout(loopEnd); acting = null; };
  function act(clip, soft = false) {
    if (!clip || !mascot.actions[clip] || calm.matches) return;
    rest(); acting = { clip, soft, started: false };
  }
  // Called for each frame, so changes that come together, such as "rest" and then "wave", are one smooth movement.
  function pose() {
    if (acting) {
      if (acting.started) return;
      acting.started = true; mascot.play(acting.clip, 0.3);
      if (info.clips[acting.clip].loop) loopEnd = setTimeout(rest, lasts(acting.clip) * 1000); else mascot.after = rest;
      return;
    }
    const [clip, speed] = calm.matches ? ['Idle', 1] : mode === 'talking' ? EMOTIONS[mood].talk : [MODES[mode], 1];
    if (mascot.name !== clip) mascot.play(clip, calm.matches ? 0 : 0.35, speed);
  }

  function visemeOf(shape) {
    if (shape !== 'closed') { closedAt = null; return MOUTHS[shape] || 'sil'; }
    closedAt ??= performance.now();
    return performance.now() - closedAt < PRESS ? 'PP' : 'sil';
  }
  function moveMouth(shapeNow) { closedAt = null; if (shapeNow) mascot.startSpeech(CUES, () => VISEMES.indexOf(visemeOf(shapeNow()))); else mascot.stopSpeech(); }

  const hush = () => { timers.forEach(clearTimeout); timers = []; };
  function fidget() {
    timers = [setTimeout(() => { if (!acting && mood !== 'caring') act(anyOf(FIDGETS), true); fidget(); }, 7000 + Math.random() * 6000)];
  }

  const clock = new THREE.Clock(false);
  function draw() {
    pose();
    mascot.mixer.timeScale = calm.matches ? 0 : 1;
    const dt = Math.min(clock.getDelta(), 0.1);
    mascot.update(dt);
    view.turn = THREE.MathUtils.damp(view.turn, view.toTurn, 14, dt); view.tilt = THREE.MathUtils.damp(view.tilt, view.toTilt, 14, dt); look();
    renderer.render(scene, camera);
  }
  calm.addEventListener('change', rest);

  const gestures = Object.keys(info.clips).filter(clip => !Object.values(MODES).includes(clip));
  return {
    gestures,
    // What "Play all moves" shows: [mode, mood, seconds, gesture]. Every clip comes once.
    tour: [
      ['listening', 'happy', 4], ['thinking', 'happy', 4], ['talking', 'happy', 4], ['talking', 'excited', 3], ['talking', 'caring', 4],
      ...gestures.map(clip => ['idle', 'happy', lasts(clip) + 0.6, clip]),
    ],
    gesture: name => act(name in CLIPS ? anyOf(CLIPS[name]) : name),
    setMode(name) {
      mode = name; hush();
      if (name === 'listening' && acting?.soft) rest();
      if (name === 'idle') fidget();
    },
    setMood(name) { mood = name in LEVELS ? name : 'happy'; mascot.setEmotion(mood, LEVELS[mood], Infinity); },
    setMouth: shape => moveMouth(shape === 'closed' ? null : () => shape),
    // Smiles between the talking come with the mood, so the mouth follows only while talking.
    followMouth: shapeNow => moveMouth(mode === 'talking' ? shapeNow : null),
    // One gesture for each sentence that asks for one. The next one waits until the one before has ended.
    perform(text) {
      hush();
      let at = 0.15, last = '';
      for (const sentence of text.match(/[^.!?।？！。]+[.!?।？！。]*/gu) || []) {
        const fits = ([words]) => words.test(sentence.trim());
        let clip = anyOf(MEANINGS.find(fits)?.[1] || (meanings.find(fits)?.[1] || []).flatMap(name => CLIPS[name]));
        if (mood === 'caring' && CHEERFUL.has(clip)) clip = 'Comfort';
        if (clip && clip !== last) { timers.push(setTimeout(() => { if (!acting) act(clip, true); }, at * 1000)); last = clip; }
        at += sentence.length * letter;
      }
    },
    // The face on the canvas, in screen pixels. The calling screen puts its round picture around it.
    // Each call starts with the character facing the child.
    face() {
      view.turn = view.tilt = view.toTurn = view.toTilt = 0; fit(); camera.updateMatrixWorld();
      const { x, y } = new THREE.Vector3(0, 0.96, 0).project(camera), tall = 2 * camera.position.z * Math.tan(camera.fov * Math.PI / 360);
      return { x: (x + 1) / 2 * canvas.clientWidth, y: (1 - y) / 2 * canvas.clientHeight, r: 0.36 / tall * canvas.clientHeight };
    },
    // Draws only while it is on the screen.
    show(on) {
      if (on) { fit(); clock.start(); renderer.setAnimationLoop(draw); }
      else { renderer.setAnimationLoop(null); clock.stop(); hush(); rest(); moveMouth(null); }
    },
  };
}
