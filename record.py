"""Buys speech ahead of time. Both commands use the paid services whose keys are in .env.
python record.py phrases           records the greetings, praise, lessons and waiting lines in the languages of APP_LANGUAGES, so no child waits for them
python record.py samples [names]   the same sentences from each service that has a key, as WAV files in samples/, to compare by ear"""

import base64
import os
import sys
import time
import wave
from concurrent.futures import ThreadPoolExecutor

from speakers import SPEAKERS
from ears import DEFAULT
from voice import RECORDED, ROOT, Voice, VoiceError, rate_of, read_env

SAMPLES = ROOT / "samples"
SENTENCES = {
    "en": "Hi friend! I'm Elvo. Look, three little stars! Can you count them with me? One, two, three!",
    "fr": "Coucou ! Je suis Elvo. Regarde, trois petites étoiles ! Tu les comptes avec moi ? Un, deux, trois !",
    "ar": "مرحبًا يا صديقي! أنا إلفو. انظر، ثلاث نجوم صغيرة! هل تعدها معي؟ واحد، اثنان، ثلاثة!",
}


def phrases():
    voice = Voice.from_env()
    if voice.demo:
        sys.exit(f"Add the {voice.speaker.company} key to .env first.")

    setting = os.getenv("APP_LANGUAGES") or read_env(ROOT / ".env").get("APP_LANGUAGES", "")
    languages = [code.strip().lower() for code in setting.split(",") if code.strip()] or DEFAULT

    def record(text):
        try:
            for _ in voice.speak(text, keep=True):
                pass
        except VoiceError as error:
            print(f"Not recorded: {text} ({error})")
    with ThreadPoolExecutor(3) as pool:  # few at a time, because small plans allow only a few
        list(pool.map(record, [text for text, language in RECORDED.items() if language in languages]))
    print(f"{voice.letters['bought']} characters bought, {voice.letters['recorded']} were there already.")


def sample(name):
    voice = Voice.from_env(service=name)
    voice.folder = None
    if voice.demo:
        return print(f"{name}: no key")
    for language, text in SENTENCES.items():
        start, first, pieces = time.monotonic(), None, []
        try:
            for piece in voice.speak(text):
                first = first or time.monotonic() - start
                pieces.append(piece)
        except VoiceError as error:
            print(f"{name} {language}: {error}")
            continue
        with wave.open(str(SAMPLES / f"{language}-{name}.wav"), "wb") as file:
            file.setnchannels(1); file.setsampwidth(2); file.setframerate(rate_of(pieces[0]))
            file.writeframes(b"".join(base64.b64decode(piece["audio"]) for piece in pieces))
        print(f"{name} {language}: first sound after {first:.2f} s, {len(pieces[-1]['mouths'])} mouth shapes, model {voice.model}")


def samples(names):
    SAMPLES.mkdir(exist_ok=True)
    companies = {}
    for name in names or SPEAKERS:
        companies.setdefault(SPEAKERS[name].company, []).append(name)
    with ThreadPoolExecutor(len(companies)) as pool:  # the companies side by side, each one's voices in turn
        list(pool.map(lambda group: [sample(name) for name in group], companies.values()))


if __name__ == "__main__":
    command, *names = sys.argv[1:] or [""]
    if command == "phrases" and not names:
        phrases()
    elif command == "samples" and set(names) <= set(SPEAKERS):
        samples(names)
    else:
        sys.exit(__doc__)
