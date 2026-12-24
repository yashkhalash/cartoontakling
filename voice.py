"""The character's voice: ElevenLabs speech with mouth shapes, or a silent demo when there is no key."""

import base64
import hashlib
import io
import json
import os
import queue
import re
import threading
import unicodedata
import wave
from http.client import HTTPSConnection
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, getproxies, urlopen

ROOT = Path(__file__).resolve().parent
API = "https://api.elevenlabs.io/v1/text-to-speech/"
MODEL = "eleven_v3_conversational"
BACKUP_MODEL = "eleven_flash_v2_5"  # used when MODEL is refused or gives no letter timing
DEFAULT_VOICE = "g7LVvkPWALzPxOQbF6OE"  # "Jade - Upbeat and Natural", an ElevenLabs voice for paid plans
MAX_LETTERS = 300
FIXED = ROOT / "fixed_lines"  # the sound of the lines that never change
MAX_KEPT = 100  # fixed lines kept, about 0.3 MB each
SOUND = "pcm_24000"  # raw sound, so each piece can be played as soon as it arrives


class VoiceError(Exception):
    """A problem with a message that is safe and clear enough to show on the page."""

    def __init__(self, message, status=502):
        super().__init__(message)
        self.status = status


class ModelRefused(Exception):
    """This model cannot be used here, so the backup model should be tried."""


# ---- settings

def read_env(path):
    values = {}
    if path.is_file():
        for line in path.read_text("utf-8-sig").splitlines():
            name, equals, value = line.partition("=")
            if equals and not name.lstrip().startswith("#"):
                values[name.strip()] = value.strip().strip("\"'")
    return values


# ---- internet

def fastest_connection(host, connect):
    """Opening a secure connection sometimes gets stuck for seconds. So if one is not open after 0.4 seconds,
    another is started beside it, up to four, and the first one that opens is used."""
    results, lock, chosen = queue.Queue(), threading.Lock(), threading.Event()

    def attempt():
        connection = connect(host, timeout=8)
        try:
            connection.connect()
        except OSError as error:
            connection.close()
            return results.put((None, error))
        with lock:
            if chosen.is_set():
                return connection.close()
            chosen.set()
        results.put((connection, None))

    failed = 0
    for started in range(1, 5):
        threading.Thread(target=attempt, daemon=True).start()
        while failed < started:
            try:
                connection, error = results.get(timeout=0.4 if started < 4 else 8)
            except queue.Empty:
                if started == 4:
                    chosen.set()
                    raise TimeoutError from None
                break
            if connection:
                return connection
            failed += 1
    raise error


def open_url(request, timeout, connect=HTTPSConnection):
    """Like urlopen, but connects faster. The request itself is sent only once, so nothing is charged twice."""
    if "https" in getproxies():
        return urlopen(request, timeout=timeout)
    connection = fastest_connection(request.host, connect)
    connection.sock.settimeout(timeout)
    connection.request("POST", request.selector, request.data, dict(request.header_items()) | {"Connection": "close"})
    reply = connection.getresponse()
    if reply.status >= 400:
        raise HTTPError(request.full_url, reply.status, reply.reason, reply.headers, reply)
    return reply


# ---- language

def detect_language(text):
    """"hi" or "gu" from the script. None for other text: ElevenLabs then detects the language itself."""
    letters = [c for c in text if c.isalpha()]
    hindi = sum("\u0900" <= c <= "\u097f" for c in letters)
    gujarati = sum("\u0a80" <= c <= "\u0aff" for c in letters)
    if max(hindi, gujarati) * 2 < len(letters) or not letters:
        return None
    return "gu" if gujarati > hindi else "hi"


# ---- letters to mouth shapes

LATIN = {letter: shape for letters, shape in {
    "bmp": "closed", "a": "aa", "h": "ah", "eiy": "ee", "o": "oh", "uw": "oo", "fv": "fv",
    "ltdn": "ll", "szcjx": "ss", "r": "rr", "kgq": "kk",
}.items() for letter in letters}
PAIRS = {
    "th": "ll", "sh": "ss", "ch": "ss", "ph": "fv", "wh": "oo", "ck": "kk", "qu": "kk", "oo": "oo",
    "ee": "ee", "ea": "ee", "ai": "ee", "ay": "ee", "ou": "oh", "ow": "oh", "oa": "oh", "au": "oh",
}
# Gujarati letters sit exactly 0x180 after the matching Devanagari ones, so one table does both.
INDIC = {letter: shape for letters, shape in {
    "अआा": "aa", "इईएऐऍिीेैॅ": "ee", "उऊुू": "oo", "ओऔऑोौॉ": "oh", "ऋृ": "rr",
    "पफबभम": "closed", "व": "fv", "तथदधनटठडढणलळ": "ll", "सशषचछजझञ": "ss", "र": "rr", "कखगघङ": "kk", "ह": "ah", "य": "ee",
}.items() for letter in letters}
CONSONANTS = set("कखगघङचछजझञटठडढणतथदधनपफबभमयरलळवशषसह")
VOWEL_SIGNS = set("ािीुूृॄॅेैॉोौ्")
NUKTA = "़"


def to_devanagari(letter):
    return chr(ord(letter) - 0x180) if "\u0a80" <= letter <= "\u0aff" else letter


def mouth_shapes(timing):
    """Turn ElevenLabs letter timing into [[start second, shape], ...], ending closed."""
    letters = [unicodedata.normalize("NFD", to_devanagari(c[:1]).lower())[:1] for c in timing["characters"]]  # é becomes e
    starts, ends = timing["character_start_times_seconds"], timing["character_end_times_seconds"]
    count = min(len(letters), len(starts), len(ends))
    letters = letters[:count]
    text = "".join(c or " " for c in letters)
    silent = {i for tag in re.finditer(r"\[[^\]]*\]", text) for i in range(*tag.span())}  # v3 tags such as [giggles]
    is_letter = lambda i: 0 <= i < count and (letters[i].isalpha() or unicodedata.category(letters[i] or " ")[0] == "M")

    parts = []  # start, end, shape
    i = 0
    while i < count:
        letter, start, end = letters[i], starts[i], ends[i]
        pair = text[i:i + 2]
        if i in silent:
            parts.append((start, end, "closed"))
        elif pair in PAIRS:
            parts.append((start, ends[i + 1], PAIRS[pair]))
            i += 1
        elif letter == "e" and not is_letter(i + 1) and is_letter(i - 1) and is_letter(i - 2):
            pass  # the silent e in "smile": hold the shape before it
        elif letter in LATIN:
            parts.append((start, end, LATIN[letter]))
        elif letter in CONSONANTS:
            if i + 1 < count and letters[i + 1] == NUKTA:
                i += 1
                end = ends[i]
            # A Hindi or Gujarati consonant carries an "a" sound, except before a vowel sign or at the end of a word.
            following = letters[i + 1] if i + 1 < count else ""
            alone = not is_letter(i - 1) and not is_letter(i + 1)
            if following not in VOWEL_SIGNS and (is_letter(i + 1) or alone):
                middle = (start + end) / 2
                parts += [(start, middle, INDIC[letter]), (middle, end, "aa")]
            else:
                parts.append((start, end, INDIC[letter]))
        elif letter in INDIC:
            parts.append((start, end, INDIC[letter]))
        elif letter.isalnum():
            parts.append((start, end, "ah"))  # digits, and scripts without a table
        elif not is_letter(i) and end - start >= 0.12:
            parts.append((start, end, "closed"))  # a real pause, not just the gap between two words
        i += 1

    shapes = []
    for start, end, shape in parts:
        too_short = end - start < 0.03 and shape != "closed"
        if end > start and not too_short and (not shapes or shapes[-1][1] != shape):
            shapes.append([round(start, 3), shape])
    if count:
        shapes.append([round(ends[count - 1], 3), "closed"])
    return shapes


# ---- demo mode

def demo_speech(text):
    """A silent sound and made-up letter timing, so the mouth can be seen without a key."""
    step = 0.08
    rate = 8000
    sound = io.BytesIO()
    with wave.open(sound, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(bytes(2 * int(rate * (len(text) * step + 0.2))))
    return {
        "audio_base64": base64.b64encode(sound.getvalue()).decode(),
        "alignment": {
            "characters": list(text),
            "character_start_times_seconds": [i * step for i in range(len(text))],
            "character_end_times_seconds": [(i + 1) * step for i in range(len(text))],
        },
    }


# ---- ElevenLabs

def explain(status, reply):
    """The error to raise for an ElevenLabs error reply. Their own message is never shown."""
    detail = reply.get("detail") if isinstance(reply, dict) else None
    detail = detail if isinstance(detail, dict) else {}
    code = str(detail.get("code") or detail.get("status") or "")
    about_model = detail.get("param") == "model_id" or "model" in str(detail.get("message")).lower()
    if code in ("unsupported_model", "model_access_denied", "model_not_found") or (status in (400, 422) and about_model):
        return ModelRefused()
    if code in ("insufficient_credits", "quota_exceeded"):
        return VoiceError("Your ElevenLabs account has no credits left. Add credits, then try again.")
    if code in ("paid_plan_required", "subscription_required", "feature_not_available"):
        return VoiceError("This voice needs a paid ElevenLabs plan. On the free plan, design your own voice and put its ID in ELEVENLABS_VOICE_ID.")
    if code in ("insufficient_permissions", "missing_permissions"):
        return VoiceError("Your ElevenLabs key is not allowed to make speech. Turn on Text to Speech for the key.")
    if code in ("voice_not_found", "invalid_voice_id", "voice_access_denied") or status == 404:
        return VoiceError("ElevenLabs cannot find this voice. Check ELEVENLABS_VOICE_ID in .env, then restart.")
    if code in ("system_busy", "service_unavailable", "maintenance") or status >= 500:
        return VoiceError("ElevenLabs is having a problem. Try again in a few minutes.")
    if status == 401:
        return VoiceError("Your ElevenLabs key is wrong. Check ELEVENLABS_API_KEY in .env, then restart.")
    if status == 402:
        return VoiceError("ElevenLabs needs a payment. Check your credits and plan.")
    if status == 429:
        return VoiceError("Too many requests. Wait a few seconds, then try again.", 429)
    return VoiceError(f"ElevenLabs could not say this (error {status}).")


def piece(speech):
    """What the page needs to play this speech. The demo sound is a whole file, without a format."""
    timing = speech.get("normalized_alignment") or speech["alignment"]
    return {"audio": speech["audio_base64"], "format": speech.get("format", "file"), "mouths": mouth_shapes(timing)}


def add_timing(timing, more):
    """The letter timing so far, with the next part added."""
    if not more or not more.get("characters"):
        return timing
    return {name: (timing or {}).get(name, []) + more[name] for name in more}


class Voice:
    def __init__(self, key="", voice_id="", send=open_url, folder=None):
        self.key, self.voice_id = key, voice_id or DEFAULT_VOICE
        self.send = send
        self.model = MODEL
        self.folder = folder  # where fixed lines are saved. None: only in memory
        self.kept = {}  # the fixed lines used since the start

    @classmethod
    def from_env(cls, path=ROOT / ".env"):
        values = read_env(path)
        get = lambda name: os.getenv(name) or values.get(name, "")
        return cls(get("ELEVENLABS_API_KEY"), get("ELEVENLABS_VOICE_ID"), folder=FIXED)

    @property
    def demo(self):
        return not self.key

    def has(self, text):
        """True if this line is kept, so saying it costs nothing."""
        return self._kept(" ".join(text.split())) is not None

    def _file(self, text):
        """The sound file of a fixed line. Another voice or other words give another name."""
        return self.folder / (hashlib.sha256(f"{self.voice_id}\n{text}".encode()).hexdigest()[:20] + ".wav")

    def _kept(self, text):
        """The pieces of a fixed line from memory or its files, or None."""
        if text not in self.kept and self.folder:
            try:
                path = self._file(text)
                mouths = [line.split() for line in path.with_suffix(".txt").read_text("utf-8").splitlines()]
                with wave.open(io.BytesIO(path.read_bytes())) as file:
                    sound = file.readframes(file.getnframes())
                self.kept[text] = [{"audio": base64.b64encode(sound).decode(), "format": SOUND, "mouths": [[float(at), shape] for at, shape in mouths]}]
            except (OSError, ValueError, EOFError, wave.Error):
                pass  # not saved yet, or damaged: it is bought again
        return self.kept.get(text)

    def _keep(self, text, pieces):
        self.kept[text] = pieces
        if not self.folder:
            return
        sound = io.BytesIO()
        with wave.open(sound, "wb") as file:
            file.setnchannels(1); file.setsampwidth(2); file.setframerate(24000)
            file.writeframes(b"".join(base64.b64decode(part["audio"]) for part in pieces))
        try:
            self.folder.mkdir(exist_ok=True)
            path = self._file(text)
            path.with_suffix(".txt").write_text("".join(f"{at} {shape}\n" for at, shape in pieces[-1]["mouths"]), "utf-8")
            path.write_bytes(sound.getvalue())
        except OSError as error:  # a host may not allow writing: then only the memory is used
            print(f"A fixed line could not be saved: {error}")

    def speak(self, text, keep=False):
        """Gives the speech in pieces, as they arrive: {"audio", "format", "mouths"}. mouths covers all the speech so far.
        keep is for the fixed lines of the page: ElevenLabs makes them once, then they come from their files."""
        text = " ".join(text.split())
        if not any(c.isalnum() for c in text):
            raise VoiceError("Type something for the character to say.", 400)
        if len(text) > MAX_LETTERS:
            raise VoiceError(f"That is too long. Use {MAX_LETTERS} characters or fewer.", 400)
        if self.demo:
            yield piece(demo_speech(text))
        elif keep and (saved := self._kept(text)) is not None:
            yield from saved
        else:
            pieces = []
            for part in map(piece, self._new(text)):
                if keep:
                    pieces.append(part)
                yield part
            if keep and len(self.kept) < MAX_KEPT:  # only a whole line is kept
                self._keep(text, pieces)

    def _new(self, text):
        language = detect_language(text)
        if self.model == MODEL:
            try:
                yield from self._ask(MODEL, text, language)
                return
            except ModelRefused:
                self.model = BACKUP_MODEL
                print(f"{MODEL} was refused or gave no letter timing. Using {BACKUP_MODEL}, which has no Gujarati.")
        if any("\u0a80" <= c <= "\u0aff" for c in text):  # no credits spent on words it cannot say
            raise VoiceError("Gujarati is not available with the backup voice model. Try Hindi or English.", 400)
        try:
            yield from self._ask(BACKUP_MODEL, text, language)
        except ModelRefused:
            raise VoiceError("Your ElevenLabs account cannot use the voice models this app needs.") from None

    def _ask(self, model, text, language):
        body = {"text": text, "model_id": model}
        if language:
            body["language_code"] = language
        try:
            request = Request(
                API + quote(self.voice_id, safe="") + f"/stream/with-timestamps?output_format={SOUND}",
                json.dumps(body).encode(), {"Content-Type": "application/json", "xi-api-key": self.key},
            )
            sound, any_sound, plain, spoken = b"", False, None, None
            with self.send(request, timeout=30) as reply:
                for line in reply:
                    if not line.strip():
                        continue
                    part = json.loads(line)
                    sound += base64.b64decode(part.get("audio_base64") or "")
                    any_sound = any_sound or bool(sound)
                    plain = add_timing(plain, part.get("alignment"))
                    spoken = add_timing(spoken, part.get("normalized_alignment"))
                    ready = len(sound) // 2 * 2  # whole samples only
                    if ready and (plain or spoken):  # sound waits for the timing of its letters
                        yield {"audio_base64": base64.b64encode(sound[:ready]).decode(), "format": SOUND, "alignment": plain, "normalized_alignment": spoken}
                        sound = sound[ready:]
        except HTTPError as error:
            with error:
                try:
                    reply = json.load(error)
                except (OSError, ValueError):
                    reply = None
            raise explain(error.code, reply) from None
        except TimeoutError:
            raise VoiceError("ElevenLabs took too long to answer. Try again.") from None
        except OSError:
            raise VoiceError("Cannot reach ElevenLabs. Check your internet connection.") from None
        except Exception:  # a cut-off or unreadable reply, or a key with characters that cannot be sent
            raise VoiceError("ElevenLabs sent an answer this app cannot read. Check the key in .env, then try again.") from None
        if not any_sound:
            raise VoiceError("ElevenLabs sent no sound. Try again.")
        if not (plain or spoken):
            raise ModelRefused
