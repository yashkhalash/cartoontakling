"""Run with: python -m unittest discover tests. The voice services are always faked here, so nothing is charged."""

import base64
import hashlib
import hmac
import io
import json
import sys
import unittest
import wave
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import is_fixed
from speakers import FEELING, OPENXR, SPEAKERS, VISEMES, signed
from voice import LESSONS, LINES, MAX_LETTERS, PHRASES, RECORDED, Voice, VoiceError, language_of, mouth_shapes, split_recorded

WORDS = json.loads((Path(__file__).resolve().parents[1] / "web/lessons.json").read_text("utf-8"))["words"]
KEYS = {"INWORLD_API_KEY": "secret-inworld", "INWORLD_VOICE": "", "GOOGLE_TTS_KEY": "secret-google",
        "AWS_ACCESS_KEY_ID": "AKID", "AWS_SECRET_ACCESS_KEY": "secret-aws", "AWS_REGION": ""}
SOUND = bytes(4800)  # 0.1 seconds at 24,000 samples a second


def code(data):
    return base64.b64encode(data).decode()


def wav(sound):
    file = io.BytesIO()
    with wave.open(file, "wb") as out:
        out.setnchannels(1); out.setsampwidth(2); out.setframerate(24000); out.writeframes(sound)
    return file.getvalue()


class SpeakerCase(unittest.TestCase):
    def voice(self, service, answer):
        self.requests = []

        def send(request, timeout):
            self.requests.append(request)
            result = answer(request)
            if isinstance(result, Exception):
                raise result
            return io.BytesIO(result)
        return Voice(KEYS[SPEAKERS[service].setting], send=send, service=service, keys=KEYS)

    def body(self, index=0):
        return json.loads(self.requests[index].data)


class InworldTest(SpeakerCase):
    def lines(self, *parts):
        return lambda request: b"\n".join(json.dumps(part).encode() for part in parts)

    def part(self, sound, visemes=(), starts=()):
        return {"result": {"audioContent": code(sound), "timestampInfo": {"lipsyncAlignment": {"visemes": list(visemes), "visemeStartTimeSeconds": list(starts)}}}}

    def test_stream(self):
        voice = self.voice("inworld", self.lines(self.part(b"abc", ["sil", "PP"], [0, 0.1]), self.part(b"def", ["aa", "sil"], [0.2, 0.3])))
        first, second = voice.speak("Hi there", mood="caring")
        self.assertEqual([base64.b64decode(p["audio"]) for p in (first, second)], [b"ab", b"cdef"])  # whole samples
        self.assertEqual(second["mouths"], [[0, "closed"], [0.2, "aa"], [0.3, "closed"]])
        self.assertEqual(self.body()["text"], FEELING["caring"] + "Hi there")
        self.assertEqual(self.requests[0].get_header("Authorization"), "Basic secret-inworld")

    def test_flash_has_no_feelings(self):
        list(self.voice("inworld-flash", self.lines(self.part(b"ab", ["aa"], [0]))).speak("مرحبا يا صديقي", mood="excited"))
        self.assertEqual((self.body()["text"], self.body()["modelId"], self.body()["language"]), ("مرحبا يا صديقي", "inworld-tts-2-flash", "ar-SA"))

    def test_laughs_for_real(self):
        for text, sent in {"A dino-snore! Haha!": "A dino-snore! [laugh]", "Hahaha ! Encore ?": "[laugh] Encore ?", "हाहा! फिर से": "[laugh] फिर से", "هاها! مرة": "[laugh] مرة", "Hats and shah": "Hats and shah"}.items():
            with self.subTest(text):
                list(self.voice("inworld-flash", self.lines(self.part(b"ab", ["aa"], [0]))).speak(text))
                self.assertEqual(self.body()["text"], sent)

    def test_problems(self):
        for answer in (
            self.lines({"error": {"message": "secret-inworld"}}), self.lines(), lambda r: b"<html>", lambda r: TimeoutError(), lambda r: ConnectionResetError(),
            lambda r: HTTPError(r.full_url, 401, "", {}, io.BytesIO(b"secret-inworld")), lambda r: HTTPError(r.full_url, 429, "", {}, io.BytesIO()),
        ):
            with self.assertRaises(VoiceError) as caught:
                list(self.voice("inworld", answer).speak("Hi"))
            self.assertNotIn("secret", str(caught.exception))


class GoogleTest(SpeakerCase):
    def test_words_and_mouth(self):
        points = [{"markName": "0", "timeSeconds": 0}, {"markName": "1", "timeSeconds": 0.5}]
        voice = self.voice("google-wavenet", lambda r: json.dumps({"audioContent": code(wav(SOUND * 10)), "timepoints": points}).encode())
        [part] = voice.speak("Bonjour, <ami>")
        self.assertEqual(part["format"], "pcm_24000")
        self.assertEqual(base64.b64decode(part["audio"]), SOUND * 10)  # without the header of the file
        self.assertEqual((part["mouths"][0], part["mouths"][-1]), ([0, "closed"], [1.0, "closed"]))
        self.assertIn("&lt;ami&gt;", self.body()["input"]["ssml"])
        self.assertEqual(self.body()["voice"], {"languageCode": "fr-FR", "name": "fr-FR-Wavenet-F"})
        self.assertNotIn("secret", self.requests[0].full_url)

    def test_neural2_has_no_arabic(self):
        with self.assertRaisesRegex(VoiceError, "does not speak this language"):
            list(self.voice("google-neural2", None).speak("مرحبا"))
        self.assertEqual(self.requests, [])  # nothing is spent


class PollyTest(SpeakerCase):
    def test_sound_and_visemes(self):
        marks = b'{"time":0,"type":"viseme","value":"p"}\n{"time":125,"type":"viseme","value":"a"}\n{"time":300,"type":"viseme","value":"sil"}\n'
        voice = self.voice("polly-neural", lambda r: marks if json.loads(r.data)["OutputFormat"] == "json" else b"abcd")
        [part] = voice.speak("Hello")
        self.assertEqual((part["format"], part["mouths"]), ("pcm_16000", [[0, "closed"], [0.125, "aa"], [0.3, "closed"]]))
        self.assertEqual(len(self.requests), 2)
        self.assertNotIn("secret-aws", str([r.header_items() for r in self.requests]))

    def test_signature(self):
        """Worked out a second time, written out step by step as in Amazon's description."""
        request = signed("https://polly.us-east-1.amazonaws.com/v1/speech", b"{}", "AKID", "SECRET", "us-east-1", datetime(2026, 12, 28, tzinfo=timezone.utc))
        canonical = ("POST\n/v1/speech\n\ncontent-type:application/json\nhost:polly.us-east-1.amazonaws.com\nx-amz-date:20261228T000000Z\n\n"
                     "content-type;host;x-amz-date\n" + hashlib.sha256(b"{}").hexdigest())
        text = "AWS4-HMAC-SHA256\n20261228T000000Z\n20261228/us-east-1/polly/aws4_request\n" + hashlib.sha256(canonical.encode()).hexdigest()
        mac = lambda key, value: hmac.new(key, value.encode(), hashlib.sha256).digest()
        key = mac(mac(mac(mac(b"AWS4SECRET", "20261228"), "us-east-1"), "polly"), "aws4_request")
        self.assertTrue(request.get_header("Authorization").endswith("Signature=" + mac(key, text).hex()))


class RecordedTest(SpeakerCase):
    def test_split(self):
        for text, parts in {
            "Great job! You found two.": [("Great job!", True), ("You found two.", False)],
            "Good try! Let's try again. What is it?": [("Good try! Let's try again.", True), ("What is it?", False)],
            "Yes. So. Well done!": [("Yes. So.", False), ("Well done!", True)],
            "أحسنت! كم تفاحة؟": [("أحسنت!", True), ("كم تفاحة؟", False)],
            "It is 3.5 now": [("It is 3.5 now", False)],
        }.items():
            with self.subTest(text):
                self.assertEqual(split_recorded(text), parts)

    def test_only_the_personal_words_are_bought(self):
        voice = self.voice("polly-standard", lambda r: b'{"time":0,"type":"viseme","value":"a"}' if json.loads(r.data)["OutputFormat"] == "json" else bytes(3200))
        list(voice.speak("Great job! You found two."))
        pieces = list(voice.speak("Great job! You found six."))
        self.assertEqual(sorted({json.loads(r.data)["Text"] for r in self.requests}), ["Great job!", "You found six.", "You found two."])
        self.assertEqual(len(self.requests), 6)  # sound and mouth shapes for each, and the praise only once
        self.assertEqual(pieces[-1]["mouths"], [[0, "aa"], [0.1, "aa"]])  # the second part starts after the first
        self.assertEqual(voice.letters, {"bought": 38, "recorded": 10})

    def test_the_phrases(self):
        for group in PHRASES.values():
            self.assertEqual(set(group), {"en", "fr", "ar", "hi", "gu"})
            for language, lines in group.items():
                for line in lines:
                    with self.subTest(line):
                        self.assertLessEqual(len(line), MAX_LETTERS)
                        self.assertEqual(split_recorded(line), [(line, True)])
                        self.assertTrue(is_fixed(line))
                        self.assertEqual(language_of(line), language)


class LessonsTest(unittest.TestCase):
    def test_lessons_and_lines(self):
        for lesson in LESSONS:
            self.assertEqual({"en", "fr", "ar"}, set(lesson["steps"]), lesson["id"])
            for exercise in lesson.get("exercises", []):
                self.assertIn(exercise["right"], exercise["choices"])
                self.assertLessEqual(set(exercise["choices"]), set(WORDS))
                for language, line in exercise.get("say", {}).items():
                    self.assertTrue(is_fixed(line))
                    self.assertEqual(language_of(line), language)
            self.assertEqual(set(lesson["title"]), set(lesson["steps"]))
            for language, steps in lesson["steps"].items():
                self.assertEqual([s["board"] == "" for s in steps], [False] * len(steps))
                for step in steps:
                    self.assertLessEqual(len(step["say"]) + len(step["board"]) + 3, MAX_LETTERS)
                    self.assertEqual(language_of(step["say"]), language)
        for name in ("hello", "invite", "waiting"):
            self.assertEqual(set(LINES[name]), {"en", "fr", "ar", "hi", "gu"})
        for name in ("right", "retry", "finished"):
            self.assertEqual(set(LINES[name]), {"en", "fr", "ar"})
        self.assertEqual({len(lines) for lines in LINES["waiting"].values()}, {2})
        for text in RECORDED:
            self.assertTrue(is_fixed(text))
        self.assertFalse(is_fixed("Anything else"))


class SettingsTest(unittest.TestCase):
    def test_service(self):
        nowhere = Path("none")
        with patch.dict("os.environ", {"VOICE_SERVICE": "inworld", "INWORLD_API_KEY": "x"}):
            self.assertEqual(Voice.from_env(nowhere).model, "inworld-tts-2")
        for flag, name in (("true", "elevenlabs"), ("False", "inworld-flash"), ("", "google-wavenet")):
            with patch.dict("os.environ", {"ELEVEN_VOICE": flag, "VOICE_SERVICE": "google-wavenet"}):
                self.assertEqual(Voice.from_env(nowhere).service, name)
        for model, name in (("flash", "inworld-flash"), ("TTS-2", "inworld"), ("", "inworld-flash")):
            with patch.dict("os.environ", {"ELEVEN_VOICE": "false", "INWORLD_MODEL": model}):
                self.assertEqual(Voice.from_env(nowhere).service, name)
        for wrong in ({"INWORLD_MODEL": "typo"}, {"ELEVEN_VOICE": "maybe"}, {"VOICE_SERVICE": "typo"}, {"VOICE_SERVICE": "polly-neural", "AWS_SECRET_ACCESS_KEY": "x", "AWS_ACCESS_KEY_ID": ""}):
            with patch.dict("os.environ", wrong), self.assertRaises(ValueError):
                Voice.from_env(nowhere)

    def test_every_shape_exists_in_the_character(self):
        script = (Path(__file__).resolve().parents[1] / "web/character.js").read_text("utf-8")
        arabic = "أحب القطط والكلاب جدًا يا صديقي خذ غيمة"
        count = len(arabic)
        spoken = {shape for _, shape in mouth_shapes({"characters": list(arabic), "character_start_times_seconds": range(count), "character_end_times_seconds": range(1, count + 1)})}
        self.assertGreater(len(spoken), 6)
        for shape in {*OPENXR.values(), *VISEMES.values(), *spoken}:
            self.assertRegex(script, rf"MOUTHS = .*\b{shape}: ")

    def test_language(self):
        for text, language in {"Bonjour, comment vas-tu ?": "fr", "Hello, how are you?": "en", "The cat is on the mat": "en", "It's Tom's, don't go!": "en", "J'aime les chats": "fr", "Quelle belle fusée !": "fr", "كيف حالك": "ar", "123": "en",
                               "Le petit lapin mange trois pommes rouges.": "fr", "Mon chien dort dans le jardin": "fr", "Pomme rouge": "fr", "My son is six": "en", "Pour the water": "en"}.items():
            with self.subTest(text):
                self.assertEqual(language_of(text), language)


if __name__ == "__main__":
    unittest.main()
