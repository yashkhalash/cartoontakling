# Mascot: developer package

A rigged, animated 3D mascot for a children's learning app: 23 animation clips plus lip-sync mouth shapes.

| Folder | Contents |
|---|---|
| `app/` | **Start here.** `mascot.glb` (model and all clips), `mascot.js` (three.js controller), `demo.html` (working example) |
| `blender/` | `Mascot.blend` (editable source, Blender 5.3 or newer) and `Mascot_Guide.md` (rig controls, editing, which clip to use when) |
| `preview/` | Pictures |

## Run the demo
Browsers block model loading from a double-clicked file, so use a local server:

```
cd app
npx serve
```
Open the address it prints and add `/demo.html`. The demo loads three.js from a CDN, so it needs internet.

## Web app (three.js)
```
npm install three@0.180.0
```
Copy `mascot.js` into your source and `mascot.glb` into your public folder.

```js
import * as THREE from 'three';
import { Mascot } from './mascot.js';

const mascot = await Mascot.load('/mascot.glb');
scene.add(mascot.object);            // your scene needs lights
const clock = new THREE.Clock();
renderer.setAnimationLoop(() => {
  mascot.update(clock.getDelta());
  renderer.render(scene, camera);
});
```

## Connect it to the AI conversation
| Event | Call |
|---|---|
| Microphone opens | `mascot.setState('Listen')` |
| Request sent to the AI | `mascot.setState('Think')` |
| Voice starts | `mascot.setState('Talk')` |
| Voice engine sends a mouth shape | `mascot.setViseme('aa', 0.9)` |
| No mouth-shape data available | `mascot.speak(replyText)` (estimated from text, not from the audio) |
| Voice ends | `mascot.stopSpeaking(); mascot.setState('Idle')` |
| Right answer / wrong answer | `mascot.play('Good_Job')` / `mascot.play('Try_Again')` |

`setState` loops until changed. `play` runs a one-time clip once, then returns to the current state.

**Loops:** Idle, Listen, Think, Talk, Talk_Excited, Happy, Clap, Walk, Dance, Sleepy
**One-time:** Wave, Smile, Blink, Nod_Yes, Shake_No, Good_Job, Try_Again, Celebrate, Laugh, Surprised, Confused, Sad, Present

**Mouth shapes for `setViseme`:** PP FF TH DD kk CH SS nn RR aa E ih oh ou (Oculus names; in the model they start with `viseme_`). If your voice service uses other names or numbers, such as Azure viseme IDs, map them to these.

## Flutter, React Native, Unity and others
`mascot.glb` is standard glTF 2.0 with skinning, morph targets and named clips. Use a loader that supports all three.
- **Flutter / native mobile:** simplest is to show the web version in a WebView and send it messages.
- **React Native:** a three.js-based renderer or a WebView.
- **Unity:** a glTF importer such as glTFast. `mascot.js` does not apply; use the clip and mouth-shape names above.

Only the three.js version has been tested, in Chrome on a computer. Test on your target phones and tablets.

## Technical details
About 23,000 triangles, 39 bones, 5 meshes, 2.3 MB, no texture files, no compression. Height 1.2 m, feet at the origin. Clips authored at 30 fps. `Walk` stays in place.

## Changing the model
Edit `Mascot.blend`, click **Export GLB for app** in the Mascot panel, then replace `app/mascot.glb`. Keep clip names the same or update the code.
