"""Turns the child's recorded speech into text, and detects the language from the sound: ElevenLabs Scribe or Inworld, else Whisper on Groq."""

import base64
import io
import json
import re
import threading
import time
import uuid
import wave
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request

from brain import SERVICES, explain, scripts
from live import Live
from speakers import problem
from voice import MAX_LETTERS, VoiceError, language_of, open_url
from voice import explain as explain_elevenlabs

GROQ = next(service for service in SERVICES if service.name == "Groq")
API = "https://api.groq.com/openai/v1/audio/transcriptions"
MODEL = "whisper-large-v3-turbo"  # only the backup: in our test it often took short Hindi and Gujarati for other languages
SCRIBE_API = "https://api.elevenlabs.io/v1/speech-to-text"
SCRIBE = "scribe_v2"
INWORLD_API = "https://api.inworld.ai/stt/v1/transcribe"
INWORLD = "inworld/inworld-stt-1.5"
NAMES = {"en": "English", "fr": "French", "ar": "Arabic", "hi": "Hindi", "gu": "Gujarati"}
LANGUAGES = {
    "eng": "English", "hin": "Hindi", "guj": "Gujarati", "mar": "Marathi", "ben": "Bengali", "pan": "Punjabi", "tam": "Tamil", "tel": "Telugu",
    "kan": "Kannada", "mal": "Malayalam", "urd": "Urdu", "ori": "Odia", "asm": "Assamese", "nep": "Nepali", "snd": "Sindhi", "spa": "Spanish",
    "fra": "French", "deu": "German", "ita": "Italian", "por": "Portuguese", "nld": "Dutch", "rus": "Russian", "ukr": "Ukrainian", "pol": "Polish",
    "tur": "Turkish", "ara": "Arabic", "fas": "Persian", "heb": "Hebrew", "ell": "Greek", "ron": "Romanian", "ces": "Czech", "hun": "Hungarian",
    "swe": "Swedish", "dan": "Danish", "nor": "Norwegian", "fin": "Finnish", "jpn": "Japanese", "kor": "Korean", "cmn": "Chinese", "zho": "Chinese",
    "yue": "Cantonese", "vie": "Vietnamese", "tha": "Thai", "ind": "Indonesian", "msa": "Malay", "fil": "Filipino", "swa": "Swahili",
}
# Short Hindi and Gujarati are easily taken for another language. When the first answer is in doubt, both are tried,
# and the one that fits the sound best wins. The scores are average log probabilities: 0 is certain.
TRY = {"hi": ("Hindi", "DEVANAGARI"), "gu": ("Gujarati", "GUJARATI"), "fr": ("French", None), "ar": ("Arabic", "ARABIC")}  # name and script
DEFAULT = ("en", "hi", "gu")  # the languages of the app when APP_LANGUAGES is empty
SURE = -0.15  # a first answer below this is in doubt
SAME = 0.2  # a doubtful answer in the language the child spoke before gets this much extra
MOST_LIVES = 200  # children speaking in the same moment. More are heard the usual way
MOST_SOUND = 2_000_000  # bytes of one child's words
KINDS = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "mp4", "audio/wav": "wav", "audio/mpeg": "mp3"}


def form(fields, name, data, kind):
    """A multipart form with one file. Gives the body and its content type."""
    edge = uuid.uuid4().hex
    parts = [f'--{edge}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items()]
    head = f'--{edge}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: {kind}\r\n\r\n'
    return b"".join([*parts, head.encode(), data, f"\r\n--{edge}--\r\n".encode()]), f"multipart/form-data; boundary={edge}"


# Words Whisper invents for noise and music, learned from video subtitles. Nobody says them to a cartoon.
INVENTED = re.compile(r"thank(s| you)( so much)? for watching|subtitles? (by|made)|amara\.org|(like and|please|don't forget to) subscribe", re.I)
POLITE = re.compile(r"\W*(thank you( very much)?|thanks|you|bye([\s-]bye)?|धन्यवाद|આભાર)\W*", re.I)  # may be real or invented


def is_speech(part):
    """False if Whisper doubts that this part is speech, so it is probably noise."""
    noise, sure, text = part.get("no_speech_prob", 0), part.get("avg_logprob", 0), part["text"]
    if noise >= 0.6 or sure < -1.5 or (noise > 0.3 and sure < -1) or part.get("compression_ratio", 1) > 2.8:
        return False
    return not INVENTED.search(text) and not (POLITE.fullmatch(text) and (noise > 0.25 or sure < -0.7))


class Ears:
    def __init__(self, key="", send=open_url, scribe_key="", clock=time.monotonic, languages=DEFAULT, inworld_key=""):
        """languages: with one, the listening service is told it, which is surest and never asked twice."""
        if not languages or set(languages) - {"en", *TRY}:
            raise ValueError(f"APP_LANGUAGES must be a list of: {', '.join(['en', *TRY])}.")
        self.languages = tuple(languages)
        self.only = languages[0] if len(languages) == 1 else None
        self.tries = {} if self.only else {code: TRY[code] for code in languages if code in TRY}
        self.key, self.send, self.scribe_key, self.clock = key, send, scribe_key, clock
        self.inworld_key = inworld_key  # with it, Inworld listens instead of ElevenLabs
        self.lives, self.lock = {}, threading.Lock()  # what children are saying right now: {id: [Live, last used]}
        self.resting = 0  # when to try the first service again after a failure

    def hear(self, sound, kind, before="", only=None):
        """Gives {"text", "language"}. The text is empty when nobody spoke. before is the language the child spoke last.
        only is the code of the language chosen for the call: then the words are always taken as that language."""
        only = self.only or (only if only in self.languages else None)
        if kind not in KINDS or not sound:
            raise VoiceError("The recording could not be read. Type instead.", 400)
        if not (self.key or self.scribe_key or self.inworld_key):
            raise VoiceError("I cannot hear yet. Add your ElevenLabs, Inworld or Groq key, or type instead.", 400)
        if (self.inworld_key or self.scribe_key) and (not self.key or self.clock() >= self.resting):
            try:
                if self.inworld_key:
                    return self._certain(self._inworld(sound, kind, before, only), sound, kind, only)
                return self._scribe(sound, kind, before, only)
            except VoiceError as error:
                if not self.key:
                    raise
                self.resting = self.clock() + 60
                print(f"{'Inworld' if self.inworld_key else 'ElevenLabs'} could not listen, so Groq does: {error}")
        return self._whisper(sound, kind, only)

    # ---- while the child still speaks

    def live(self, name, part, sound, rate, before="", only=None, end=""):
        """One piece of what a child is saying: 16-bit samples. name is a random id from the page, and part counts from 0.
        end is "" until the last piece, which gives the same as hear(), or "drop" when the words are not wanted."""
        only = self.only or (only if only in self.languages else None)
        now = self.clock()
        with self.lock:
            for old in [key for key, (_, used) in self.lives.items() if now - used > 30]:
                self.lives.pop(old)[0].cancel()
            if part == 0 and not end == "drop" and name not in self.lives:
                if not self.inworld_key or len(self.lives) >= MOST_LIVES or not 8000 <= rate <= 48000:
                    raise VoiceError("Live listening is not possible now.", 409)
                self.lives[name] = [Live(self.inworld_key, INWORLD, rate, self._hint(before, only)), now]
            if name not in self.lives:
                raise VoiceError("Live listening is not possible now.", 409)
            talk = self.lives[name][0]
            self.lives[name][1] = now
            if end:
                del self.lives[name]
        if end == "drop" or len(talk.sound) + len(sound) > MOST_SOUND:
            with self.lock:
                self.lives.pop(name, None)
            talk.cancel()
            return {}
        talk.add(sound)
        if not end:
            return {}
        heard = self._understood(talk.finish(), before, only)
        whole = io.BytesIO()
        with wave.open(whole, "wb") as file:
            file.setnchannels(1); file.setsampwidth(2); file.setframerate(rate)
            file.writeframes(talk.sound)
        return self._certain(heard, whole.getvalue(), "audio/wav", only)

    # ---- Inworld

    def _certain(self, heard, sound, kind, only):
        """Inworld takes a language only as a hint, so it sometimes writes English as French words. When its words are not in
        the language of the call, Whisper is asked, which can be told the language."""
        if only and heard["text"]:
            if self.key and language_of(heard["text"], only) != only:
                try:
                    heard = self._whisper(sound, kind, only)
                except VoiceError as error:
                    print(f"Groq could not check the language: {error}")
            heard["language"] = NAMES[only] if heard["text"] else ""
        return heard

    def _inworld(self, sound, kind, before, only=None):
        config = {"modelId": INWORLD, "audioEncoding": "AUTO_DETECT", "numberOfChannels": 1}
        if kind == "audio/wav" and len(sound) > 44:
            config |= {"audioEncoding": "LINEAR16", "sampleRateHertz": int.from_bytes(sound[24:28], "little")}
        if hint := self._hint(before, only):
            config["language"] = hint
        body = json.dumps({"transcribeConfig": config, "audioData": {"content": base64.b64encode(sound).decode()}}).encode()
        try:
            with self.send(Request(INWORLD_API, body, {"Content-Type": "application/json", "Authorization": f"Basic {self.inworld_key}"}), timeout=20) as reply:
                text = " ".join(json.load(reply)["transcription"]["transcript"].split())[:MAX_LETTERS]
        except HTTPError as error:
            if error.code == 400:
                error.close()
                return {"text": "", "language": ""}  # too short or not a sound
            raise VoiceError(*problem("Inworld", error)) from None
        except Exception as error:  # every problem becomes a clear message, without what the service said
            raise VoiceError(*problem("Inworld", error)) from None
        return self._understood(text, before, only)

    def _hint(self, before, only):
        # After Arabic, the hint keeps unclear Arabic from being written in Latin letters. In our test it did not harm
        # English or French, but their hints made Arabic worse, so those are not sent.
        return only or ("ar" if before == "Arabic" and "ar" in self.tries else None)

    def _understood(self, text, before, only):
        text = " ".join(text.split())[:MAX_LETTERS]
        if not any(c.isalnum() for c in text) or INVENTED.search(text):
            return {"text": "", "language": ""}
        # Inworld does not tell the language, so it is seen from the words. Words that could be either
        # count as the language the child spoke before.
        language = NAMES[only or language_of(text, "fr" if before == "French" else "en")]
        if not only and "ar" in self.tries and scripts(text) == {"ARABIC"}:
            language = "Arabic"  # sometimes it writes Arabic with Persian letters
        return {"text": text, "language": language}

    # ---- ElevenLabs Scribe

    def _scribe(self, sound, kind, before, only=None):
        first = self._ask_scribe(sound, kind, only)
        text, language, score, share = first
        if text and self.tries and not only and (score < SURE or share < 0.9 and language != "English"):
            with ThreadPoolExecutor(len(self.tries)) as pool:
                others = list(pool.map(lambda code: self._try(sound, kind, code), self.tries))
            # An answer in another script than the one asked for did not fit. English words in it are normal.
            choices = [first] + [(other[0], name, *other[2:]) for (name, script), other in zip(self.tries.values(), others) if other and other[0] and scripts(other[0]) == ({script} if script else set())]
            text, language, *_ = max(choices, key=lambda choice: choice[2] + (SAME if choice[1] == before else 0))
        if INVENTED.search(text):
            text = ""
        return {"text": text[:MAX_LETTERS], "language": language if text else ""}

    def _try(self, sound, kind, code):
        try:
            return self._ask_scribe(sound, kind, code)
        except VoiceError:
            return None  # the first answer is still there

    def _ask_scribe(self, sound, kind, code=None):
        """Gives the text, the language, how well the words fit the sound, and how sure the language is."""
        fields = {"model_id": SCRIBE, "tag_audio_events": "false"} | ({"language_code": code} if code else {})
        body, content_type = form(fields, f"speech.{KINDS[kind]}", sound, kind)
        try:
            with self.send(Request(SCRIBE_API, body, {"Content-Type": content_type, "xi-api-key": self.scribe_key}), timeout=20) as reply:
                heard = json.load(reply)
            scores = [word.get("logprob", 0) for word in heard.get("words") or [] if word.get("type") == "word"]
            return (" ".join(heard["text"].split()), LANGUAGES.get(heard.get("language_code"), ""),
                    sum(scores) / len(scores) if scores else 0, heard.get("language_probability") or 0)
        except HTTPError as error:
            with error:
                if error.code in (400, 422):
                    return "", "", 0, 0  # too short or not a sound
                try:
                    detail = json.load(error)
                except (OSError, ValueError):
                    detail = None
            raise explain_elevenlabs(error.code, detail) from None
        except TimeoutError:
            raise VoiceError("ElevenLabs took too long to listen. Try again.") from None
        except OSError:
            raise VoiceError("Cannot reach ElevenLabs. Check your internet connection.") from None
        except Exception:
            raise VoiceError("ElevenLabs sent an answer this app cannot read. Try again.") from None

    # ---- Whisper on Groq

    def _whisper(self, sound, kind, only=None):
        body, content_type = form({"model": MODEL, "response_format": "verbose_json", "temperature": "0"} | ({"language": only} if only else {}), f"speech.{KINDS[kind]}", sound, kind)
        try:
            request = Request(API, body, {
                "Content-Type": content_type, "Authorization": f"Bearer {self.key}", "User-Agent": "cartoon-chat/1.0",
            })
            with self.send(request, timeout=20) as reply:
                heard = json.load(reply)
            # Whisper invents words such as "Thank you" for noise, so drop the parts it doubts are speech.
            parts = heard.get("segments") or []
            spoken = [p["text"] for p in parts if is_speech(p)] if parts else [heard["text"]]
            text = " ".join("".join(spoken).split())[:MAX_LETTERS]
            return {"text": text, "language": str(heard.get("language") or "").title()}
        except HTTPError as error:
            with error:
                if error.code == 400:
                    return {"text": "", "language": ""}  # too short or not a sound
                raise explain(GROQ, error) from None
        except TimeoutError:
            raise VoiceError("Groq took too long to listen. Try again.") from None
        except OSError:
            raise VoiceError("Cannot reach Groq. Check your internet connection.") from None
        except Exception:
            raise VoiceError("Groq sent an answer this app cannot read. Try again.") from None
