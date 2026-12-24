// The 3D character made in Blender, played by three.js. It has the same functions as the Rive one in character.js,
// so app.js can use either. mascot.js and mascot.glb are unchanged copies from Blender_Mascot_Package/app.
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { Mascot } from './mascot.js';

const MODES = { idle: 'Idle', listening: 'Listen', thinking: 'Think', talking: 'Talk' };
// The app's mouth shapes, as the model's. "closed" is both the letters b, m, p and a pause: see mouthShape.
const MOUTHS = { aa: 'aa', ah: 'E', ee: 'ih', oh: 'oh', oo: 'ou', fv: 'FF', ll: 'nn', ss: 'SS', rr: 'RR', kk: 'kk' };
const FACES = { // added to the resting, listening, thinking and talking moves. The strengths are like those in the clips
  happy: {},
  excited: { eyes_happy: 1, mouth_grin: 1 },
  caring: { eyes_sad: 0.35, mouth_smile: 0.7 },
  surprised: { eyes_wide: 1, mouth_round: 1, mouth_open: 0.65 },
};
const SHAPES = [...new Set(Object.values(FACES).flatMap(Object.keys))];
// The clip for each gesture name of the Rive character. Small hand beats are already part of Talk.
const CLIPS = {
  wave: 'Wave', nod: 'Nod_Yes', shake: 'Shake_No', open: 'Present', offer: 'Present', 'offer left': 'Present', shrug: 'Confused',
  lean: 'Try_Again', cheer: 'Celebrate', idea: 'Good_Job', giggle: 'Laugh', wink: 'Smile', look: 'Smile', 'beat left': null, 'beat right': null,
};
const PRESS = 180; // milliseconds the lips stay pressed for b, m and p. After that it is a pause and they relax

export async function createCharacter3D(canvas, { meanings, letter }) {
  const mascot = await Mascot.load(new URL('mascot.glb', import.meta.url).href);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;

  // The light and shadow of the package's demo.
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(24, 1, 0.1, 50);
  scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.42;
  const light = new THREE.DirectionalLight(0xffffff, 1.05);
  light.position.set(-1.5, 3, 3); light.castShadow = true;
  light.shadow.mapSize.set(1024, 1024); light.shadow.radius = 6; light.shadow.normalBias = 0.02;
  Object.assign(light.shadow.camera, { left: -1.2, right: 1.2, top: 1.6, bottom: -1.2 });
  const floor = new THREE.Mesh(new THREE.CircleGeometry(3, 48), new THREE.ShadowMaterial({ opacity: 0.16 }));
  floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true;
  mascot.object.traverse(part => { if (part.isMesh) part.castShadow = part.receiveShadow = true; });
  scene.add(light, floor, mascot.object);

  function fit() {
    const { clientWidth: width, clientHeight: height } = canvas;
    if (!width || !height) return; // hidden
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    const far = Math.max(1.75, 1.5 / camera.aspect) / 2 / Math.tan(camera.fov * Math.PI / 360);
    camera.position.set(0, 0.7 + far * 0.12, far); camera.lookAt(0, 0.7, 0);
    camera.updateProjectionMatrix();
  }
  new ResizeObserver(fit).observe(canvas);

  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  let mode = 'idle', mood = 'happy', mouthNow = null, closedAt = null, timers = [], again = null, faceOn = 1;
  const face = Object.fromEntries(SHAPES.map(name => [name, 0]));

  const modeClip = () => calm.matches ? 'Idle' : mode === 'talking' && mood === 'excited' ? 'Talk_Excited' : MODES[mode] || 'Idle';
  function pose() { clearTimeout(again); mascot.setState(modeClip()); }
  const seconds = clip => mascot.actions[clip].getClip().duration;
  const resting = () => mascot.currentName === mascot.state; // no gesture is playing

  function play(name) {
    const clip = name in CLIPS ? CLIPS[name] : name;
    if (!clip || calm.matches) return;
    clearTimeout(again);
    mascot.fadeTo(clip); // a one-time clip goes back by itself. A loop is played for about 4 seconds
    if (mascot.isLoop(clip)) again = setTimeout(pose, Math.max(1, Math.round(4 / seconds(clip))) * seconds(clip) * 1000);
  }

  function mouthShape(shape) {
    if (shape !== 'closed') { closedAt = null; return mascot.setViseme(MOUTHS[shape], 0.9); }
    closedAt ??= performance.now();
    mascot.setViseme('PP', performance.now() - closedAt < PRESS ? 0.9 : 0);
  }
  function relaxMouth() { closedAt = null; mascot.stopSpeaking(); }

  // The mood, on top of what the clip does with the face. mascot.update() takes it off again before the next frame.
  function showMood(dt) {
    faceOn = THREE.MathUtils.damp(faceOn, resting() ? 1 : 0, 10, dt); // gestures have a face of their own
    const open = 1 - Math.max(mascot.getMorph('blink_L'), mascot.getMorph('blink_R'));
    for (const name of SHAPES) {
      face[name] = THREE.MathUtils.damp(face[name], FACES[mood][name] || 0, 10, dt);
      const share = name.startsWith('eyes') ? open : 1 - (mascot.blend || 0); // a blink and the speech go first
      const now = mascot.getMorph(name);
      mascot.setMorph(name, Math.max(now, face[name] * faceOn * share));
    }
  }

  const clock = new THREE.Clock(false);
  function draw() {
    const dt = Math.min(clock.getDelta(), 0.05);
    if (mouthNow) mouthShape(mouthNow());
    mascot.mixer.timeScale = calm.matches ? 0 : 1;
    mascot.update(dt); showMood(dt);
    renderer.render(scene, camera);
  }
  const hush = () => { timers.forEach(clearTimeout); timers = []; };
  calm.addEventListener('change', pose);

  return {
    gestures: mascot.clips.filter(clip => !Object.values(MODES).includes(clip)),
    gesture: play,
    setMode(name) { mode = name; hush(); pose(); },
    setMood(name) { mood = name in FACES ? name : 'happy'; if (mascot.state !== modeClip()) pose(); },
    setMouth(shape) { if (shape === 'closed') relaxMouth(); else mouthShape(shape); },
    followMouth(shapeNow) { mouthNow = shapeNow; if (!shapeNow) relaxMouth(); },
    // One gesture for each sentence that asks for one, chosen by the same words as the Rive character's.
    perform(text) {
      hush();
      let at = 0.15, free = 0, last = '';
      for (const sentence of text.match(/[^.!?।？！。]+[.!?।？！。]*/gu) || []) {
        const names = meanings.find(([words]) => words.test(sentence.trim()))?.[1] || [];
        const name = names[Math.floor(Math.random() * names.length)], clip = CLIPS[name];
        if (clip && clip !== last && at >= free) {
          timers.push(setTimeout(play, at * 1000, name));
          free = at + seconds(clip) + 0.5; last = clip;
        }
        at += sentence.length * letter;
      }
    },
    // Draws only while it is on the screen.
    show(on) {
      if (on) { fit(); clock.start(); renderer.setAnimationLoop(draw); }
      else { renderer.setAnimationLoop(null); clock.stop(); hush(); mouthNow = null; relaxMouth(); pose(); }
    },
  };
}
