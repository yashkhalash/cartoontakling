import * as THREE from 'three';
import { Mascot } from './mascot/mascot.js';

// ---------- 3D view
const box = document.getElementById('mascot');
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2)); box.append(renderer.domElement);
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(26, 1, 0.1, 20);
scene.add(new THREE.HemisphereLight(0xffffff, 0xc9b6e6, 2));
const key = new THREE.DirectionalLight(0xffffff, 1.5); key.position.set(-1.2, 3, 3); scene.add(key);
const resize = () => {
  const w = box.clientWidth, h = box.clientHeight; renderer.setSize(w, h); camera.aspect = w / h;
  camera.position.set(0, 0.7, 3.3 / Math.min(1, w / h)); camera.lookAt(0, 0.64, 0); camera.updateProjectionMatrix();
};
new ResizeObserver(resize).observe(box); resize();

const info = await (await fetch(MASCOT_URL + 'mascot_clips.json')).json();
const mascot = await Mascot.load(MASCOT_URL + 'mascot.glb', info);
scene.add(mascot.object); mascot.play('Welcome');
const clock = new THREE.Clock();
renderer.setAnimationLoop(() => { mascot.update(Math.min(clock.getDelta(), 0.1)); renderer.render(scene, camera); });
window.mascot = mascot; // handy for testing in the browser console

// ---------- speaking (the browser's own voice; swap in your voice service here)
let turn = 0;
const show = text => { document.getElementById('reply').textContent = text; };
const wait = ms => new Promise(r => setTimeout(r, ms));
function say(text, emotion = 'neutral', intensity = 0.7) {
  const id = turn, seconds = Math.max(1, text.length * 0.066), start = performance.now();
  show(text);
  mascot.speak(Mascot.cuesFromText(text, seconds), () => (performance.now() - start) / 1000, emotion, intensity);
  let done = false; const end = () => { if (done || id !== turn) return; done = true; mascot.endSpeech(); };
  if ('speechSynthesis' in window) { speechSynthesis.cancel(); const u = new SpeechSynthesisUtterance(text); u.pitch = 1.3; u.onend = end; speechSynthesis.speak(u); }
  setTimeout(end, seconds * 1000 + 1500); // safety net if the voice never reports back
}
function interrupt() { turn++; mascot.stopSpeech(); window.speechSynthesis?.cancel(); return turn; }

// Shown until your AI is connected in app.py
const PLACEHOLDER = {
  caring: "I'm sorry you feel that way. I'm right here with you. Let's take it one small step at a time.",
  happy: 'That makes me so happy! Tell me more.', excited: 'Wow, that is wonderful news! I want to hear all about it!',
  proud: 'You did it! You worked hard, and I am proud of you.', amused: 'Ha ha! That is so funny!',
  curious: "Good question! Let's find out together.", neutral: 'I see. Tell me a little more.',
};

// ---------- conversation: listen > react > think > answer with feeling
const input = document.getElementById('text');
input.addEventListener('focus', () => { interrupt(); mascot.listen(input.value); });
input.addEventListener('input', () => mascot.listen(input.value));
input.addEventListener('blur', () => { if (mascot.name === 'Listen') { mascot.play('Idle'); mascot.setEmotion('neutral'); } });
document.getElementById('ask').addEventListener('submit', async e => {
  e.preventDefault(); const text = input.value.trim(); if (!text) return;
  const id = interrupt(), felt = Mascot.guessEmotion(text), feel = Mascot.replyEmotion(felt.emotion);
  input.value = ''; input.blur();
  try {
    const answer = fetch(ASK_URL, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }) })
      .then(async r => { const d = await r.json(); if (!r.ok) throw new Error(d.error); return d; });
    answer.catch(() => {}); // handled below
    if (felt.intensity >= 0.6) await mascot.react(feel, felt.intensity); // the mascot reacts at once, while the AI is still working
    if (id !== turn) return;
    mascot.think(); const data = await answer; await wait(500); if (id !== turn) return;
    const emotion = data.emotion || feel;
    say(data.reply || PLACEHOLDER[emotion] || PLACEHOLDER.neutral, emotion, data.intensity ?? Math.max(0.5, felt.intensity));
  } catch (err) { if (id !== turn) return; show(err.message || 'Could not get an answer. Try again.'); mascot.react('confused'); }
});

// ---------- quiz
document.querySelectorAll('[data-answer]').forEach(b => b.addEventListener('click', () => {
  interrupt(); const right = b.dataset.answer === '5';
  show(right ? 'Yes! 2 + 3 is 5.' : 'Not quite. Have another go!');
  mascot.play(right ? 'Celebrate' : 'Try_Again'); mascot.setEmotion(right ? 'proud' : 'caring', 0.7, 6);
}));
