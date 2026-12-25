// The still 3D Elvo, shown by three.js. Drag to turn it. It has the same functions as the Rive one in character.js, so
// app.js can use either, but the model has no moves, moods or mouth shapes, so those functions do nothing.
// The model, lights and camera are those of Elvo_Static_Developer_Package.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

export async function createCharacter3D(canvas) {
  const model = await new GLTFLoader().loadAsync(new URL('elvo_mascot_static.glb', import.meta.url).href);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));

  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(20, 1, 0.1, 50);
  const light = new THREE.DirectionalLight(0xffffff, 1.25);
  light.position.set(0.1, 2.6, 4);
  scene.add(new THREE.HemisphereLight(0xffffff, 0xb9a2e0, 2.1), light, model.scene);

  camera.position.set(0, 0.6, 1);
  const controls = new OrbitControls(camera, canvas);
  controls.target.set(0, 0.6, 0); controls.enablePan = controls.enableZoom = false;
  controls.minPolarAngle = 1; controls.maxPolarAngle = 1.6;
  canvas.style.touchAction = 'pan-y'; // a finger can still scroll the page up and down
  const draw = () => renderer.render(scene, camera); // only when something changed
  controls.addEventListener('change', draw);

  function fit() {
    const { clientWidth: width, clientHeight: height } = canvas;
    if (!width || !height) return; // hidden
    renderer.setSize(width, height, false);
    camera.aspect = width / height; camera.updateProjectionMatrix();
    const distance = Math.max(1.35, 1.15 / camera.aspect) / 2 / Math.tan(camera.fov * Math.PI / 360);
    camera.position.sub(controls.target).setLength(distance).add(controls.target);
    controls.update(); draw();
  }
  new ResizeObserver(fit).observe(canvas); // also when it is shown again

  const nothing = () => {};
  return { gestures: [], gesture: nothing, setMode: nothing, setMood: nothing, setMouth: nothing, followMouth: nothing, perform: nothing };
}
