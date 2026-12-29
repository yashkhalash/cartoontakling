"""The voice services Elvo can use, chosen with VOICE_SERVICE in .env. ElevenLabs itself is in voice.py; Inworld, Google and Amazon are here.
Each service gives pieces of speech: {"audio_base64", "format", "mouths" or "alignment"}."""

import base64
import hashlib
import hmac
import io
import json
import re
import wave
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from html import escape
from urllib.error import HTTPError
from urllib.request import Request


@dataclass(frozen=True)
class Speaker:
    company: str
    model: str
    price: float  # US dollars for a million characters, list price checked on 28 December 2026
    setting: str  # the name of its key in .env


SPEAKERS = {  # VOICE_SERVICE: what it means
    "elevenlabs": Speaker("ElevenLabs", "eleven_v3_conversational", 40, "ELEVENLABS_API_KEY"),
    "elevenlabs-v4": Speaker("ElevenLabs", "eleven_v4", 80, "ELEVENLABS_API_KEY"),
    "elevenlabs-v4-turbo": Speaker("ElevenLabs", "eleven_v4_turbo", 40, "ELEVENLABS_API_KEY"),
    "elevenlabs-flash": Speaker("ElevenLabs", "eleven_flash_v2_5", 40, "ELEVENLABS_API_KEY"),
    "inworld": Speaker("Inworld", "inworld-tts-2", 20, "INWORLD_API_KEY"),
    "inworld-flash": Speaker("Inworld", "inworld-tts-2-flash", 15, "INWORLD_API_KEY"),
    "google-wavenet": Speaker("Google", "Wavenet", 4, "GOOGLE_TTS_KEY"),
    "google-neural2": Speaker("Google", "Neural2", 16, "GOOGLE_TTS_KEY"),
    # Amazon charges the mouth shapes as a second request of the same length, so its real price is double this.
    "polly-standard": Speaker("Amazon", "standard", 4, "AWS_SECRET_ACCESS_KEY"),
    "polly-neural": Speaker("Amazon", "neural", 16, "AWS_SECRET_ACCESS_KEY"),
}

# Female voices. A service without a voice for a language says so, instead of reading it with the wrong one.
GOOGLE = {
    "Wavenet": {"en": "en-US-Wavenet-F", "fr": "fr-FR-Wavenet-F", "ar": "ar-XA-Wavenet-A", "hi": "hi-IN-Wavenet-A", "gu": "gu-IN-Wavenet-A"},
    "Neural2": {"en": "en-US-Neural2-F", "fr": "fr-FR-Neural2-F", "hi": "hi-IN-Neural2-A"},  # no Arabic or Gujarati
}
POLLY = {  # voice and language. Ivy is a child's voice
    "standard": {"en": ("Ivy", "en-US"), "fr": ("Celine", "fr-FR"), "ar": ("Zeina", "arb"), "hi": ("Aditi", "hi-IN")},
    "neural": {"en": ("Ivy", "en-US"), "fr": ("Lea", "fr-FR"), "ar": ("Hala", "ar-AE"), "hi": ("Kajal", "hi-IN")},
}
INWORLD_LANGUAGES = {"en": "en-US", "fr": "fr-FR", "ar": "ar-SA", "hi": "hi-IN", "gu": "gu-IN"}
LAUGH = re.compile(r"(?:\b(?:ha){2,}h?\b|(?:हा){2,}|(?:હા){2,}|(?:ها){2,})\s*[!.]*", re.I)  # Inworld laughs for real instead of reading "haha"
FEELING = {"happy": "[say happily] ", "excited": "[say excitedly] ", "caring": "[say gently] ", "surprised": "[say with surprise] "}

# Their mouth shapes, turned into the 11 of the character.
OPENXR = {"sil": "closed", "PP": "closed", "FF": "fv", "TH": "ll", "DD": "ll", "kk": "kk", "CH": "ss", "SS": "ss", "nn": "ll", "RR": "rr",
          "aa": "aa", "E": "ee", "ih": "ee", "oh": "oh", "ou": "oo"}
VISEMES = {"sil": "closed", "p": "closed", "f": "fv", "T": "ll", "t": "ll", "l": "ll", "J": "ll", "k": "kk", "S": "ss", "s": "ss", "r": "rr",
           "a": "aa", "@": "ah", "e": "ee", "E": "ee", "i": "ee", "o": "oh", "O": "oh", "u": "oo"}


class NoVoice(Exception):
    """This service has no voice for this language."""


def shapes(moments, table):
    """[(second, their shape), ...] as [[second, our shape], ...], without repeats."""
    result = []
    for at, name in moments:
        shape = table.get(name, "ah")
        if not result or result[-1][1] != shape:
            result.append([round(float(at), 3), shape])
    return result


def raw(sound):
    """The samples of a WAV file and how many there are in a second."""
    with wave.open(io.BytesIO(sound)) as file:
        return file.readframes(file.getnframes()), file.getframerate()


def pack(sound, rate, **timing):
    return {"audio_base64": base64.b64encode(sound).decode(), "format": f"pcm_{rate}", **timing}


# ---- Inworld

def inworld(send, keys, model, text, language, mood):
    text = " ".join(LAUGH.sub("[laugh] ", text).split())
    if model == "inworld-tts-2":  # the Flash model has no feelings to choose from
        text = FEELING.get(mood, FEELING["happy"]) + text
    body = {
        "text": text, "voiceId": keys["INWORLD_VOICE"] or "Ashley", "modelId": model, "language": INWORLD_LANGUAGES[language],
        "audioConfig": {"audioEncoding": "PCM", "sampleRateHertz": 24000},
        "lipsyncConfig": {}, "timestampTransportStrategy": "SYNC",
    }
    request = Request("https://api.inworld.ai/tts/v1/voice:stream", json.dumps(body).encode(),
                      {"Content-Type": "application/json", "Authorization": f"Basic {keys['INWORLD_API_KEY']}"})
    sound, moments = b"", []
    with send(request, timeout=30) as reply:
        for line in reply:
            if not line.strip():
                continue
            part = json.loads(line)
            if part.get("error"):
                raise ValueError("Inworld stopped in the middle")
            part = part["result"]
            sound += base64.b64decode(part.get("audioContent") or "")
            lips = (part.get("timestampInfo") or {}).get("lipsyncAlignment") or {}
            for at, name in zip(lips.get("visemeStartTimeSeconds") or [], lips.get("visemes") or []):
                if not moments or at > moments[-1][0]:  # measured from the start of the stream
                    moments.append((at, name))
            ready = len(sound) // 2 * 2
            if ready and moments:
                yield pack(sound[:ready], 24000, mouths=shapes(moments, OPENXR))
                sound = sound[ready:]
    if len(sound) > 1:  # sound without any mouth shapes is still worth hearing
        yield pack(sound[:len(sound) // 2 * 2], 24000, mouths=shapes(moments, OPENXR))


# ---- Google

def google(send, keys, model, text, language, mood):
    name = GOOGLE[model].get(language)
    if not name:
        raise NoVoice
    words = text.split()
    ssml = "<speak>" + " ".join(f'<mark name="{i}"/>{escape(word)}' for i, word in enumerate(words)) + "</speak>"
    body = {
        "input": {"ssml": ssml}, "voice": {"languageCode": "-".join(name.split("-")[:2]), "name": name},
        "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": 24000, "pitch": 2}, "enableTimePointing": ["SSML_MARK"],
    }
    request = Request("https://texttospeech.googleapis.com/v1beta1/text:synthesize", json.dumps(body).encode(),
                      {"Content-Type": "application/json", "X-Goog-Api-Key": keys["GOOGLE_TTS_KEY"]})
    with send(request, timeout=30) as reply:
        answer = json.load(reply)
    sound, rate = raw(base64.b64decode(answer["audioContent"]))
    starts = {int(point["markName"]): float(point["timeSeconds"]) for point in answer.get("timepoints") or []}
    yield pack(sound, rate, alignment=spread(words, starts, len(sound) / 2 / rate))


def spread(words, starts, end):
    """Google only tells when each word starts, so its letters are spread evenly over it."""
    letters, begins, ends = [], [], []
    known = [(i, starts[i]) for i in range(len(words)) if i in starts] or [(0, 0.0)]
    for place, (i, start) in enumerate(known):
        following, stop = known[place + 1] if place + 1 < len(known) else (len(words), end)
        group = " ".join(words[i:following]) + " "
        step = max(0, min(stop - start, 0.12 * len(group))) / len(group)  # a long gap after a word is a pause
        for n, letter in enumerate(group):
            letters.append(letter); begins.append(start + n * step); ends.append(start + (n + 1) * step)
        ends[-1] = max(ends[-1], stop)
    return {"characters": letters, "character_start_times_seconds": begins, "character_end_times_seconds": ends}


# ---- Amazon Polly

def signed(url, body, key, secret, region, now=None):
    """A request with Amazon's signature, version 4. The secret itself is never sent."""
    now = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    host, path = re.fullmatch(r"https://([^/]+)(/.*)", url).groups()
    headers = {"content-type": "application/json", "host": host, "x-amz-date": now}
    names = ";".join(headers)
    request = "\n".join(["POST", path, "", *(f"{name}:{value}" for name, value in headers.items()), "", names, hashlib.sha256(body).hexdigest()])
    scope = f"{now[:8]}/{region}/polly/aws4_request"
    text = "\n".join(["AWS4-HMAC-SHA256", now, scope, hashlib.sha256(request.encode()).hexdigest()])
    code = f"AWS4{secret}".encode()
    for part in (*scope.split("/"), text):
        code = hmac.new(code, part.encode(), hashlib.sha256).digest()
    return Request(url, body, {"Content-Type": "application/json", "X-Amz-Date": now,
                               "Authorization": f"AWS4-HMAC-SHA256 Credential={key}/{scope}, SignedHeaders={names}, Signature={code.hex()}"})


def polly(send, keys, model, text, language, mood):
    if language not in POLLY[model]:
        raise NoVoice
    voice, code = POLLY[model][language]
    region = keys["AWS_REGION"] or "us-east-1"
    if not re.fullmatch(r"[a-z0-9-]+", region):
        raise ValueError("AWS_REGION is not a region")

    def ask(more):
        body = json.dumps({"Text": text, "VoiceId": voice, "LanguageCode": code, "Engine": model, **more}).encode()
        with send(signed(f"https://polly.{region}.amazonaws.com/v1/speech", body, keys["AWS_ACCESS_KEY_ID"], keys["AWS_SECRET_ACCESS_KEY"], region), timeout=30) as reply:
            return reply.read()

    with ThreadPoolExecutor(2) as pool:  # Amazon gives the sound and the mouth shapes in two answers, and charges both
        sound, marks = pool.map(ask, ({"OutputFormat": "pcm", "SampleRate": "16000"}, {"OutputFormat": "json", "SpeechMarkTypes": ["viseme"]}))
    marks = [json.loads(line) for line in marks.splitlines() if line.strip()]
    yield pack(sound, 16000, mouths=shapes([(mark["time"] / 1000, mark["value"]) for mark in marks], VISEMES))


ASK = {"Inworld": inworld, "Google": google, "Amazon": polly}


def problem(company, error):
    """What went wrong, for the page, and its status. Their own message is never shown."""
    if isinstance(error, NoVoice):
        return f"The {company} voice does not speak this language. Choose another VOICE_SERVICE.", 400
    if isinstance(error, HTTPError):
        with error:
            code = error.code
        if code in (401, 403):
            return f"{company} refused the key. Check the key and its permissions in .env, then restart.", 502
        if code == 402:
            return f"Your {company} account needs a payment.", 502
        if code == 429:
            return "Too many requests. Wait a few seconds, then try again.", 429
        return f"{company} could not say this (error {code}).", 502
    if isinstance(error, TimeoutError):
        return f"{company} took too long to answer. Try again.", 502
    if isinstance(error, OSError):
        return f"Cannot reach {company}. Check your internet connection.", 502
    return f"{company} sent an answer this app cannot read. Check its key in .env, then try again.", 502
