// Mascot controller for three.js. Usage:
//   import { Mascot } from './mascot.js';
//   const m = await Mascot.load('mascot.glb');  scene.add(m.object);
//   m.play('Wave');            one-shot clips return to the current state on their own
//   m.setState('Listen');      looping states: Idle, Listen, Think, Talk, Talk_Excited, Happy, Sleepy...
//   m.speak('Hello there!');   lip-sync estimated from text
//   m.setViseme('aa', 0.8);    or drive the mouth from your speech service
//   m.update(deltaSeconds);    call once per frame
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const LOOPS = ['Idle', 'Listen', 'Think', 'Talk', 'Talk_Excited', 'Happy', 'Clap', 'Walk', 'Dance', 'Sleepy'];
const LETTERS = { a: 'aa', e: 'E', i: 'ih', o: 'oh', u: 'ou', w: 'ou', y: 'ih', p: 'PP', b: 'PP', m: 'PP', f: 'FF', v: 'FF',
  t: 'DD', d: 'DD', l: 'nn', n: 'nn', s: 'SS', z: 'SS', c: 'kk', k: 'kk', g: 'kk', q: 'kk', x: 'SS', h: 'E', j: 'CH', r: 'RR' };

export class Mascot {
  static async load(url) { return new Mascot(await new GLTFLoader().loadAsync(url)); }

  constructor(gltf) {
    this.object = gltf.scene;
    this.mixer = new THREE.AnimationMixer(this.object);
    this.actions = {}; this.morphs = []; this.visemes = {}; this.queue = [];
    this.look = { x: 0, y: 0 };
    for (const c of gltf.animations) {
      const a = this.mixer.clipAction(c);
      if (!LOOPS.includes(c.name)) { a.setLoop(THREE.LoopOnce); a.clampWhenFinished = true; }
      this.actions[c.name] = a;
    }
    this.object.traverse(o => { if (o.isMesh) { o.frustumCulled = false; if (o.morphTargetDictionary) this.morphs.push(o); } });
    this.eyes = ['eye_L', 'eye_R'].map(n => this.object.getObjectByName(n));
    this.mixer.addEventListener('finished', e => { if (e.action === this.current) this.fadeTo(this.state); });
    this.state = 'Idle'; this.fadeTo('Idle', 0);
  }
  get clips() { return Object.keys(this.actions); }
  isLoop(name) { return LOOPS.includes(name); }

  fadeTo(name, fade = 0.3) {
    const next = this.actions[name], prev = this.current;
    if (!next) throw new Error('Unknown clip: ' + name);
    if (next === prev && this.isLoop(name)) return;
    next.reset().setEffectiveWeight(1).play();
    if (prev && prev !== next) next.crossFadeFrom(prev, fade, false);
    this.current = next; this.currentName = name;
  }
  setState(name, fade) { this.state = name; this.fadeTo(name, fade); }
  play(name, fade) { this.isLoop(name) ? this.setState(name, fade) : this.fadeTo(name, fade); }

  // --- mouth ---
  setViseme(name, weight = 1) { this.visemes = weight > 0 ? { [name]: weight } : {}; this.lipsync = true; }
  stopSpeaking() { this.queue = []; this.visemes = {}; this.lipsync = false; }
  speak(text, charsPerSecond = 14) {
    this.queue = []; let t = 0;
    for (const ch of text.toLowerCase()) {
      const v = LETTERS[ch], d = (/[.!?]/.test(ch) ? 4 : /[,;:]/.test(ch) ? 2.5 : 1) / charsPerSecond;
      this.queue.push({ t, v: v || 'sil' }); t += d;
    }
    this.queue.push({ t, v: null }); this.clock = 0; this.lipsync = true;
    return t; // seconds
  }
  lookAt(x, y) { this.look.x = THREE.MathUtils.clamp(x, -1, 1); this.look.y = THREE.MathUtils.clamp(y, -1, 1); }

  setMorph(name, value) {
    for (const m of this.morphs) { const i = m.morphTargetDictionary[name]; if (i !== undefined) m.morphTargetInfluences[i] = value; }
  }
  getMorph(name) {
    for (const m of this.morphs) { const i = m.morphTargetDictionary[name]; if (i !== undefined) return m.morphTargetInfluences[i]; }
    return 0;
  }

  update(dt) {
    // Give the mixer back its own values first: it skips tracks that did not change since its last write
    if (this.saved) { this.eyes.forEach((e, i) => e.quaternion.copy(this.saved.q[i])); this.morphs.forEach((m, i) => m.morphTargetInfluences.splice(0, Infinity, ...this.saved.w[i])); }
    this.mixer.update(dt);
    this.saved = { q: this.eyes.map(e => e.quaternion.clone()), w: this.morphs.map(m => [...m.morphTargetInfluences]) };
    if (this.queue.length) {
      this.clock += dt;
      while (this.queue.length && this.queue[0].t <= this.clock) {
        const q = this.queue.shift();
        if (q.v === null) this.stopSpeaking(); else this.visemes = q.v === 'sil' ? {} : { [q.v]: 0.9 };
      }
    }
    // Lip-sync is layered on top of the clip, after the mixer has written its own mouth shapes
    this.blend = THREE.MathUtils.damp(this.blend || 0, this.lipsync ? 1 : 0, 14, dt);
    if (this.blend > 0.001) {
      for (const n of ['mouth_open', 'mouth_wide', 'mouth_round', 'mouth_grin', 'mouth_smirk']) this.setMorph(n, this.getMorph(n) * (1 - this.blend));
      this.setMorph('mouth_smile', this.getMorph('mouth_smile') * (1 - 0.6 * this.blend));
    }
    this.vw = this.vw || {};
    for (const n of ['PP', 'FF', 'TH', 'DD', 'kk', 'CH', 'SS', 'nn', 'RR', 'aa', 'E', 'ih', 'oh', 'ou']) {
      this.vw[n] = THREE.MathUtils.damp(this.vw[n] || 0, this.visemes[n] || 0, 22, dt);
      this.setMorph('viseme_' + n, this.vw[n]);
    }
    // Eyes follow a point on top of the clip (bones run forward from the head centre)
    this.lx = THREE.MathUtils.damp(this.lx || 0, this.look.x, 8, dt); this.ly = THREE.MathUtils.damp(this.ly || 0, this.look.y, 8, dt);
    for (const e of this.eyes) { e.rotateX(this.ly * 0.14); e.rotateZ(this.lx * 0.16); }
  }
}
