# Mascot guide

Needs Blender 5.3 or newer (the project was saved in 5.3.1).

## Files
| File | Use |
|---|---|
| `Mascot.blend` | The editable project: model, rig, 23 animations, lights, camera |
| `mascot.glb` | Model and all animations for the app |
| `mascot.js` | Ready-made controller for web apps using three.js |

## Turn on the Mascot panel
Blender blocks scripts in downloaded files by default. When it asks, choose **Allow Execution**. If it does not ask, open the **Scripting** tab, pick `mascot_panel.py` and press Run. Then in the 3D view press **N** and open the **Mascot** tab. The rig and animations work without the panel too.

## Play and edit animations
- **Everything in a row:** press Space. Each animation has a named marker on the timeline.
- **One animation:** click its name in the Mascot panel. Its keyframes and pose markers show in Dope Sheet > Action Editor (turn on Marker > Show Pose Markers).
- **Change it:** go to a frame, move a control, press **I** to key it. Keys can be dragged, copied and deleted as usual.
- **New animation:** click **New clip from current**, name it, edit it. It is included in the next export.
- **Back to the full reel:** click **Showreel**.

Without the panel: mute the two Showreel tracks in the NLA editor, then pick an animation in the Action Editor.

## Controls (Pose Mode)
| Control | What it does |
|---|---|
| `root` | Moves the whole mascot |
| `hips`, `spine`, `chest`, `neck`, `head` | Body. Feet stay planted when the hips move |
| `shoulder`, `upper_arm`, `forearm`, `hand` | Rotate the arms |
| `thumb`, `index`, `middle`, `pinky` | Two joints per finger |
| `foot_ik`, `knee_pole` | Move the feet, aim the knees |
| `hand_ik`, `elbow_pole` | Drag the hand instead of rotating the arm. Set Arm IK to 1 first |
| `eyes_look`, `eye_L`, `eye_R`, `mouth` | Rotate to slide them over the face |
| Sliders beside the mascot (`CTRL_...`) | Blink, happy, wide, sad and squint eyes; smile/sad, open, wide/round, grin and smirk mouth; breathing |

To clear a pose: select all (A), then Alt+R and Alt+G.

## Use in the app
| App moment | Clip |
|---|---|
| Waiting | `Idle`, `Sleepy` after a long pause |
| Child is speaking | `Listen` |
| AI is preparing an answer | `Think` |
| AI is speaking | `Talk`, `Talk_Excited` |
| Hello, goodbye | `Wave` |
| Correct | `Nod_Yes`, `Good_Job`, `Clap`, `Celebrate` |
| Not correct | `Shake_No`, `Try_Again` |
| Not understood | `Confused` |
| Showing a card or question | `Present` |
| Emotions | `Smile`, `Happy`, `Laugh`, `Surprised`, `Sad` |
| Songs, movement | `Dance`, `Walk` (in place) |

`Blink` is a separate clip; most other clips already blink.

```js
import { Mascot } from './mascot.js';
const m = await Mascot.load('mascot.glb');
scene.add(m.object);
m.setState('Listen');        // loops until changed
m.play('Good_Job');          // plays once, then returns to the state
m.setViseme('aa', 0.8);      // mouth shape from your speech service
m.speak('Well done!');       // or estimate the mouth from text
m.stopSpeaking();
m.update(deltaSeconds);      // every frame
```

Mouth shapes: `viseme_sil PP FF TH DD kk CH SS nn RR aa E ih oh ou` (the standard Oculus set). To drive the mouth without `mascot.js`, set these shapes after the animation has updated each frame.

The model is about 23,000 triangles, 1.2 m tall, in one 2.3 MB file.
