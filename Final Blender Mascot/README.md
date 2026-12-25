# Mascot developer package

## Start here

1. Double-click `Mascot_Tester.html` to see every animation. No server needed.
2. Run the working Flask example:

```
cd flask_example
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000. Type something a child might say, such as "I am scared of the dark" or "I did it!". The mascot listens, reacts with feeling, thinks, answers and then calms down.

## What is in the package

| Path | Purpose |
|---|---|
| `Mascot_Tester.html` | Preview of all 34 clips |
| `flask_example/app.py` | Server. **Connect your AI service in `ask_ai()`.** Includes a ready system prompt that makes the AI return a feeling with every answer |
| `flask_example/static/app.js` | Page logic: the listen, react, think, answer flow, speech and quiz |
| `flask_example/static/mascot/mascot.glb` | Model, skeleton, clips and face shapes (glTF 2.0, 3.7 MB, about 41,000 triangles, 38 joints) |
| `flask_example/static/mascot/mascot_clips.json` | Clip lengths, loop flags and marker times |
| `flask_example/static/mascot/mascot.js` | `Mascot` controller for three.js, including the emotion system |
| `flask_example/static/vendor/three/` | three.js 0.170.0 (MIT licence), so no CDN is needed |
| `blender_source/Mascot_Animated.blend` | Editable project, Blender 5.3 |

## Adding it to the existing app

Copy `static/mascot/` and `static/vendor/three/` into the app's `static/` folder. Copy the import map from `templates/index.html` and the "3D view" part of `static/app.js` into the page.

The mascot is 1.2 units tall, stands at the origin and faces +Z (towards the camera).

## Emotions in conversation

The AI returns the feeling, and the mascot acts it:

```json
{"reply": "You did it! I am proud of you.", "emotion": "proud", "intensity": 0.8}
```

Feelings: `neutral happy excited amused proud grateful caring sad worried surprised curious thinking confused shy upset sleepy`

```js
mascot.listen(textSoFar);                          // child is typing or talking; the face follows their mood
await mascot.react('caring', 0.8);                 // whole-body reaction, then back to Idle
mascot.think();                                    // while waiting for the AI
mascot.speak(cues, clock, 'proud', 0.8);           // talk with feeling: face, head, gesture speed and lip-sync
mascot.endSpeech();                                // the feeling lingers, then fades
mascot.setEmotion('happy', 0.6, 5);                // face only, for 5 seconds

Mascot.guessEmotion("I'm not happy today");        // {emotion: 'sad', intensity: 0.74}
Mascot.replyEmotion('sad');                        // 'caring': what a kind friend shows back
```

`guessEmotion` is a small English keyword check. It lets the mascot react instantly and works as a backup, but it will misread some sentences, so use the feeling your AI returns for the answer.

Built in, with nothing to call: uneven blinking, small eye movements, slight head motion, nods on new words, and brows that move before the eyes and mouth. To adjust how a feeling looks, edit the `EMOTIONS` table at the top of `mascot.js`.

If a child writes about being hurt or in danger, an animation is not enough. The app needs its own safety step for that, such as alerting a responsible adult.

## Other controls

```js
const mascot = await Mascot.load('/static/mascot/mascot.glb', info);  // info = mascot_clips.json
scene.add(mascot.object);
mascot.update(deltaSeconds);          // every frame
mascot.play('Wave');                  // optional: fade time in seconds (0.3), speed (1)
mascot.onMarker = (clip, marker) => {};  // fires as a playing clip passes a marker
```

## Lip-sync

```js
// Best: mouth timings from the voice service, in seconds
mascot.speak([{time: 0, viseme: 'PP'}, {time: 0.12, viseme: 'aa'}], () => audio.currentTime, 'happy', 0.6);
audio.onended = () => mascot.endSpeech();

// No timings: estimate from the text and audio length
mascot.speak(Mascot.cuesFromText(text, audio.duration), () => audio.currentTime, 'happy', 0.6);
```

Mouth names: `sil PP FF TH DD kk CH SS nn RR aa E ih oh ou`. The example uses the browser's built-in voice with estimated timings, so its lip-sync is approximate.

## Which clip to use

| Moment | Clip |
|---|---|
| App opens | `Welcome` or `Wave` |
| Child is speaking or typing | `Listen` |
| Waiting for the AI | `Think` |
| AI is speaking | `Talk` or `Talk_Excited` |
| Right answer | `Good_Job`, `Clap` or `Celebrate` |
| Wrong answer | `Try_Again` |
| Showing a picture or question | `Present` |
| Counting, finger games | `Count_123`, `Finger_Wiggle` |
| New idea or hint | `Idea` |
| Something went wrong | `Confused` |

## All clips

| Clip | Plays | Seconds | Markers |
|---|---|---|---|
| `Blink` | once, then Idle | 0.4 | open, closed, open_again |
| `Celebrate` | once, then Idle | 3.0 | ready, crouch, jump_1_top, land_1, jump_2_top, land_2, cheer, end |
| `Clap` | loops | 2.0 | open, clap_1, clap_2, clap_3, clap_4, clap_5, clap_6, loop_end |
| `Comfort` | once, then Idle | 4.1 | start, arms_open, kind_nod, slow_blink, hold_end, end |
| `Confused` | once, then Idle | 3.0 | neutral, shrug, blink, tilt_other_side, hold_end, end |
| `Count_123` | once, then Idle | 5.0 | hand_up, one, two, three, end |
| `Curious` | once, then Idle | 3.0 | start, lean_in, look_across, interest, end |
| `Dance` | loops | 2.1 | left_1, right_1, left_2, right_2, loop_end |
| `Finger_Wiggle` | loops | 2.4 | wiggle_start, wave_2, wave_3, loop_end |
| `Good_Job` | once, then Idle | 2.6 | start, thumb_up, grin, hold_end, end |
| `Happy` | loops | 2.0 | bounce_1, bounce_2, bounce_3, bounce_4, loop_end |
| `Idea` | once, then Idle | 2.8 | start, idea, blink, hold_end, end |
| `Idle` | loops | 4.0 | idle_start, blink_1, breath_mid, blink_2, loop_end |
| `Laugh` | once, then Idle | 2.3 | start, laugh_on, laugh_off, end |
| `Listen` | loops | 4.0 | listen_start, nod_1, nod_2, lean_in, loop_end |
| `Nod_Yes` | once, then Idle | 1.6 | start, nod_1, nod_2, end |
| `Present` | once, then Idle | 3.0 | start, show_content, look_at_child, arm_down, end |
| `Proud` | once, then Idle | 3.1 | start, hand_on_chest, eyes_smile, hold_end, end |
| `Sad` | once, then Idle | 3.3 | neutral, sad_pose, slow_blink, sigh, recover, end |
| `Shake_No` | once, then Idle | 1.8 | start, turn_1, turn_2, turn_3, end |
| `Shy` | once, then Idle | 3.6 | start, shy_on, peek_up, sway, hold_end, end |
| `Sleepy` | loops | 4.0 | inhale, exhale, loop_end |
| `Smile` | once, then Idle | 2.0 | neutral, smile_on, eyes_smile, hold_end, neutral_end |
| `Surprised` | once, then Idle | 2.3 | neutral, anticipation, surprise_hit, blink, hold_end, end |
| `Talk` | loops | 4.0 | talk_start, gesture_left, gesture_right, gesture_both, loop_end |
| `Talk_Excited` | loops | 3.0 | talk_start, arms_up_1, arms_up_2, point_up, loop_end |
| `Thank_You` | once, then Idle | 3.3 | start, hands_to_heart, bow, rise, end |
| `Think` | loops | 4.0 | think_start, finger_tap, blink_and_shift, look_other_side, loop_end |
| `Try_Again` | once, then Idle | 3.0 | start, kind_look, fist_up, fist_pump, hold_end, end |
| `Upset` | once, then Idle | 3.0 | start, frown, small_no, hold_end, end |
| `Walk` | loops | 1.1 | left_contact, pass_1, right_contact, pass_2, loop_end |
| `Wave` | once, then Idle | 3.0 | wave_start, hand_up, swing_1, swing_2_grin, swing_3, hand_down, wave_end |
| `Welcome` | once, then Idle | 3.3 | welcome_start, pose_on, blink, hold_end, end |
| `Worried` | once, then Idle | 3.6 | start, worry_on, fidget, look_aside, recover, end |

## Changing an animation

1. Open the `.blend` file and click **Allow Execution** if asked.
2. In the 3D view press N and open the **Mascot** tab. Pick a clip, edit its keyframes and save. The tab has sliders for the face and for every finger.
3. Click **Export GLB for app**. `mascot.glb` is written next to the `.blend` file. Copy it into `static/mascot/`.
4. If you added a clip, or changed a clip's length or markers, update `mascot_clips.json` to match.

## Tested

The tester and the Flask example were run in desktop Chrome. Phones, tablets, Safari and Firefox still need a check on real devices. `app.run()` is Flask's development server, so use a production server when you go live.
