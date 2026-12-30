# Elvo: Cartoon Character App

A live call with Elvo, a cartoon character. Talk or type, and it answers in the same language. GPT-6 Luna (or a backup AI) writes a short reply, ElevenLabs says it, and the mouth moves to match. Without keys it runs in demo mode, with fixed replies and no sound. There is no login yet.

## Project at a glance

- **Cartoon character:** Blender (3D) or Rive (2D), set by `RIVA_ANIMATION` in `.env`
- **Listening:** ElevenLabs (Scribe v2) or Inworld (STT 1.5), set by `ELEVEN_LISTENING` in `.env`, with Groq as the backup
- **Voice:** ElevenLabs (Eleven v3 Conversational), or Inworld, Google or Amazon, set by `VOICE_SERVICE` in `.env`
- **Reply:** OpenAI (GPT-6 Luna)

How one turn works:

1. The user speaks, and ElevenLabs turns the speech into text. Typing skips this step.
2. GPT-6 Luna writes a short reply, and a second request checks that it is safe.
3. ElevenLabs turns the reply into speech.
4. The browser moves the character's mouth and face to match.

**Status:** working on a local computer, not live yet. Before launch it needs online hosting with `https` (the server only accepts `localhost` now), login, and limits on how much each user can spend.

## Production cost

US dollars before tax, using ElevenLabs and OpenAI prices checked on 25 December 2026. These are estimates, so compare them with the real bill after a few calls. Blender and Rive cost the same: both are free and run on the user's own device.

### 1 student

| Talking time | Normal replies | Long replies |
| --- | --- | --- |
| 1 minute | about $0.015 | about $0.025 |
| 5 minutes | about $0.08 | about $0.13 |
| 10 minutes | about $0.15 | about $0.25 |
| 20 minutes | about $0.30 | about $0.50 |
| 30 minutes | about $0.45 | about $0.75 |
| 60 minutes | about $0.90 | about $1.50 |
| 20 minutes a day for 30 days | about $9 | about $15 |

The server and backup, about $15 a month, are extra and shared by all students.

One minute with normal replies:

| Part | Cost | Based on |
| --- | --- | --- |
| Animation (Blender or Rive) | $0 | Runs on the user's device |
| Voice (ElevenLabs v3 Conversational) | $0.011 | 4 replies of 68 characters, $0.04 per 1,000 characters. Long replies are about 125 characters |
| Listening (ElevenLabs Scribe v2) | $0.001 to $0.003 | 16 seconds of sound, $0.20 an hour. Unclear speech is sent up to three times |
| Replies and safety check (GPT-6 Luna) | $0.002 | About 1,850 tokens in and 450 out for each reply, $0.10 and $0.50 per million |

Without an OpenAI key, Groq writes the replies, at its own prices, which are not included here.

### 10 users talking at the same time

A month with normal replies. The total depends on how many hours a day all 10 are talking.

| Per month | 1 hour a day | 8 hours a day | 24 hours a day |
| --- | --- | --- | --- |
| Server and backup | $15 | $15 | $15 |
| Animation | $0 | $0 | $0 |
| Voice (ElevenLabs) | $196 | $1,567 | $4,700 |
| Replies (GPT-6 Luna) and listening (ElevenLabs) | $46 to $78 | $364 to $620 | $1,092 to $1,860 |
| GPU | $0 | $0 | $0 |
| **Total** | **about $260 to $290** | **about $1,950 to $2,200** | **about $5,800 to $6,600** |

### 100 daily users, compared with other services

10 minutes each a day: 30,000 minutes a month, with normal replies. The LemonSlice, bitHuman and GPU prices were checked on 23 December 2026.

| Per month | This project (Blender or Rive) | With LemonSlice | With bitHuman |
| --- | --- | --- | --- |
| Animation | $0 | $3,000 to $6,600 | about $1,000 |
| Voice (ElevenLabs) | $326 | $326 | $326 |
| Replies (GPT-6 Luna) and listening (ElevenLabs) | $76 to $129 | $76 to $129 | $76 to $129 |
| Server and backup | $15 | $15 | $15 |
| GPU | $0 | $0 | $0 |
| **Total** | **about $420 to $470** | **about $3,400 to $7,100** | **about $1,400 to $1,500** |

- **[LemonSlice](https://lemonslice.com/pricing):** $0.10 to $0.22 a minute for the video only, depending on the plan.
- **[bitHuman](https://docs.bithuman.ai/pricing):** Expression 2, its model for cartoon characters, in its cloud: 4 credits a minute, so 120,000 credits a month. The $999 plan includes 250,000.
- **GPU:** only needed to host AI models ourselves. One [RunPod](https://www.runpod.io/pricing) GPU running all month costs about $200 (RTX A5000), $650 (RTX 4090) or $1,530 (A100 80 GB).

### Cost with other voices

Euros for one child in a month, 20 minutes a day, 1,000 children. Run `python costs.py` to see it again after changing the prices or habits at the top of that file. The answer to the client is in `docs/client-reply.md`.

| Voice | Voice only | Total, nothing recorded | Total, 30% recorded | Total, 50% recorded |
| --- | --- | --- | --- | --- |
| ElevenLabs v4 | €12.21 | €13.87 | €10.21 | €7.77 |
| ElevenLabs v3 Conversational, v4 Turbo or Flash | €6.10 | €7.77 | €5.93 | €4.71 |
| Inworld TTS-2, no plan | €3.68 | €5.34 | €4.43 | €3.82 |
| Inworld TTS-2, Growth plan | €2.21 | €3.87 | €3.32 | €2.95 |
| Inworld TTS-2 Flash, no plan | €2.29 | €3.95 | €3.26 | €2.81 |
| Inworld TTS-2 Flash, Developer plan | €1.22 | €2.88 | €2.52 | €2.27 |
| Inworld TTS-2 Flash, Growth plan from 10,000 children | €1.07 | €2.73 | €2.41 | €2.20 |
| Google Neural2 (no Arabic) | €2.98 | €4.64 | €3.91 | €3.42 |
| Google WaveNet | €0.75 | €2.41 | €2.22 | €2.10 |
| Amazon Polly Neural | €4.88 | €6.54 | €5.08 | €4.10 |
| Amazon Polly Standard | €1.22 | €2.88 | €2.52 | €2.27 |

## Voice services

`ELEVEN_VOICE` in `.env` is the simple switch: `true` is ElevenLabs, `false` is Inworld, which needs `INWORLD_API_KEY`. `INWORLD_MODEL` then chooses `flash` (TTS-2 Flash, the cheapest, also when empty) or `tts-2`, which also speaks with the mood of the reply. Each has its own recordings, so run `python record.py phrases` after choosing. For any other voice, leave `ELEVEN_VOICE` empty and set `VOICE_SERVICE`. Restart after a change. Listening has its own setting, below.

| `VOICE_SERVICE` | Key | Notes |
| --- | --- | --- |
| `elevenlabs` (or empty), `elevenlabs-v4`, `elevenlabs-v4-turbo`, `elevenlabs-flash` | `ELEVENLABS_API_KEY` | Tested live in English, French and Arabic on 28 December 2026. Flash has no Gujarati |
| `inworld`, `inworld-flash` | `INWORLD_API_KEY` | Tested live in English, French and Arabic on 28 December 2026. `inworld` also speaks with the mood of the reply. Choose the voice with `INWORLD_VOICE` |
| `google-wavenet`, `google-neural2` | `GOOGLE_TTS_KEY` | Neural2 has no Arabic or Gujarati |
| `polly-standard`, `polly-neural` | `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | No Gujarati. The mouth shapes are charged as a second request |

Google and Amazon were written from their documentation and tested only with faked answers. Try each with a real key before relying on it. Google's documentation does not say clearly that this service accepts API keys. Google and Amazon read any language other than French, Arabic, Hindi and Gujarati with the English voice.

- **Samples:** `python record.py samples` says the same sentence with every service that has a key and writes WAV files to `samples/`.
- **Recorded phrases:** `phrases.json` holds praise, short lessons and safety lines. The reply model is asked to use them word for word, and then only the rest of the reply is bought. Each voice has its own recordings in `fixed_lines/`. After choosing the voice, run `python record.py phrases` and commit the folder.
- **Measure it:** **Moves, moods and speech test** shows how many letters were bought and how many came from recordings.

### Listening

`ELEVEN_LISTENING` in `.env`: `true` (or empty) is ElevenLabs Scribe v2, `false` is Inworld STT 1.5, which needs `INWORLD_API_KEY` and costs half as much ($0.10 an hour). Groq is the backup of both.

A test on 29 December 2026 with 27 short clips of Elvo's own voice, half of them with noise:

| Wrong words | English | French | Arabic | Median time |
| --- | --- | --- | --- | --- |
| ElevenLabs | 0 of 73 | 4 of 77 | 15 of 52 | 0.9 s |
| Inworld | 0 of 73 | 3 of 77 | 13 of 52 | 1.3 s |

With Inworld, the page sends the words on while the child still speaks (`live.py`), so they are ready about 0.4 seconds after the last one, instead of about 1.6 (nine clips on 30 December 2026, with the same words both ways). If that does not work, the whole recording is sent as before. Each child who is speaking uses one of the live streams that the Inworld plan allows at the same time.

It was not tested with children. Inworld has no Gujarati and does not tell which language it heard, so the app sees it from the words: anything that is not French, Arabic or Hindi counts as English. Once it also invented a sentence for plain noise.

## Languages, age and topics

| Setting in `.env` | Meaning |
| --- | --- |
| `APP_LANGUAGES` | The languages children speak, such as `en,fr,ar`. Unclear speech is tried again only in these. With one language, it is never tried again. Empty means `en,hi,gu` |
| `CHILD_AGE` | `3-5`, `6-8` or `9-12`: how simply Elvo talks |
| `BLOCKED_TOPICS` | Topics Elvo declines, with commas between them |

With an OpenAI key, each turn is also sent to OpenAI's free moderation. If the child's words are flagged for self-harm, violence or sexual content, Elvo says the fixed help line. If moderation does not answer, the normal safety check still decides.

Elvo can show a short text on a board during a call. In a long silence it says a recorded line after 45 seconds and after three minutes (`waiting` in `web/lines.json`, `QUIET` in `web/app.js`). Silence itself is never sent or charged.

## Lessons

Elvo teaches like a teacher at a board. **Lessons** in a call opens a list, or the child says "teach me shapes". A lesson needs no AI and no new speech:

1. Elvo says the first line, which is recorded, and writes on the board.
2. The next steps are silent: Elvo points and writes. A step stays long enough to read. ▶ goes on at once, and 🔊 reads the step aloud with a recorded line, for children who cannot read yet.
3. The exercise is said, and the child taps an answer or says it. The page checks it, and Elvo praises or asks to try again with recorded lines. Most lessons have three exercises.

| What happens | Listening | AI | New speech |
| --- | --- | --- | --- |
| The explanation, and a tapped answer | none | none | none |
| A spoken answer, or asking for a lesson | paid | none | none |
| Any other question, or an open exercise such as "find something round" | paid | paid | paid |

The microphone is not used during the silent steps. The child can press **Raise hand** to ask something, and ▶ goes on with the lesson afterwards. **✕** on the board closes it and ends the lesson. During an exercise Elvo waits quietly, two minutes before the first waiting line and five before the second (`WORKING` in `web/app.js`).

The lessons are in `web/lessons.json`, in English, French and Arabic. The four there now are examples. To add one, copy its form: `steps` has what Elvo would `say` and what the `board` shows, `exercises` has the answers to tap, and its own question in `say` when it differs from the first, `words` has how children say those answers, and `ask` has the words that ask for the lesson. Then run `python record.py phrases`. The steps are played by `web/lessons.js`.

## Before children use it

Until these are settled, let only adults test it.

- **ElevenLabs:** its [policy](https://elevenlabs.io/use-policy) (9 October 2026) prohibits apps directed at people under 18 unless ElevenLabs has approved them in writing.
- **OpenAI:** its [agreement](https://openai.com/policies/services-agreement/) does not let minors use its services without consent from a parent or guardian. Ask OpenAI in writing about an app for young children.
- **Groq:** its [agreement](https://console.groq.com/docs/legal/services-agreement) says users of its cloud services must be 18 or older, and its privacy policy says its services are not directed to children. Ask Groq in writing whether your app is allowed.
- **Gemini:** Google's [terms](https://ai.google.dev/gemini-api/terms) do not allow the Gemini API in apps directed at, or likely to be used by, people under 18. Leave `GEMINI_API_KEY` empty for a children's app.
- **OpenRouter:** its [terms](https://openrouter.ai/terms) say users must be 18 or older. Ask it too.
- **Microphone:** during a call, each thing the child says is sent to ElevenLabs to turn it into words (to Groq if ElevenLabs does not answer), and the words are sent to an AI service for the answer. This app does not save the recording, but ElevenLabs, Groq and OpenAI may keep data for a time under their own terms. Get a parent's consent, and check the children's privacy law where you are.
- **AI mistakes:** a second model checks every reply, but it can miss things. An adult should stay nearby.

## Run it

Needs Python 3.10 or newer. There are no packages to install. Open a terminal in this folder, then:

| System | Get Python | Start |
| --- | --- | --- |
| Windows | Install from [python.org](https://www.python.org/downloads/) | `py server.py` |
| Mac | Install from [python.org](https://www.python.org/downloads/) | `python3 server.py` |
| Linux | Usually there already. If not: `sudo apt install python3` | `python3 server.py` |

Open http://localhost:8000. Press **Tap to call** and allow the microphone. The moves, moods and speech test are under **Moves, moods and speech test**. Press Ctrl+C in the terminal to stop.

Do not open `web/index.html` by double-clicking. The browser blocks the Rive file that way.

## Add your keys

1. Make an ElevenLabs key at https://elevenlabs.io/app/settings/api-keys. It needs the Text to Speech and Speech to Text permissions.
2. Copy the example settings file:
   - Windows: `copy .env.example .env`
   - Mac and Linux: `cp .env.example .env`
3. Open `.env` in a text editor and put the key after `ELEVENLABS_API_KEY=`. On Windows, check that Notepad did not name the file `.env.txt`.
4. Do the same for `OPENAI_API_KEY=`, with a key from https://platform.openai.com/api-keys, and for `GROQ_API_KEY=`, with a key from https://console.groq.com/keys. Groq is also the backup for listening.
5. Restart the server. The demo message on the page is gone.

Keep `.env` private. Only the Python server reads it, and the keys are never sent to the browser. If you set the same names as system environment variables, those are used instead of the file.

## When the page opens

Elvo waves, says hello and keeps talking until the child taps the call button: small games to play along with, jokes, counting, fun facts and invitations to call. It starts again about 8 seconds after a call ends. Elvo cannot hear the child before the call, because the microphone is only used during a call.

The lines are under `invite` in `web/lines.json`, in English, French, Arabic, Hindi and Gujarati, chosen by the browser's language. Elvo rests 5 seconds after each line, then 12 and 25 seconds when the list repeats (`RESTS`). It is quiet while the page is in the background.

Browsers block sound until the first click on a page, so until then the words are shown in a bubble. A click anywhere lets Elvo speak.

The fixed lines (this list and the hello at the start of a call) are sent to ElevenLabs once. The server saves each one in `fixed_lines/` as a sound file (`.wav`) with its mouth shapes (`.txt`), and uses it for every visit, also after a restart, at no cost and without counting toward `DAILY_LIMIT`. If you change the words of a line or the voice, the new line is bought and saved the first time it is said. To make a line again, delete its two files and restart. Commit the folder, so the online app has the files too. Chat replies and typed text are never saved, apart from phrases that are already in `phrases.json`.

## On a phone

The page fits phones and tablets, upright or on their side. Upright, Elvo fills the screen above a sheet with the call button, and a call has one row of buttons at the bottom. The screen stays on during a call where the browser allows it.

To see this on a computer, press the phone, tablet or laptop icon at the top right of the home page. The real page then runs inside a drawing of that device, with **Rotate** to turn it, and calls work there too. **Close** goes back. The sizes are in `DEVICES` in `web/screens.html`. A real phone can still differ a little, such as in its keyboard and sound.

To use it like an app, open its `https` address on the phone. Android Chrome: press **Add Elvo to this device**, or use the browser menu. iPhone Safari: **Share**, then **Add to Home Screen**. It then opens full screen with its own icon. It still needs the internet. The name, colours and icons are in `web/manifest.webmanifest` and `web/icons/`.

## Put it online with Render

1. Push the code to GitHub. `.env` stays on your computer.
2. On render.com, make a **Web Service** from the repository. Language: Python 3. Build command: `python --version` (there is nothing to install). Start command: `python server.py`. Health check path: `/health`.
3. Under **Environment Variables**, add `APP_PASSWORD` (12 or more characters), `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`, `OPENAI_API_KEY` and `GROQ_API_KEY`. Render gives the address and the port by itself.
4. Deploy, open the `onrender.com` address, leave the user name empty or type anything, and enter the password.

## Put it online with Railway

The app needs a server that is always running, so it fits Railway as it is. It does not fit Vercel without rewriting the server. Keep it to adult testers until the points under "Before children use it" are settled.

1. In this folder, run `npx @railway/cli login`, then `npx @railway/cli init` and `npx @railway/cli up`. This sends the code from your computer, without `.env`. The first start fails until step 3 is done.
2. On railway.com, open the service, then **Settings > Networking > Generate Domain**.
3. Under **Variables**, add `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`, `OPENAI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY` and `APP_PASSWORD` (12 or more characters). Deploy again.
4. Open the address. Any user name works with your password.

`DAILY_LIMIT` is the most requests a day of each kind for all visitors together, 500 if not set. The counts start again after a restart, so set a spending limit at ElevenLabs, OpenAI and Groq too.

## How the chat works

- **Talking:** just speak. Elvo answers soon after you pause, then listens again. Your words are already being read during that pause (`EARLY` in `web/app.js`), and are read again if you go on. You can talk over it at any time, like on a real call: say "stop" and it goes quiet and listens, or ask something new and it drops the old answer. **Stop talking** and tapping the character do the same. If it interrupts itself, lower the volume or use headphones.
- **Noisy? Hold** (hold to talk): nobody has to use it, because Elvo listens by itself during the whole call. It only helps in a very noisy room: keep it pressed while you talk, and let go to send, up to 15 seconds. The space bar works too when the button is selected. Afterwards Elvo goes on listening by itself.
- **Raise hand:** press it while Elvo talks. Elvo stops, nods and listens to what you say, then the hand goes down. It also goes down after 10 quiet seconds.
- **Background noise:** Elvo only reacts to sounds with the pitch of a voice, so bangs, traffic, water and rustling are ignored. A sound without words gets no answer. A television or other people talking nearby are voices, so they can still be heard: turn them down, sit close to the microphone, or press **Mute**. If soft voices are missed, lower `SOFTEST` or `VOICE` in `web/app.js`; if noise gets through, raise it.
- **Typing:** press **Type**. This also works without a microphone.
- **Language:** detected from the voice by ElevenLabs Scribe v2, for each thing the child says. When the first answer is in doubt, the sound is also tried as Hindi and as Gujarati, and the best fit wins, with a small lean towards the language spoken just before. That costs two more requests, only for unclear speech. The reply model is told which language was heard. The page shows it too. One short, unclear word can still be mistaken; a whole sentence works best. If Scribe does not answer, Whisper on Groq listens, which is weaker in Hindi and Gujarati. The greeting uses the browser's language if it is Hindi or Gujarati, otherwise English.
- **View:** the call shows the full body. Press **Close up** for a nearer view, and **Full body** to go back.
- **Face:** the reply also chooses the mood: happy, excited, caring or surprised. Elvo smiles after talking and now and then while listening, and laughs after a joke, but not when the talk is about something sad.
- **Browser:** any current browser with a microphone. A phone needs an `https` address for the microphone, so for now use it on the computer that runs the server.
- **Replies:** one model writes them and a second request checks them. If the check says no, the character says a fixed, safe line. If the check fails, nothing is shown. The rules are at the top of `brain.py`.
- **Quality:** English and Hindi are the strongest. Gujarati and smaller languages are weaker, so have a speaker review them.
- **Order:** OpenAI first, then Groq, then Gemini, then OpenRouter. The next one is used when a service is down, out of limits or has a wrong key. The failed one is tried again after a short rest. A service without a key is skipped. To change the order or models, edit `SERVICES` in `brain.py`.

| Service | Setting in `.env` | Writes | Checks |
| --- | --- | --- | --- |
| OpenAI | `OPENAI_API_KEY` | `gpt-6-luna` | `gpt-6-luna` |
| Groq | `GROQ_API_KEY` | `openai/gpt-oss-120b` | `openai/gpt-oss-20b` |
| Gemini | `GEMINI_API_KEY` | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` |
| OpenRouter | `OPENROUTER_API_KEY` | `openai/gpt-oss-120b` | `openai/gpt-oss-20b` |

- **Limits:** Groq's [published base limits](https://console.groq.com/docs/rate-limits) on 23 December 2026 were 10 requests a minute and 100 a day for each model. They only matter when Groq is used: one request for listening and two for a reply.
- **Memory:** the last 12 messages are sent with each question. This app does not save the chat or the spoken replies.

## Choose the voice

Put a voice ID after `ELEVENLABS_VOICE_ID=` in `.env` and restart. If it is empty, the character uses "Jade - Upbeat and Natural" from ElevenLabs, which needs a paid plan. A voice you design yourself also works on the free plan, but the free plan does not allow commercial use.

| Voice | ID | Plan |
| --- | --- | --- |
| Jessica - Playful, Bright, Warm | `cgSgspJ2msm6clMCkdW9` | Free, but ElevenLabs retires it on 31 December 2026 |
| Chutki - Cute Kids Cartoon Character | `Jr72SE8p9OcJmr8hyX0D` | Paid |

To design one, open Voice Design in ElevenLabs and paste this:

```
Native English, neutral accent. Female, adult in her 20s. Studio quality. Persona: playful cartoon voice actress. Emotion: cheerful, curious, warm. Bright, light, bouncy timbre with a smile in every word. Lively pace with clear, simple pronunciation, playful ups and downs, and a small giggle in her delivery. Friendly and gentle, never shrill.
```

Pick a result, save it, and copy its voice ID. Try a Hindi and a Gujarati line before you settle on it.

It asks for an adult on purpose. ElevenLabs does not accept recordings of anyone under 18 or voices made to be recognized as a real child, and it bans child-like voices, even by adults, from its Voice Library. Its rules do not clearly say that a private, made-up child-like voice is allowed, so ask about that in your approval request.

## Languages

The child chooses the language on the home page, from those in `APP_LANGUAGES`, and the browser remembers it. The first time it is the language of the browser, or English. The whole call stays in that language, so English is not taken for French. In a call, a tap on the language at the top goes to the next one. With Inworld listening, the language is only a hint for Inworld, so when its words look like another language, the sound is sent to Whisper on Groq too, which can be told the language.

The voice speaks the language of the text. Hindi and Gujarati are recognised by their script, and ElevenLabs works out the others itself. It lists 70+ languages for this model.

By default the server uses `eleven_v3_conversational`. A live test on 23 December 2026 returned sound and letter timing in English, Hindi and Gujarati. If the model is ever refused or gives no timing, the server switches to `eleven_flash_v2_5` until the next restart and says so in the terminal. **That backup has no Gujarati**, so the page then shows a message for Gujarati text and spends no credits on it.

## Credits

The voice starts playing while the rest is still being made. An interrupted line is still charged in full.

Each line can have up to 300 characters. Apart from the recorded lines, every line uses credits, even a repeated one. Pressing **Stop** does not refund a line.

## What the character can do

| Part | Choices |
| --- | --- |
| Moves | Resting, listening, thinking, talking |
| Gestures | Wave, nod, shake the head, open arms, offer either hand, shrug, lean in, cheer, idea, two small hand beats, giggle, wink, look around |
| Moods | Happy, excited, caring, surprised |
| Mouth | 11 shapes, matched to the voice |
| Always on | Blinking, breathing and eyes that look around |

While Elvo talks, each sentence gets a gesture that fits its words, such as an offered hand for a question or a shrug for "I don't know". The hand goes up only to wave, when a call connects or when Elvo says goodbye. With Rive, the main point of the gesture comes on that word: the pauses in the voice show where each sentence begins. The words and gestures are in `MEANINGS` in `web/character.js`, in English, French, Arabic, Hindi, Gujarati and Spanish. Each gesture is one smooth movement that starts and ends at rest, and the next one begins only after a short pause. A gesture button pressed while Elvo is still moving does nothing, except Wave, which waits for its turn. Fingers do not move on their own, because each hand is one picture.

If the device is set to reduce motion, the character stands still and only its face changes.

## Rive or Blender

`RIVA_ANIMATION` in `.env` decides which character the app uses. After a change, save the file and reload the page. On an online host, set it in the host's settings instead, which restarts the app.

| Setting | Character |
| --- | --- |
| `RIVA_ANIMATION=true` | Only Rive (2D) |
| `RIVA_ANIMATION=false` | Only Blender (3D) |
| empty or missing | The page asks before each call |

With `true` or `false`, the home page, calls and test page all use that character, and nothing asks. To compare the two, set `SHOW_NAME` in `web/app.js` to `true`: a small label in the bottom right corner then names the character, and a tap on it changes to the other one until the page is reloaded. The rest of this part is about the empty setting and the Blender character.

**Tap to call** asks which Elvo to call: **Rive (2D)** or **Blender (3D)**. The voice, answers and mouth timing are the same, so the two can be compared fairly. The chosen one stays on the home page after the call, and the next call asks again.

The Blender character has 34 clips. It listens, thinks and talks with its own clips, and each sentence can add one that fits its words, such as counting on its fingers, clapping, dancing or comforting. Those words are in `MEANINGS` in `web/blender/character3d.js`, in front of the list it shares with Rive. Some clips, such as Upset and Walk, are only on the test page.

Drag the Blender character, also during a call, to turn it all the way round or to look from above. It goes on moving and talking meanwhile. A double tap turns it to the front, and each call starts facing the front. A single tap still stops the talking.

Under **Moves, moods and speech test**, **Test with** switches the character, and **Play all moves** plays every Blender clip once, in about two minutes. **Back** returns to Rive.

It is about 3.7 MB, sent compressed as 1.7 MB, plus three.js. With `RIVA_ANIMATION=false` it starts loading with the page, and an animated face shows until it is ready. With the empty setting it starts loading when **Tap to call** is pressed. If its files get other names, change `EARLY` in `server.py` too. After changing the model in Blender, copy the new `mascot.glb` (and `mascot_clips.json`, if clips changed) to `web/blender/`.

## The still 3D model

**Still model (3D)** on the test page is one waving pose that can be dragged to turn it. It has no moves, moods or mouth shapes, so those buttons are hidden and its mouth does not move when it speaks. It cannot be chosen for calls.

The model is about 2.8 MB, plus three.js, loaded only when it is first chosen. It comes from `Elvo_Static_Developer_Package/`. After changing it there, replace `web/elvo/elvo_mascot_static.glb`.

## Files

| File | Job |
| --- | --- |
| `server.py` | Small Python web server |
| `voice.py` | Settings, language, ElevenLabs, mouth timing and demo mode |
| `fixed_lines/` | Saved sound and mouth shapes of the lines that never change |
| `speakers.py` | The list of voice services, and Inworld, Google and Amazon |
| `phrases.json` | Praise, short lessons and safety lines, recorded once and used inside replies |
| `web/lines.json` | The greetings, invitations and waiting lines, recorded once |
| `web/lessons.js` | Plays the lessons and checks the answers, without the AI |
| `web/lessons.json` | The lessons: recorded lines, and what the board shows |
| `record.py` | Records the phrases, and makes samples to compare voices |
| `costs.py` | Works out the cost for one child |
| `brain.py` | Chat replies, the order of AI services, safety rules and the reply check |
| `ears.py` | Turns speech into text and detects the language |
| `live.py` | Sends what a child says to Inworld while it is spoken |
| `.env.example` | Example settings, to copy to `.env` |
| `web/character.riv` | The character as a Rive file: picture, bones, moves, moods and mouth shapes |
| `web/character.js` | Loads the Rive file and sets its inputs |
| `web/index.html`, `web/app.js` | The page, the live call, its buttons and playing the speech |
| `web/screens.html` | Shows the page inside a phone, tablet or laptop |
| `web/rive/` | Rive's web player, version 2.61.0 (MIT licence) |
| `web/blender/character3d.js` | The Blender character, with the same functions as `character.js` |
| `web/blender/mascot.glb`, `mascot_clips.json`, `mascot.js` | The 3D model, the list of its clips and its player, copied from `Final Blender Mascot/flask_example/static/mascot/` |
| `web/elvo/character3d.js` | Shows the still 3D model, with the same functions as `character.js` |
| `web/elvo/elvo_mascot_static.glb` | The still 3D model, copied from `Elvo_Static_Developer_Package/model/` |
| `web/elvo/three/` | three.js, version 0.180.0 (MIT licence), used by both 3D characters |
| `web/background.jpg` | The landscape behind the character |
| `rive-source/` | The script that builds `character.riv`, and the picture layers it uses |

`character.js` gives six functions: `setMode`, `setMood`, `setMouth`, `followMouth`, `gesture` and `perform`. The voice uses these same functions.

## The Rive file

`character.riv` was made by `rive-source/build_riv.py`, not by the Rive editor. The editor cannot open it for changes. To rebuild it:

```
pip install numpy pillow
python rive-source/build_riv.py rive-source/assets.js web/character.riv
```

An artist who remakes the character in the Rive editor should use one state machine named `Chat` with these inputs. Then their exported file can replace `web/character.riv` with no code change.

| Input | Type | Values |
| --- | --- | --- |
| `mode` | Number | 0 idle, 1 listening, 2 thinking, 3 talking, 4 still |
| `mood` | Number | 0 happy, 1 excited, 2 caring, 3 surprised |
| `mouth` | Number | 0 closed, 1 aa, 2 ah, 3 ee, 4 oh, 5 oo, 6 fv, 7 ll, 8 ss, 9 rr, 10 kk |
| `wave`, `nod`, `shake`, `open`, `offer`, `offer left`, `shrug`, `lean`, `cheer`, `idea`, `beat left`, `beat right`, `giggle`, `wink`, `look` | Triggers | Play that gesture once |

Rive plans to replace state machine inputs with data binding, so keep the player at 2.61.0 until the code is moved over.

## Tests

```
python -m unittest discover tests
node tests/lessons.test.js
node tests/character.test.js
```

Use `py` on Windows or `python3` on Mac and Linux. ElevenLabs and the AI services are faked in the tests, so they cost nothing.
