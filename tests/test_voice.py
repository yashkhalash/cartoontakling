"""Run with: python -m unittest discover tests. ElevenLabs is always faked here, so nothing is charged."""

import base64
import contextlib
import io
import json
import os
import sys
import tempfile
import threading
import unittest
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import Handler, make_server
from voice import BACKUP_MODEL, DEFAULT_VOICE, MODEL, Voice, VoiceError, detect_language, fastest_connection, mouth_shapes, open_url, read_env

KEY = "secret-test-key"


def timing(text, step=0.1):
    return {
        "characters": list(text),
        "character_start_times_seconds": [i * step for i in range(len(text))],
        "character_end_times_seconds": [(i + 1) * step for i in range(len(text))],
    }


def shapes(text):
    return [shape for _, shape in mouth_shapes(timing(text))]


def say(voice, text):
    """All the pieces of a line."""
    return list(voice.speak(text))


class FakeElevenLabs:
    """Stands in for urlopen. Each answer is an exception, (status, detail), a list of stream parts,
    or None for normal speech."""

    def __init__(self, *answers):
        self.answers, self.requests = list(answers), []

    def __call__(self, request, timeout):
        self.requests.append(request)
        answer = self.answers.pop(0) if self.answers else None
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, tuple):
            status, detail = answer
            raise HTTPError(request.full_url, status, "", {}, io.BytesIO(json.dumps({"detail": detail}).encode()))
        if isinstance(answer, list):
            return io.BytesIO(b"\n".join(json.dumps(part).encode() for part in answer))
        text = json.loads(request.data)["text"]
        speech = {"audio_base64": "c291bmRz", "alignment": timing(text), "normalized_alignment": None}
        return io.BytesIO(json.dumps(speech | (answer or {})).encode())

    def body(self, index=-1):
        return json.loads(self.requests[index].data)


class VoiceCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def voice(self, *answers, key=KEY, voice_id="my-voice"):
        self.fake = FakeElevenLabs(*answers)
        return Voice(key, voice_id, self.fake)


class LanguageTest(unittest.TestCase):
    def test_languages(self):
        for text, language in {
            "नमस्ते, आप कैसे हैं?": "hi", "કેમ છો, મિત્ર?": "gu", "Hello there": None, "¿Cómo estás?": None,
            "मेरा नाम Lily है": "hi", "Say નમસ્તે to everyone": None, "123": None,
            "مرحبا يا صديقي": "ar", "آپ کیسے ہیں": None, "Bonjour": None,
        }.items():
            with self.subTest(text):
                self.assertEqual(detect_language(text), language)


class MouthTest(unittest.TestCase):
    def test_english(self):
        self.assertEqual(shapes("moon"), ["closed", "oo", "ll", "closed"])
        self.assertEqual(shapes("five"), ["fv", "ee", "fv", "closed"])  # silent e
        self.assertEqual(shapes("é"), ["ee", "closed"])

    def test_hindi_and_gujarati_match(self):
        self.assertEqual(shapes("नमक"), ["ll", "aa", "closed", "aa", "kk", "closed"])  # the last "a" is not said
        self.assertEqual(shapes("મોર"), ["closed", "oh", "rr", "closed"])
        for hindi, gujarati in (("नमस्ते", "નમસ્તે"), ("पानी", "પાની"), ("कृषि", "કૃષિ")):
            self.assertEqual(shapes(hindi), shapes(gujarati))

    def test_every_shape_exists_in_the_character(self):
        script = (Path(__file__).resolve().parents[1] / "web/character.js").read_text("utf-8")
        for shape in shapes("the quick brown fox jumps over a lazy dog 1 [giggles] ш") + shapes("कृपया वह ऊंट औरत ड़ ज़मीन"):
            self.assertRegex(script, rf"MOUTHS = .*\b{shape}: ")

    def test_times_are_in_order_and_end_closed(self):
        result = mouth_shapes(timing("Hello, my friend!"))
        self.assertEqual(result, sorted(result, key=lambda part: part[0]))
        self.assertEqual(result[-1], [1.7, "closed"])

    def test_long_pause_closes_the_mouth(self):
        pause = {"characters": ["a", " ", "a"], "character_start_times_seconds": [0, 0.1, 0.8], "character_end_times_seconds": [0.1, 0.8, 0.9]}
        self.assertEqual(mouth_shapes(pause), [[0, "aa"], [0.1, "closed"], [0.8, "aa"], [0.9, "closed"]])

    def test_empty_timing(self):
        self.assertEqual(mouth_shapes(timing("")), [])


class SpeakTest(VoiceCase):
    def test_request(self):
        [result] = say(self.voice(), "  नमस्ते \n दोस्त ")
        request = self.fake.requests[0]
        self.assertTrue(request.full_url.startswith("https://api.elevenlabs.io/v1/text-to-speech/my-voice/stream/with-timestamps"))
        self.assertEqual(request.get_header("Xi-api-key"), KEY)
        self.assertEqual(self.fake.body(), {"text": "नमस्ते दोस्त", "model_id": MODEL, "language_code": "hi"})
        self.assertEqual(result["audio"], "c291bmRz")
        self.assertEqual(result["format"], "pcm_24000")

    def test_other_languages_are_left_to_elevenlabs(self):
        say(self.voice(), "Hola amigo")
        self.assertNotIn("language_code", self.fake.body())

    def test_spoken_form_is_used_for_the_mouth(self):
        [result] = say(self.voice({"normalized_alignment": timing("moo")}), "5")
        self.assertEqual([s for _, s in result["mouths"]], ["closed", "oo", "closed"])

    def test_default_voice(self):
        say(self.voice(voice_id=""), "Hi")
        self.assertIn(DEFAULT_VOICE, self.fake.requests[0].full_url)

    def test_pieces_arrive_one_by_one(self):
        sound = lambda data: base64.b64encode(data).decode()
        late = {name: [x if name == "characters" else x + 0.2 for x in values] for name, values in timing("ee").items()}
        parts = [{"audio_base64": sound(b"abc")}, {"audio_base64": sound(b"de"), "alignment": timing("mo")}, {"audio_base64": sound(b"fgh"), "alignment": late}]
        voice = self.voice(parts)
        first, second = say(voice, "moee")
        self.assertEqual([base64.b64decode(p["audio"]) for p in (first, second)], [b"abcd", b"efgh"])  # whole samples
        self.assertLess(len(first["mouths"]), len(second["mouths"]))

    def test_a_broken_stream(self):
        def broken(request, timeout):
            yield json.dumps({"audio_base64": "c291bmRz", "alignment": timing("Hi")}).encode()
            raise ConnectionResetError
        voice = self.voice()
        voice.send = lambda *a, **k: contextlib.nullcontext(broken(*a, **k))
        with self.assertRaisesRegex(VoiceError, "internet"):
            say(voice, "Hi")

    def test_speech_is_never_written_to_disk(self):
        voice = self.voice()
        with patch.object(Path, "write_text") as text, patch.object(Path, "mkdir") as folder, patch("builtins.open") as file:
            say(voice, "Hello")
            say(voice, "Hello")
        for write in (text, folder, file):
            write.assert_not_called()
        self.assertEqual(len(self.fake.requests), 2)

    def test_a_fixed_line_is_bought_once(self):
        voice = self.voice()
        with patch.object(Path, "write_text") as text, patch.object(Path, "mkdir") as folder, patch("builtins.open") as file:
            first = list(voice.speak("Hello", keep=True))
            self.assertEqual(list(voice.speak(" Hello ", keep=True)), first)
        for write in (text, folder, file):
            write.assert_not_called()
        self.assertEqual(len(self.fake.requests), 1)
        self.assertFalse(voice.has("Bye"))

    def test_fixed_lines_are_saved_as_files(self):
        folder = self.folder / "fixed"
        first = self.voice(); first.folder = folder
        [bought] = list(first.speak("Hello", keep=True))
        say(first, "A chat reply")
        self.assertEqual(sorted(path.suffix for path in folder.iterdir()), [".txt", ".wav"])
        after = self.voice(); after.folder = folder  # as after a restart
        self.assertTrue(after.has("Hello"))
        self.assertEqual(list(after.speak("Hello", keep=True)), [bought])
        self.assertEqual(self.fake.requests, [])
        other = self.voice(voice_id="other"); other.folder = folder
        self.assertFalse(other.has("Hello"))
        next(folder.glob("*.wav")).write_bytes(b"damaged")
        again = self.voice(); again.folder = folder
        self.assertFalse(again.has("Hello"))

    def test_a_failed_or_partial_line_is_not_kept(self):
        voice = self.voice((429, {"code": "rate_limit_exceeded"}))
        with self.assertRaises(VoiceError):
            list(voice.speak("Hello", keep=True))
        half = voice.speak("Hello", keep=True)
        next(half); half.close()
        self.assertFalse(voice.has("Hello"))

    def test_works_again_after_an_error(self):
        voice = self.voice((429, {"code": "rate_limit_exceeded"}))
        with self.assertRaises(VoiceError):
            say(voice, "Hello")
        self.assertTrue(say(voice, "Hello")[0]["audio"])

    def test_length_limit(self):
        voice = self.voice()
        say(voice, "a" * 300)
        for text in ("a" * 301, "", "  ", "?!"):
            with self.subTest(text[:5]), self.assertRaises(VoiceError):
                say(voice, text)
        self.assertEqual(len(self.fake.requests), 1)

    def test_backup_model(self):
        for refusal in (
            (400, {"code": "unsupported_model"}), (403, {"code": "model_access_denied"}),
            (400, {"code": "invalid_parameters", "param": "model_id"}), {"alignment": None},
        ):
            with self.subTest(refusal), contextlib.redirect_stdout(io.StringIO()):
                voice = self.voice(refusal, voice_id=str(refusal))
                say(voice, "नमस्ते")
                self.assertEqual([self.fake.body(i)["model_id"] for i in (0, 1)], [MODEL, BACKUP_MODEL])
                with self.assertRaisesRegex(VoiceError, "Gujarati"):
                    say(voice, "કેમ છો")
                self.assertEqual(len(self.fake.requests), 2)

    def test_error_messages(self):
        for answer, words in (
            ((401, {"code": "invalid_api_key", "message": KEY}), "key is wrong"),
            ((402, {"code": "insufficient_credits"}), "no credits"),
            ((401, {"status": "quota_exceeded"}), "no credits"),
            ((402, {"code": "paid_plan_required"}), "paid ElevenLabs plan"),
            ((403, {"code": "insufficient_permissions"}), "not allowed"),
            ((404, {"code": "voice_not_found"}), "cannot find this voice"),
            ((429, {"code": "concurrent_limit_exceeded"}), "Too many requests"),
            ((500, None), "having a problem"),
            ((422, [{"msg": "bad"}]), "error 422"),
            (URLError("offline"), "internet"),
            (TimeoutError(), "too long"),
        ):
            with self.subTest(words), self.assertRaisesRegex(VoiceError, words) as caught:
                say(self.voice(answer), "Hello")
            self.assertNotIn(KEY, str(caught.exception))


class ConnectionTest(unittest.TestCase):
    def open(self, status=200, failures=()):
        self.connection = MagicMock()
        self.connection.connect.side_effect = [*failures, None]
        self.connection.getresponse.return_value.status = status
        with patch("voice.getproxies", return_value={}):
            return open_url(Request("https://example.com/a?b=1", b"{}", {"X": "1"}), 30, lambda host, timeout: self.connection)

    def test_a_failed_connection_is_opened_again_but_the_request_is_sent_once(self):
        self.open(failures=[TimeoutError(), ConnectionResetError()])
        self.assertEqual(self.connection.connect.call_count, 3)
        self.connection.request.assert_called_once_with("POST", "/a?b=1", b"{}", {"X": "1", "Connection": "close"})

    def test_a_stuck_connection_is_overtaken(self):
        free, made = threading.Event(), []
        def connect(host, timeout):
            connection = MagicMock()
            if not made:
                connection.connect.side_effect = free.wait
            made.append(connection)
            return connection
        self.assertIs(fastest_connection("example.com", connect), made[1])
        closed = threading.Event()
        made[0].close.side_effect = closed.set
        free.set()
        self.assertTrue(closed.wait(2))  # the late one is not left open

    def test_no_internet_and_error_replies(self):
        with self.assertRaises(OSError):
            self.open(failures=[OSError()] * 4)
        self.connection.request.assert_not_called()
        with self.assertRaises(HTTPError):
            self.open(status=429)


class DemoTest(VoiceCase):
    def test_silent_sound_and_moving_mouth(self):
        [result] = say(self.voice(key=""), "Hello")
        with wave.open(io.BytesIO(base64.b64decode(result["audio"]))) as sound:
            self.assertFalse(any(sound.readframes(sound.getnframes())))
            self.assertGreater(sound.getnframes() / sound.getframerate(), result["mouths"][-1][0])
        self.assertEqual(result["format"], "file")
        self.assertGreater(len(result["mouths"]), 3)
        self.assertEqual(self.fake.requests, [])


class EnvTest(VoiceCase):
    def test_reads_the_file(self):
        path = self.folder / ".env"
        path.write_text(f'\ufeff# note\nELEVENLABS_API_KEY="{KEY}"\r\nELEVENLABS_VOICE_ID = abc \n', "utf-8")
        self.assertEqual(read_env(path), {"ELEVENLABS_API_KEY": KEY, "ELEVENLABS_VOICE_ID": "abc"})
        with patch.dict(os.environ):
            os.environ.pop("ELEVENLABS_API_KEY", None); os.environ.pop("ELEVENLABS_VOICE_ID", None)
            voice = Voice.from_env(path)
            self.assertEqual((voice.demo, voice.voice_id), (False, "abc"))
            self.assertTrue(Voice.from_env(self.folder / "missing").demo)

    def test_example_means_demo_mode(self):
        self.assertFalse(read_env(Path(__file__).resolve().parents[1] / ".env.example")["ELEVENLABS_API_KEY"])


class ApiTest(VoiceCase):
    def start(self, voice):
        server = make_server(0, voice)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.address = f"http://127.0.0.1:{server.server_port}"

    def post(self, data, **headers):
        request = Request(self.address + "/api/speak", data, {"Content-Type": "application/json"} | headers)
        log = io.StringIO()
        with contextlib.redirect_stderr(log):
            try:
                with urlopen(request) as reply:
                    status, body = reply.status, reply.read()
            except HTTPError as error:
                with error:
                    status, body = error.code, error.read()
        self.assertNotIn(KEY, log.getvalue() + body.decode())
        return status, json.loads(body.splitlines()[-1])

    def test_speak(self):
        self.start(self.voice())
        status, reply = self.post(json.dumps({"text": "કેમ છો"}).encode())
        self.assertEqual((status, sorted(reply)), (200, ["audio", "format", "mouths"]))

    def test_fixed_lines_over_the_api(self):
        line = "Can you jump like a frog? Hop, hop, hop!"
        self.start(self.voice())
        for data in ({"text": line, "keep": True}, {"text": line, "keep": True}, {"text": "Bye", "keep": True}, {"text": "Bye", "keep": True}):
            self.assertEqual(self.post(json.dumps(data).encode())[0], 200)
        self.assertEqual([self.fake.body(i)["text"] for i in range(len(self.fake.requests))], [line, "Bye", "Bye"])  # a stranger's own words are not kept

    def test_a_skipped_fixed_line_is_still_kept(self):
        voice = self.voice()
        handler = Handler.__new__(Handler)
        handler.wfile = MagicMock(); handler.wfile.write.side_effect = BrokenPipeError
        handler.send_response = handler.send_header = handler.end_headers = MagicMock()
        handler.stream(voice.speak("Hi", keep=True), True)
        self.assertTrue(voice.has("Hi"))

    def test_error_reaches_the_page(self):
        self.start(self.voice((401, {"code": "invalid_api_key"})))
        status, reply = self.post(b'{"text": "Hi"}')
        self.assertEqual(status, 502)
        self.assertIn("key is wrong", reply["error"])

    def test_bad_requests(self):
        self.start(self.voice())
        for data in (b"", b"no", b"[]", b'{"text": 5}', b"{}"):
            with self.subTest(data):
                self.assertEqual(self.post(data)[0], 400)
        self.assertEqual(self.post(b'{"text": "Hi"}', **{"Content-Type": "text/plain"})[0], 403)
        self.assertEqual(self.post(b'{"text": "Hi"}', Host="evil.example")[0], 403)
        self.assertEqual(self.fake.requests, [])

    def test_status_and_private_files(self):
        self.start(self.voice(key=""))
        with urlopen(self.address + "/api/status") as reply:
            status = json.load(reply)
            self.assertIn(status.pop("riva_animation"), (True, False, None))  # from this computer's .env
            self.assertEqual(status, {"demo": True, "chat_demo": True, "max": 300, "voice": "ElevenLabs", "letters": {"bought": 0, "recorded": 0}, "live": False, "languages": ["en", "hi", "gu"]})
        for path in ("/.env", "/../.env", "/%2e%2e/.env.example", "/../voice.py"):
            with self.subTest(path), self.assertRaises(HTTPError) as caught:
                urlopen(self.address + path)
            caught.exception.close()


if __name__ == "__main__":
    unittest.main()
