// Mascot controller for three.js. Needs: mascot.glb and mascot_clips.json
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

// Each emotion is a full expression, not one on/off face.
// face: shape strengths. head: [nod down, turn left, tilt] in radians. clip: short body reaction. talk: which talking clip, at what speed.
export const EMOTIONS = {
  neutral:   { face: {}, head: [0, 0, 0], clip: null, talk: ['Talk', 1] },
  happy:     { face: { mouth_smile: .8, cheeks_up: .7, brow_up: .3 }, head: [-.03, 0, .05], clip: 'Smile', talk: ['Talk', 1.05] },
  excited:   { face: { mouth_grin: .75, cheeks_up: .9, brow_up: .75, eyes_wide: .25 }, head: [-.05, 0, 0], clip: 'Happy', talk: ['Talk_Excited', 1.05] },
  amused:    { face: { mouth_grin: .85, cheeks_up: 1, eyes_happy: .8, brow_up: .3 }, head: [-.05, 0, .06], clip: 'Laugh', talk: ['Talk_Excited', 1] },
  proud:     { face: { mouth_smile: .9, cheeks_up: .8, brow_up: .35 }, head: [-.07, 0, .04], clip: 'Proud', talk: ['Talk', 1] },
  grateful:  { face: { mouth_smile: .8, cheeks_up: .7, brow_sad: .3 }, head: [.05, 0, .07], clip: 'Thank_You', talk: ['Talk', .95] },
  caring:    { face: { mouth_smile: .45, cheeks_up: .35, brow_sad: .75, eyes_sad: .15 }, head: [.05, 0, -.13], clip: 'Comfort', talk: ['Talk', .82] },
  sad:       { face: { mouth_sad: 1, brow_sad: 1, eyes_sad: .7 }, head: [.14, 0, .05], clip: 'Sad', talk: ['Talk', .78] },
  worried:   { face: { mouth_sad: .8, brow_sad: 1, eyes_sad: .35, eyes_wide: .15 }, head: [.05, 0, .07], clip: 'Worried', talk: ['Talk', .9] },
  surprised: { face: { eyes_wide: .9, brow_up: 1, mouth_round: 1 }, head: [-.07, 0, 0], clip: 'Surprised', talk: ['Talk_Excited', 1] },
  curious:   { face: { eyes_wide: .3, brow_up: .75, mouth_smirk: .35 }, head: [.03, 0, -.15], clip: 'Curious', talk: ['Talk', 1] },
  thinking:  { face: { eyes_squint: .3, brow_furrow: .4, mouth_smirk: .4 }, head: [-.05, .05, .09], clip: 'Think', talk: ['Talk', .9] },
  confused:  { face: { eyes_squint: .15, brow_up: .5, brow_furrow: .25, mouth_smirk: .6 }, head: [0, 0, .16], clip: 'Confused', talk: ['Talk', .92] },
  shy:       { face: { mouth_smile: .45, cheeks_up: .9, brow_sad: .4, eyes_squint: .2 }, head: [.12, -.08, .1], clip: 'Shy', talk: ['Talk', .88] },
  upset:     { face: { mouth_sad: .85, brow_furrow: .75, eyes_angry: .45 }, head: [.06, 0, 0], clip: 'Upset', talk: ['Talk', .95] },
  sleepy:    { face: { eyes_squint: .6, brow_sad: .3, mouth_sad: .45 }, head: [.12, 0, .1], clip: 'Sleepy', talk: ['Talk', .72] },
};
// What a kind friend shows back when the child feels something
const REPLY = { sad: 'caring', worried: 'caring', upset: 'caring', confused: 'caring', shy: 'happy', sleepy: 'caring', surprised: 'curious', grateful: 'happy', proud: 'proud', amused: 'amused', excited: 'excited', happy: 'happy', curious: 'curious' };
// Clips whose own face is plain, so the emotion shows on top. Other clips already act their emotion.
const PLAIN = new Set(['Idle', 'Listen', 'Talk', 'Talk_Excited', 'Present', 'Nod_Yes', 'Shake_No', 'Walk', 'Wave', 'Blink']);
// Real faces do not move as one piece: brows lead, eyes follow, mouth and cheeks arrive last. [delay s, speed]
const TIMING = k => k.startsWith('brow') ? [0, 11] : k.startsWith('eyes') ? [.05, 9] : k.startsWith('mouth') ? [.09, 7] : [.13, 5.5];
const WORDS = [
  ['worried', 2, /\b(scared|afraid|worried|nervous|anxious|frightened|nightmare|scary|bully|bullied|bullying|hurts?|lost)\b/],
  ['sad', 2, /\b(sad|cry|crying|cried|lonely|alone|miss (you|him|her|them|my)|died|unhappy|nobody (likes|plays)|heartbroken|feel bad)\b/],
  ['upset', 2, /\b(angry|mad|hate|unfair|annoy(ed|ing)|furious|stupid|shut up|not fair)\b/],
  ['confused', 1.6, /\b(confused|confusing|don'?t (understand|get it|know)|stuck|help me|too hard|difficult|can'?t do|give up|what does .* mean)\b/],
  ['sleepy', 1.6, /\b(tired|sleepy|bored|boring|yawn|bed ?time)\b/],
  ['grateful', 1.8, /\b(thank(s| you)|thankyou|appreciate|you'?re the best|so kind|love you)\b/],
  ['proud', 1.8, /\b(i did it|i won|i got (it|them|an? a\b)|finished|i made|look what i|by myself|passed|well done|great job|good job|proud|correct|that'?s right)\b/],
  ['amused', 1.6, /(\b(ha(ha)+|hehe\w*|lol|funny|joke|silly|giggl\w*)\b|😂|🤣)/],
  ['excited', 1.5, /(\b(yay|wow|awesome|amazing|excited|can'?t wait|hooray|yippee|birthday|party|holiday|fantastic)\b|!!+|🎉)/],
  ['surprised', 1.3, /(\b(really\?|no way|what\?!|omg|oh my|unbelievable|guess what)|\?!)/],
  ['happy', 1.2, /(\b(happy|good|great|fun|love|like|nice|glad|yes|hello|hi|cool)\b|😀|😊|🙂)/],
  ['curious', 1, /(\b(why|how|what|where|when|who|which|tell me|show me|wonder)\b|\?)/],
];

export class Mascot {
  static async load(glbUrl, clipsInfo) {
    const loader = new GLTFLoader();
    const gltf = glbUrl instanceof ArrayBuffer ? await loader.parseAsync(glbUrl, '') : await loader.loadAsync(glbUrl);
    return new Mascot(gltf, clipsInfo);
  }
  constructor(gltf, info) {
    this.object = gltf.scene; this.info = info; this.idle = 'Idle';
    this.object.traverse(o => { if (o.isMesh) { o.frustumCulled = false; o.castShadow = true; } });
    this.mixer = new THREE.AnimationMixer(this.object);
    this.actions = Object.fromEntries(gltf.animations.map(c => [c.name, this.mixer.clipAction(c)]));
    this.faces = []; this.object.traverse(o => { if (o.morphTargetDictionary) this.faces.push({ dict: o.morphTargetDictionary, w: o.morphTargetInfluences, base: [...o.morphTargetInfluences] }); });
    const all = [...new Set(this.faces.flatMap(f => Object.keys(f.dict)))]; this.visemes = all.filter(k => k.startsWith('viseme_')); this.shapes = all.filter(k => !/^(viseme|breathe|blink)/.test(k));
    const bone = n => this.object.getObjectByName(n);
    this.bones = ['head', 'neck', 'chest', 'eye_L', 'eye_R'].map(n => ({ n, o: bone(n), q: bone(n).quaternion.clone() }));
    this.speech = null; this.onMarker = null; this.last = 0; this.time = 0; this.after = null;
    this.emotion = 'neutral'; this.level = 0; this.cur = {}; this.head = [0, 0, 0]; this.over = 0;
    this.blink = { next: 2, t: -1, again: false }; this.gaze = { x: 0, y: 0, tx: 0, ty: 0, next: 1 }; this.nod = 0; this.nodV = 0; this.cue = -1;
    this.mixer.addEventListener('finished', e => { if (e.action !== this.current) return; const f = this.after; this.after = null; f ? f() : this.play(this.idle); });
    this.play(this.idle, 0);
  }

  // ---------- body clips
  // play('Wave'): one-shot clips go back to Idle by themselves, looping clips keep going
  play(name, fade = 0.3, speed = 1) {
    const next = this.actions[name]; if (!next) throw new Error('No clip called ' + name);
    const loop = this.info.clips[name].loop; this.after = null;
    next.reset(); next.stopFading(); next.setEffectiveWeight(1); next.setEffectiveTimeScale(speed); next.setLoop(loop ? THREE.LoopRepeat : THREE.LoopOnce, Infinity); next.clampWhenFinished = true; next.play();
    if (this.current && this.current !== next) { if (fade > 0) this.current.crossFadeTo(next, fade, false); else { this.mixer.stopAllAction(); next.play(); } }
    this.current = next; this.name = name; this.last = -1;
  }

  // ---------- emotions
  // Put a feeling on the face. It fades to a trace after `hold` seconds, then away, like a real mood.
  setEmotion(name, intensity = 1, hold = 6) {
    if (!EMOTIONS[name]) name = 'neutral';
    if (name !== this.emotion) { this.changed = this.time; if (this.blink.t < 0) this.blink.next = Math.min(this.blink.next, .12); } // people blink as feelings change
    this.emotion = name; this.level = THREE.MathUtils.clamp(intensity, 0, 1); this.holdUntil = this.time + hold;
  }
  // Act the feeling with the whole body once, then carry on. Resolves when the reaction is finished.
  react(name, intensity = 1) {
    this.setEmotion(name, intensity, 8); const clip = EMOTIONS[this.emotion].clip;
    if (!clip || intensity < .45) return Promise.resolve();
    return new Promise(done => {
      this.play(clip, .35);
      if (this.info.clips[clip].loop) { const until = this.time + 2.2, me = this.current; this.timer = { until, f: () => { if (this.current === me) this.play(this.idle, .4); done(); } }; }
      else this.after = () => { this.play(this.idle, .4); done(); };
      this.cancel?.(); this.cancel = done;
    });
  }
  // Child is talking or typing: attentive face that follows the mood of what they say
  listen(textSoFar = '') { if (this.name !== 'Listen') this.play('Listen', .4); const g = Mascot.guessEmotion(textSoFar); this.setEmotion(g.emotion === 'neutral' ? 'curious' : Mascot.replyEmotion(g.emotion), g.emotion === 'neutral' ? .3 : g.intensity * .6, 60); }
  think() { this.play('Think', .4); this.setEmotion('thinking', .7, 60); }
  // Speak with feeling. cues = [{time, viseme}], clock() = current time of the voice in seconds
  speak(cues, clock, emotion = 'neutral', intensity = .8) {
    this.setEmotion(emotion, intensity, 600); const [clip, speed] = EMOTIONS[this.emotion].talk;
    this.play(intensity < .35 ? 'Talk' : clip, .35, THREE.MathUtils.lerp(1, speed, intensity)); this.startSpeech(cues, clock);
  }
  endSpeech() { this.stopSpeech(); this.holdUntil = this.time + 1.5; this.play(this.idle, .45); }

  // Rough reading of feelings from text. Use the emotion your AI returns when you have it; this is the fallback.
  static guessEmotion(text) {
    const s = ' ' + text.toLowerCase().replace(/[’]/g, "'") + ' '; let best = ['neutral', 0];
    for (const [name, weight, re] of WORDS) {
      const m = s.match(re); if (!m) continue; let score = weight, who = name;
      const before = s.slice(Math.max(0, m.index - 16), m.index);
      if (/\b(not|no|never|isn't|wasn't|don't|didn't|aren't|am not|not very)\s+(\w+\s+)?$/.test(before)) { if (['happy', 'excited', 'proud', 'amused'].includes(name)) { who = 'sad'; score = 1.7; } else continue; }
      if (score > best[1]) best = [who, score];
    }
    if (best[0] === 'neutral') return { emotion: 'neutral', intensity: 0 };
    const strong = /\b(very|so|really|super|extremely|always|too)\b|!/.test(s) ? .2 : 0, soft = /\b(a bit|a little|kind of|maybe)\b/.test(s) ? .25 : 0;
    return { emotion: best[0], intensity: Math.min(1, Math.max(.3, .4 + best[1] * .2 + strong - soft)) };
  }
  static replyEmotion(childEmotion) { return REPLY[childEmotion] || 'neutral'; }

  // ---------- lip-sync
  startSpeech(cues, clock) { this.speech = { cues, clock }; this.cue = -1; }
  stopSpeech() { this.speech = null; }
  // Rough lip-sync when your voice service gives no timings
  static cuesFromText(text, seconds) {
    const map = { a:'aa', e:'E', i:'ih', o:'oh', u:'ou', b:'PP', p:'PP', m:'PP', f:'FF', v:'FF', t:'DD', d:'DD', k:'kk', g:'kk', c:'kk', s:'SS', z:'SS', n:'nn', l:'nn', r:'RR', j:'CH', h:'E', w:'ou', y:'ih', q:'kk', x:'SS' };
    const s = [...text.toLowerCase()].map(c => map[c] || 'sil');
    return [...s.map((viseme, i) => ({ time: i * seconds / s.length, viseme })), { time: seconds, viseme: 'sil' }];
  }

  // ---------- every frame
  update(dt) {
    this.time += dt; const { damp, clamp, lerp } = THREE.MathUtils;
    // undo last frame's extra movement, let the clip pose the body, then remember the clean pose
    for (const f of this.faces) f.base.forEach((v, i) => { f.w[i] = v; });
    for (const b of this.bones) b.o.quaternion.copy(b.q);
    this.mixer.update(dt);
    for (const f of this.faces) f.w.forEach((v, i) => { f.base[i] = v; });
    for (const b of this.bones) b.q.copy(b.o.quaternion);
    if (this.timer && this.time >= this.timer.until) { const f = this.timer.f; this.timer = null; f(); }
    this.#markers();

    const plain = PLAIN.has(this.name), E = EMOTIONS[this.emotion], since = this.time - (this.changed ?? 0);
    if (this.time > this.holdUntil) { this.level = damp(this.level, 0, .55, dt); if (this.level < .02) { this.emotion = 'neutral'; this.level = 0; } }
    this.over = damp(this.over, plain ? 1 : 0, 6, dt);

    // emotion on the face, softened while the mouth is busy speaking
    const sway = 1 + .06 * Math.sin(this.time * 1.7) + .04 * Math.sin(this.time * 2.9 + 1), talking = !!this.speech, mouth = k => k.startsWith('mouth');
    this.show = damp(this.show || 0, Math.min(1, this.level * 2), 7, dt);
    for (const k of this.shapes) {
      const [delay, speed] = TIMING(k); let goal = (E.face[k] || 0) * this.level * sway;
      if (talking && mouth(k)) goal *= /smile|sad/.test(k) ? .3 : 0;
      if (since >= delay) this.cur[k] = damp(this.cur[k] || 0, goal, speed, dt);
    }
    for (const f of this.faces) for (const k of this.shapes) if (k in f.dict) {
      const i = f.dict[k], own = talking && mouth(k) ? 0 : f.w[i]; f.w[i] = clamp(lerp(own, this.cur[k] || 0, this.over * this.show), 0, 1);
    }
    this.#talk(dt); this.#life(dt, E, plain);
  }
  #markers() {
    const t = this.current.time, marks = this.info.clips[this.name].markers;
    if (this.onMarker) for (const m in marks) if ((marks[m] > this.last && marks[m] <= t) || (t < this.last && (marks[m] > this.last || marks[m] <= t))) this.onMarker(this.name, m);
    this.last = t;
  }
  #talk(dt) {
    let shape = null;
    if (this.speech) {
      const now = this.speech.clock(), cues = this.speech.cues; let n = -1; while (n + 1 < cues.length && cues[n + 1].time <= now) n++;
      shape = n < 0 ? 'sil' : cues[n].viseme;
      if (n !== this.cue) { if (n > 0 && shape !== 'sil' && cues[n - 1].viseme === 'sil' && Math.random() < .6) this.nodV += .55 * (.5 + this.level * .5); this.cue = n; } // small nod on new words
    }
    for (const k of this.visemes) {
      this.cur[k] = THREE.MathUtils.damp(this.cur[k] || 0, shape && k === 'viseme_' + shape ? 1 : 0, 22, dt);
      if (this.speech || this.cur[k] > .01) for (const f of this.faces) if (k in f.dict) f.w[f.dict[k]] = this.cur[k];
    }
  }
  #life(dt, E, plain) {
    const { damp } = THREE.MathUtils, on = this.over;
    // blinking: uneven gaps, sometimes twice, slower when sad or sleepy
    const b = this.blink, slow = ['sad', 'sleepy', 'caring'].includes(this.emotion) ? 1.6 : 1; b.next -= dt;
    if (b.t < 0 && b.next <= 0 && plain) b.t = 0;
    if (b.t >= 0) {
      b.t += dt / slow; const v = b.t < .07 ? b.t / .07 : b.t < .10 ? 1 : Math.max(0, 1 - (b.t - .10) / .14);
      for (const f of this.faces) for (const k of ['blink_L', 'blink_R']) if (k in f.dict) f.w[f.dict[k]] = Math.max(f.w[f.dict[k]], v);
      if (b.t > .24) { b.t = -1; b.again = !b.again && Math.random() < .18; b.next = b.again ? .08 : 1.8 + Math.random() * 3.6; }
    }
    // eyes: tiny jumps, mostly on the child, looking away for a moment now and then
    const g = this.gaze; g.next -= dt;
    if (g.next <= 0) { const away = Math.random() < (this.speech ? .22 : .12); const r = away ? .13 : .03; g.tx = (Math.random() - .5) * 2 * r; g.ty = (Math.random() - .4) * r; g.next = away ? .5 + Math.random() * .6 : .7 + Math.random() * 1.8; }
    g.x = damp(g.x, g.tx, 26, dt); g.y = damp(g.y, g.ty, 26, dt);
    // head: leans into the feeling, nods while talking, never perfectly still
    this.nodV += (-this.nod * 90 - this.nodV * 13) * dt; this.nod += this.nodV * dt; const t = this.time;
    const drift = [.012 * Math.sin(t * .9) + .006 * Math.sin(t * 2.1), .018 * Math.sin(t * .63 + 1), .012 * Math.sin(t * .77 + 2)];
    this.head = this.head.map((v, i) => damp(v, E.head[i] * this.level, 3.2, dt));
    const q = new THREE.Quaternion(), e = new THREE.Euler(), add = (n, x, y, z) => { const k = this.bones.find(b => b.n === n); k.o.quaternion.multiply(q.setFromEuler(e.set(x * on, y * on, z * on))); };
    add('head', this.head[0] * .7 + drift[0] + this.nod, this.head[1] * .7 + drift[1] + g.x * .35, this.head[2] * .7 + drift[2]);
    add('neck', this.head[0] * .3, this.head[1] * .3, this.head[2] * .3); add('chest', this.head[0] * .25, 0, this.head[2] * .12);
    add('eye_L', g.y, 0, g.x); add('eye_R', g.y, 0, g.x);
  }
}
