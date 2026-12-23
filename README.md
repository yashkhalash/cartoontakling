# Elvo: Cartoon Character App

A live call with Elvo, a cartoon character. Talk or type, and it answers in the same language. Groq (or a backup AI) writes a short reply, ElevenLabs says it, and the mouth moves to match. Without keys it runs in demo mode, with fixed replies and no sound. There is no login yet.

## Project at a glance

- **Cartoon character:** Rive
- **Voice:** ElevenLabs (Eleven v3 Conversational)
- **Reply:** Groq (GPT-OSS 120B)

How one turn works:

1. The user speaks, and Groq turns the speech into text. Typing skips this step.
2. Groq writes a short reply, and a second model checks that it is safe.
3. ElevenLabs turns the reply into speech.
4. Rive moves the character's mouth and face in the browser to match.

**Status:** working on a local computer, not live yet. Before launch it needs online hosting with `https` (the server only accepts `localhost` now), login, and limits on how much each user can spend.

## Production cost

### 10 users talking at the same time

US dollars a month, before tax. The total depends on how many hours a day all 10 are talking.

| Per month | 1 hour a day | 8 hours a day | 24 hours a day |
| --- | --- | --- | --- |
| Server and backup | $15 | $15 | $15 |
| Rive | $0 | $0 | $0 |
| ElevenLabs | $196 | $1,567 | $4,700 |
| LLMs and listening (Groq) | $36 | $288 | $864 |
| GPU | $0 | $0 | $0 |
| **Total** | **about $250** | **about $1,870** | **about $5,580** |

### 100 daily users, compared with other services

Estimate for 100 daily users, 10 minutes each: 30,000 minutes a month. US dollars, before tax, using prices checked on 23 December 2026.

| Per month | This project (Rive) | With LemonSlice | With bitHuman |
| --- | --- | --- | --- |
| Animation | $0 | $3,000 to $6,600 | about $1,000 |
| Voice (ElevenLabs) | $326 | $326 | $326 |
| Listening and replies (Groq) | $60 | $60 | $60 |
| Server and backup | $15 | $15 | $15 |
| GPU | $0 | $0 | $0 |
| **Total** | **about $400** | **about $3,400 to $7,000** | **about $1,400** |

- **This project:** assumes 4 replies a minute of 68 characters each. Longer replies cost more. The Groq figure is an estimate.
- **[LemonSlice](https://lemonslice.com/pricing):** $0.10 to $0.22 a minute for the video only, depending on the plan.
- **[bitHuman](https://docs.bithuman.ai/pricing):** Expression 2, its model for cartoon characters, in its cloud: 4 credits a minute, so 120,000 credits a month. The $999 plan includes 250,000.
- **GPU:** only needed to host AI models ourselves. One [RunPod](https://www.runpod.io/pricing) GPU running all month costs about $200 (RTX A5000), $650 (RTX 4090) or $1,530 (A100 80 GB).

## Before children use it

Until these are settled, let only adults test it.

- **ElevenLabs:** its [policy](https://elevenlabs.io/use-policy) (9 October 2026) prohibits apps directed at people under 18 unless ElevenLabs has approved them in writing.
- **Groq:** its [agreement](https://console.groq.com/docs/legal/services-agreement) says users of its cloud services must be 18 or older, and its privacy policy says its services are not directed to children. Ask Groq in writing whether your app is allowed.
- **Gemini:** Google's [terms](https://ai.google.dev/gemini-api/terms) do not allow the Gemini API in apps directed at, or likely to be used by, people under 18. Leave `GEMINI_API_KEY` empty for a children's app.
- **OpenRouter:** its [terms](https://openrouter.ai/terms) say users must be 18 or older. Ask it too.
- **Microphone:** during a call, each thing the child says is sent to Groq to turn it into words. This app does not save the recording. Get a parent's consent, and check the children's privacy law where you are.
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

1. Make an ElevenLabs key at https://elevenlabs.io/app/settings/api-keys. It needs the Text to Speech permission.
2. Copy the example settings file:
   - Windows: `copy .env.example .env`
   - Mac and Linux: `cp .env.example .env`
3. Open `.env` in a text editor and put the key after `ELEVENLABS_API_KEY=`. On Windows, check that Notepad did not name the file `.env.txt`.
4. Do the same for `GROQ_API_KEY=`, with a key from https://console.groq.com/keys.
5. Restart the server. The demo message on the page is gone.

Keep `.env` private. Only the Python server reads it, and the keys are never sent to the browser. If you set the same names as system environment variables, those are used instead of the file.

## When the page opens

First comes a blurred screen with only a big, bouncing **Tap to start** button, because browsers block sound until a tap. Then a story of about 10 seconds plays with music, sound effects and Elvo's voice: a child is bored with homework, a parent says "Study!", then the child opens the app and Elvo jumps out of the tablet. **Skip** or the Esc key ends it. It is left out when the device is set to reduce motion. Without a tap it starts by itself after 10 seconds, silent until a tap. The voice uses about 85 ElevenLabs characters each time and nothing is saved. The words and the seconds are at the top of `web/intro.js`.

Elvo waves, says hello and keeps talking until the child taps the call button: small games to play along with, jokes, counting, fun facts and invitations to call. It starts again about 8 seconds after a call ends. Elvo cannot hear the child before the call, because the microphone is only used during a call.

The eleven lines are in `INVITE` in `web/app.js`, in English, Hindi and Gujarati, chosen by the browser's language. Elvo rests 5 seconds after each line, then 12 and 25 seconds when the list repeats (`RESTS`). It is quiet while the page is in the background.

Browsers block sound until the first click on a page, so until then the words are shown in a bubble. A click anywhere lets Elvo speak.

Each line is sent to ElevenLabs once for each time the page is opened, about 650 characters for the whole list. Repeats are played from the page's memory and cost nothing. Nothing is saved on disk.

## Put it online with Render

1. Push the code to GitHub. `.env` stays on your computer.
2. On render.com, make a **Web Service** from the repository. Language: Python 3. Build command: `python --version` (there is nothing to install). Start command: `python server.py`. Health check path: `/health`.
3. Under **Environment Variables**, add `APP_PASSWORD` (12 or more characters), `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID` and `GROQ_API_KEY`. Render gives the address and the port by itself.
4. Deploy, open the `onrender.com` address, leave the user name empty or type anything, and enter the password.

## Put it online with Railway

The app needs a server that is always running, so it fits Railway as it is. It does not fit Vercel without rewriting the server. Keep it to adult testers until the points under "Before children use it" are settled.

1. In this folder, run `npx @railway/cli login`, then `npx @railway/cli init` and `npx @railway/cli up`. This sends the code from your computer, without `.env`. The first start fails until step 3 is done.
2. On railway.com, open the service, then **Settings > Networking > Generate Domain**.
3. Under **Variables**, add `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`, `GROQ_API_KEY`, `OPENROUTER_API_KEY` and `APP_PASSWORD` (12 or more characters). Deploy again.
4. Open the address. Any user name works with your password.

`DAILY_LIMIT` is the most requests a day of each kind for all visitors together, 500 if not set. The counts start again after a restart, so set a spending limit at ElevenLabs and Groq too.

## How the chat works

- **Talking:** just speak. Elvo answers soon after you pause, then listens again. You can talk over it at any time, like on a real call: say "stop" and it goes quiet and listens, or ask something new and it drops the old answer. **Stop talking** and tapping the character do the same. If it interrupts itself, lower the volume or use headphones.
- **Hold to talk:** best in a noisy room. Keep the button pressed while you talk, and let go to send, up to 15 seconds. The space bar works too when the button is selected. After the first use Elvo listens only while it is pressed. Press **Hands-free** to go back.
- **Raise hand:** press it while Elvo talks. Elvo stops, nods and listens to what you say, then the hand goes down. It also goes down after 10 quiet seconds.
- **Background noise:** Elvo only reacts to sounds with the pitch of a voice, so bangs, traffic, water and rustling are ignored. What Whisper doubts is speech is dropped too. A television or other people talking nearby are voices, so they can still be heard: turn them down, sit close to the microphone, or press **Mute**. If soft voices are missed, lower `VOICE` in `web/app.js`; if noise gets through, raise it.
- **Typing:** press **Type**. This also works without a microphone.
- **Language:** detected from your voice by `whisper-large-v3-turbo` on Groq, for each thing you say. The page shows which one it heard. Short words can be mistaken for a similar language. The greeting uses the browser's language if it is Hindi or Gujarati, otherwise English.
- **View:** the call shows the full body. Press **Close up** for a nearer view, and **Full body** to go back.
- **Face:** the reply also chooses the mood: happy, excited, caring or surprised. Elvo smiles after talking and now and then while listening, and laughs after a joke, but not when the talk is about something sad.
- **Browser:** any current browser with a microphone. A phone needs an `https` address for the microphone, so for now use it on the computer that runs the server.
- **Replies:** one model writes them and a second request checks them. If the check says no, the character says a fixed, safe line. If the check fails, nothing is shown. The rules are at the top of `brain.py`.
- **Quality:** English and Hindi are the strongest. Gujarati and smaller languages are weaker, so have a speaker review them.
- **Order:** Groq first, then Gemini, then OpenRouter. The next one is used when a service is down, out of limits or has a wrong key. The failed one is tried again after a short rest. A service without a key is skipped. To change the order or models, edit `SERVICES` in `brain.py`.

| Service | Setting in `.env` | Writes | Checks |
| --- | --- | --- | --- |
| Groq | `GROQ_API_KEY` | `openai/gpt-oss-120b` | `openai/gpt-oss-20b` |
| Gemini | `GEMINI_API_KEY` | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` |
| OpenRouter | `OPENROUTER_API_KEY` | `openai/gpt-oss-120b` | `openai/gpt-oss-20b` |

- **Limits:** Groq's [published base limits](https://console.groq.com/docs/rate-limits) on 23 December 2026 were 10 requests a minute and 100 a day for each model. A spoken turn uses one request to each of three models. Listening has no backup service, but typing still works.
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

The voice speaks the language of the text. Hindi and Gujarati are recognised by their script, and ElevenLabs works out the others itself. It lists 70+ languages for this model.

The server uses `eleven_v3_conversational`. A live test on 23 December 2026 returned sound and letter timing in English, Hindi and Gujarati. If the model is ever refused or gives no timing, the server switches to `eleven_flash_v2_5` until the next restart and says so in the terminal. **That backup has no Gujarati**, so the page then shows a message for Gujarati text and spends no credits on it.

## Credits

The voice starts playing while the rest is still being made. An interrupted line is still charged in full.

Each line can have up to 300 characters. Speech is never saved, so every line uses credits, even a repeated one. Pressing **Stop** does not refund a line.

## What the character can do

| Part | Choices |
| --- | --- |
| Moves | Resting, listening, thinking, talking |
| Gestures | Wave, nod, shake the head, open arms, offer either hand, shrug, lean in, cheer, idea, two small hand beats, giggle, wink, look around |
| Moods | Happy, excited, caring, surprised |
| Mouth | 11 shapes, matched to the voice |
| Always on | Blinking, breathing and eyes that look around |

While Elvo talks, each sentence gets a gesture that fits its words, such as an offered hand for a question or a shrug for "I don't know". The hand goes up only to wave, when a call connects or when Elvo says goodbye. The words and gestures are in `MEANINGS` in `web/character.js`. Each gesture is one smooth movement that starts and ends at rest, and the next one begins only after a short pause. A gesture button pressed while Elvo is still moving does nothing, except Wave, which waits for its turn. Fingers do not move on their own, because each hand is one picture.

If the device is set to reduce motion, the character stands still and only its face changes.

## Files

| File | Job |
| --- | --- |
| `server.py` | Small Python web server |
| `voice.py` | Settings, language, ElevenLabs, mouth timing and demo mode |
| `brain.py` | Chat replies, the order of AI services, safety rules and the reply check |
| `ears.py` | Turns speech into text and detects the language |
| `.env.example` | Example settings, to copy to `.env` |
| `web/character.riv` | The character as a Rive file: picture, bones, moves, moods and mouth shapes |
| `web/character.js` | Loads the Rive file and sets its inputs |
| `web/index.html`, `web/app.js` | The page, the live call, its buttons and playing the speech |
| `web/intro.js`, `web/intro.css` | The short story when the page opens |
| `web/rive/` | Rive's web player, version 2.61.0 (MIT licence) |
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
```

Use `py` on Windows or `python3` on Mac and Linux. ElevenLabs and the AI services are faked in the tests, so they cost nothing.
