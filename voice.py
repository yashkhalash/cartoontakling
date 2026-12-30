"""The character's voice: speech with mouth shapes from the service in VOICE_SERVICE, or a silent demo when there is no key."""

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

from speakers import ASK, SPEAKERS, problem

ROOT = Path(__file__).resolve().parent
API = "https://api.elevenlabs.io/v1/text-to-speech/"
MODEL = "eleven_v3_conversational"
BACKUP_MODEL = "eleven_flash_v2_5"  # used when MODEL is refused or gives no letter timing
DEFAULT_VOICE = "g7LVvkPWALzPxOQbF6OE"  # "Jade - Upbeat and Natural", an ElevenLabs voice for paid plans
MAX_LETTERS = 300
FIXED = ROOT / "fixed_lines"  # the sound of the lines that never change
MAX_KEPT = 400  # fixed lines kept, about 0.3 MB each
SOUND = "pcm_24000"  # raw sound, so each piece can be played as soon as it arrives


# Words that come back often: praise, short lessons and safety lines, for each language. They are recorded once and then cost nothing.
PHRASES = json.loads((ROOT / "phrases.json").read_text("utf-8"))
LINES = json.loads((ROOT / "web/lines.json").read_text("utf-8"))  # greetings, invitations and waiting lines, said by the page itself
LESSONS = json.loads((ROOT / "web/lessons.json").read_text("utf-8"))["lessons"]  # explanations that are the same for every child
RECORDED = {" ".join(line.split()): language for group in [
    *PHRASES.values(), *LINES.values(),
    *({language: [step["say"] for step in steps] for language, steps in lesson["steps"].items()} for lesson in LESSONS),
    *({language: [line] for language, line in exercise.get("say", {}).items()} for lesson in LESSONS for exercise in lesson.get("exercises", [])),
] for language, lines in group.items() for line in lines}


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

# Common words of children's talk. Words that are written the same in both languages (chat, orange, six, table) are in neither list.
FRENCH = set("""je tu il elle ils elles nous vous le la les un une des du de et est es suis sont sommes que qui quoi pourquoi comment quel quelle
    quand combien bon bonne bien bonjour bonsoir salut coucou merci oui non avec sans pour dans sur sous chez mon ma mes ton ta tes sa ses notre votre
    leur toi moi lui eux bravo ne pas si ou en au aux ce cette ces ici mais donc car jamais toujours encore beaucoup peu trop plus moins tout tous toute
    toutes aussi ai avons avez ont avait vais va vas allons allez vont fais fait faire peux peut veux veut vouloir sais sait aime aimes aimer
    mange manges manger boit boire joue joues jouer dors dort dormir vois voir regarde parle parler dit dis dire lis lire compte compter raconte
    deux trois quatre cinq sept huit neuf dix onze douze vingt rouge rouges bleu bleue bleus vert verte verts jaune jaunes noir noire blanc blanche
    petit petite petits petites grand grande grands grandes gros grosse beau belle joli jolie gentil content contente triste chien chiens chats lapin
    lapins oiseau oiseaux poisson poissons cheval vache souris ours pomme pommes banane fraise pain lait eau maman papa soeur ami amie amis maison jardin
    jouet jouets livre livres soleil lune fleur fleurs arbre mer jour nuit matin soir demain hier histoire chanson couleur couleurs travail""".split())
ENGLISH = set("""i you he she it we they the an and is are am was were be been this that these those what who why how when where which my your his her
    our their its me him them us to of in at for with from by not no yes do does did don can could will would want have has had like likes love go goes
    going went see look tell say said know think play plays eat eats sleep read make let get give please thank thanks hello hi hey okay good bad big
    small little one two three four five seven eight nine ten red blue green yellow black white dog dogs cat cats rabbit bird birds fish horse cow bear
    apple apples water milk bread mom mum dad mommy daddy sister brother friend friends house home school book toy sun moon tree sky day night today
    tomorrow story song color colour happy sad funny very there here because but so just some all more about""".split())


def language_of(text, unsure="en"):
    """The language as "en", "fr", "ar", "hi" or "gu". French and English are told apart by their common words, and French also by its accents.
    unsure is the answer when neither has more, as in "Chat" or "Orange"."""
    if text in RECORDED:
        return RECORDED[text]
    text = text.lower().replace("’", "'")
    text, short = re.subn(r"\b(?:[cdjlmnst]|qu)'(?=\w)", " ", text)  # c'est, j'aime
    words = re.findall(r"[^\W\d_]+", text)
    french = short + sum(word in FRENCH or bool(set(word) & set("éèêàçùœ")) for word in words)
    english = sum(word in ENGLISH for word in words)
    return detect_language(text) or ("fr" if french > english else "en" if english > french else unsure)


def detect_language(text):
    """"hi", "gu" or "ar" from the script. None for other text: ElevenLabs then detects the language itself."""
    letters = [c for c in text if c.isalpha()]
    hindi = sum("\u0900" <= c <= "\u097f" for c in letters)
    gujarati = sum("\u0a80" <= c <= "\u0aff" for c in letters)
    arabic = sum("\u0600" <= c <= "\u06ff" for c in letters)
    if arabic * 2 >= len(letters) > 0 and not set(text) & set("پچژگکیٹڈڑےں"):  # those are Persian or Urdu
        return "ar"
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
# Arabic letters without their hamza, and the short vowel signs.
LATIN |= {letter: shape for letters, shape in {
    "اىع\u064e\u064b": "aa", "هحةء": "ah", "يی\u0650\u064d": "ee", "و\u064f\u064c": "oo", "بم": "closed", "ف": "fv",
    "تطدضنلثذظ": "ll", "سصشزج": "ss", "ر": "rr", "كقغخ": "kk",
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
    mouths = speech.get("mouths")
    if mouths is None:
        mouths = mouth_shapes(speech.get("normalized_alignment") or speech["alignment"])
    return {"audio": speech["audio_base64"], "format": speech.get("format", "file"), "mouths": mouths}


def rate_of(part):
    return int(part["format"].partition("_")[2])


def seconds(pieces):
    """How long these pieces of raw sound last."""
    return sum(len(base64.b64decode(part["audio"])) / 2 / rate_of(part) for part in pieces)


def split_recorded(text):
    """The text in parts: [(words, True if they are a recorded phrase), ...]."""
    if text in RECORDED:
        return [(text, True)]
    parts = []
    for sentence in re.findall(r".+?(?:[.!?؟।]+(?=\s|$)|$)", text):
        sentence = sentence.strip()
        if not sentence:
            continue
        # A phrase may have two sentences, so the one before is tried with it.
        if parts and not parts[-1][1] and (joined := f"{parts[-1][0]} {sentence}") in RECORDED:
            parts[-1] = (joined, True)
        elif sentence in RECORDED or not parts or parts[-1][1]:
            parts.append((sentence, sentence in RECORDED))
        else:
            parts[-1] = (f"{parts[-1][0]} {sentence}", False)
    return parts

def add_timing(timing, more):
    """The letter timing so far, with the next part added."""
    if not more or not more.get("characters"):
        return timing
    return {name: (timing or {}).get(name, []) + more[name] for name in more}


class Voice:
    def __init__(self, key="", voice_id="", send=open_url, folder=None, service="elevenlabs", keys=None):
        self.key, self.voice_id = key, voice_id or DEFAULT_VOICE
        self.send = send
        self.service, self.speaker = service, SPEAKERS[service]
        self.keys = keys or {}  # the settings of the other services
        self.model = self.speaker.model
        self.folder = folder  # where fixed lines are saved. None: only in memory
        self.kept = {}  # the fixed lines used since the start
        self.lock, self.letters = threading.Lock(), {"bought": 0, "recorded": 0}  # characters spoken since the start

    @classmethod
    def from_env(cls, path=ROOT / ".env", service=None):
        values = read_env(path)
        get = lambda name: os.getenv(name) or values.get(name, "")
        eleven = get("ELEVEN_VOICE").strip().lower()
        if eleven not in ("true", "false", ""):
            raise ValueError("ELEVEN_VOICE must be true or false.")
        inworld = {"flash": "inworld-flash", "": "inworld-flash", "tts-2": "inworld"}.get(get("INWORLD_MODEL").strip().lower())
        if not inworld:
            raise ValueError("INWORLD_MODEL must be flash or tts-2.")
        # ELEVEN_VOICE is the simple switch, and INWORLD_MODEL chooses between the two of Inworld. VOICE_SERVICE, with all the services, counts only when it is empty.
        service = service or {"true": "elevenlabs", "false": inworld}.get(eleven) or get("VOICE_SERVICE").lower() or "elevenlabs"
        if service not in SPEAKERS:
            raise ValueError(f"VOICE_SERVICE must be one of: {', '.join(SPEAKERS)}.")
        if service.startswith("polly") and bool(get("AWS_ACCESS_KEY_ID")) != bool(get("AWS_SECRET_ACCESS_KEY")):
            raise ValueError("Amazon needs both AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY.")
        keys = {name: get(name) for name in ("INWORLD_API_KEY", "INWORLD_VOICE", "GOOGLE_TTS_KEY", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_REGION")}
        return cls(get(SPEAKERS[service].setting), get("ELEVENLABS_VOICE_ID"), folder=FIXED, service=service, keys=keys)

    @property
    def demo(self):
        return not self.key

    def count(self, kind, text):
        with self.lock:
            self.letters[kind] += len(text)

    def has(self, text):
        """True if this line is kept, so saying it costs nothing."""
        return self._kept(" ".join(text.split())) is not None

    def _file(self, text):
        """The sound file of a fixed line. Another voice or other words give another name."""
        voice = self.voice_id if self.speaker.company == "ElevenLabs" else self.keys.get("INWORLD_VOICE", "")
        if self.service != "elevenlabs":  # each service has its own recordings
            voice = f"{self.service}\n{voice}"
        return self.folder / (hashlib.sha256(f"{voice}\n{text}".encode()).hexdigest()[:20] + ".wav")

    def _kept(self, text):
        """The pieces of a fixed line from memory or its files, or None."""
        if text not in self.kept and self.folder:
            try:
                path = self._file(text)
                mouths = [line.split() for line in path.with_suffix(".txt").read_text("utf-8").splitlines()]
                with wave.open(io.BytesIO(path.read_bytes())) as file:
                    sound, rate = file.readframes(file.getnframes()), file.getframerate()
                self.kept[text] = [{"audio": base64.b64encode(sound).decode(), "format": f"pcm_{rate}", "mouths": [[float(at), shape] for at, shape in mouths]}]
            except (OSError, ValueError, EOFError, wave.Error):
                pass  # not saved yet, or damaged: it is bought again
        return self.kept.get(text)

    def _keep(self, text, pieces):
        self.kept[text] = pieces
        if not self.folder:
            return
        sound = io.BytesIO()
        with wave.open(sound, "wb") as file:
            file.setnchannels(1); file.setsampwidth(2); file.setframerate(rate_of(pieces[0]))
            file.writeframes(b"".join(base64.b64decode(part["audio"]) for part in pieces))
        try:
            self.folder.mkdir(exist_ok=True)
            path = self._file(text)
            path.with_suffix(".txt").write_text("".join(f"{at} {shape}\n" for at, shape in pieces[-1]["mouths"]), "utf-8")
            path.write_bytes(sound.getvalue())
        except OSError as error:  # a host may not allow writing: then only the memory is used
            print(f"A fixed line could not be saved: {error}")

    def speak(self, text, keep=False, mood="happy"):
        """Gives the speech in pieces, as they arrive: {"audio", "format", "mouths"}. mouths covers all the speech so far.
        keep is for the fixed lines of the page: they are made once, then they come from their files.
        Recorded phrases inside a reply come from their files too, so only the personal words are bought."""
        text = " ".join(text.split())
        if not any(c.isalnum() for c in text):
            raise VoiceError("Type something for the character to say.", 400)
        if len(text) > MAX_LETTERS:
            raise VoiceError(f"That is too long. Use {MAX_LETTERS} characters or fewer.", 400)
        if self.demo:
            yield piece(demo_speech(text))
            return
        parts = [(text, True)] if keep else split_recorded(text)
        language = language_of(text)  # of the whole text, because a part may be too short to tell
        begin, before = 0, []  # when this part starts, and the mouth shapes before it
        for words, recorded in parts:
            pieces = []
            for part in self._part(words, recorded, mood, language):
                pieces.append(part)
                yield {**part, "mouths": before + [[round(at + begin, 3), shape] for at, shape in part["mouths"]]} if begin else part
            if len(parts) > 1 and pieces:
                before = before + [[round(at + begin, 3), shape] for at, shape in pieces[-1]["mouths"]]
                begin += seconds(pieces)

    def _part(self, text, keep, mood, language):
        if keep and (saved := self._kept(text)) is not None:
            self.count("recorded", text)
            yield from saved
            return
        pieces = []
        self.count("bought", text)
        for part in map(piece, self._new(text, "happy" if keep else mood, language)):
            if keep:
                pieces.append(part)
            yield part
        if keep and pieces and len(self.kept) < MAX_KEPT:  # only a whole line is kept
            self._keep(text, pieces)

    def _new(self, text, mood, spoken):
        if self.speaker.company != "ElevenLabs":
            yield from self._other(text, mood, spoken)
            return
        language = detect_language(text)
        if self.model != BACKUP_MODEL:
            try:
                yield from self._ask(self.model, text, language)
                return
            except ModelRefused:
                refused, self.model = self.model, BACKUP_MODEL
                print(f"{refused} was refused or gave no letter timing. Using {BACKUP_MODEL}, which has no Gujarati.")
        if any("\u0a80" <= c <= "\u0aff" for c in text):  # no credits spent on words it cannot say
            raise VoiceError("Gujarati is not available with the backup voice model. Try Hindi or English.", 400)
        try:
            yield from self._ask(BACKUP_MODEL, text, language)
        except ModelRefused:
            raise VoiceError("Your ElevenLabs account cannot use the voice models this app needs.") from None

    def _other(self, text, mood, language):
        """Speech from Inworld, Google or Amazon."""
        company, any_sound = self.speaker.company, False
        try:
            for part in ASK[company](self.send, self.keys, self.speaker.model, text, language, mood):
                any_sound = True
                yield part
        except Exception as error:  # every problem becomes a clear message, without what the service said
            raise VoiceError(*problem(company, error)) from None
        if not any_sound:
            raise VoiceError(f"{company} sent no sound. Try again.")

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
