"""Run with: python -m unittest discover tests. Groq is always faked here, so nothing is charged."""

import contextlib
import io
import json
import sys
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ears import MODEL, Ears
from server import MAX_SOUND, make_server
from voice import VoiceError

KEY = "secret-groq-key"


class EarsTest(unittest.TestCase):
    def ears(self, answer, key=KEY):
        self.requests = []

        def send(request, timeout):
            self.requests.append(request)
            if isinstance(answer, Exception):
                raise answer
            return io.BytesIO(json.dumps(answer).encode())
        return Ears(key, send)

    def test_text_and_language(self):
        ears = self.ears({"text": " કેમ છો ", "language": "gujarati", "segments": [{"text": " કેમ છો ", "no_speech_prob": 0.01}]})
        self.assertEqual(ears.hear(b"SOUND", "audio/webm"), {"text": "કેમ છો", "language": "Gujarati"})
        request = self.requests[0]
        self.assertIn(b"SOUND", request.data)
        self.assertIn(MODEL.encode(), request.data)
        self.assertIn(b'filename="speech.webm"', request.data)
        self.assertNotIn(b'name="language"', request.data)  # never fixed to one language
        self.assertEqual(request.get_header("Authorization"), f"Bearer {KEY}")

    def test_noise_is_not_speech(self):
        noise = {"text": "Thank you. Hi", "language": "english", "segments": [{"text": " Thank you.", "no_speech_prob": 0.9}, {"text": " Hi", "no_speech_prob": 0.1}]}
        self.assertEqual(self.ears(noise).hear(b"x", "audio/mp4")["text"], "Hi")
        for text, noise, sure, kept in (
            (" Thanks for watching!", 0.1, -0.2, False), (" Thank you.", 0.05, -0.2, True), (" Thank you.", 0.4, -0.3, False), (" You", 0.1, -0.9, False),
            (" mumble", 0.4, -1.2, False), (" mumble", 0.1, -1.7, False), (" કેમ છો", 0.1, -0.9, True), (" stop", 0.2, -0.8, True),
        ):
            with self.subTest(text=text, noise=noise, sure=sure):
                heard = self.ears({"segments": [{"text": text, "no_speech_prob": noise, "avg_logprob": sure}]}).hear(b"x", "audio/wav")
                self.assertEqual(heard["text"], text.strip() if kept else "")
        too_short = HTTPError("", 400, "", {}, io.BytesIO())
        self.assertEqual(self.ears(too_short).hear(b"x", "audio/webm")["text"], "")

    def test_long_speech_is_cut(self):
        self.assertEqual(len(self.ears({"text": "a" * 900}).hear(b"x", "audio/webm")["text"]), 300)

    def test_error_messages(self):
        for answer, words in (
            (HTTPError("", 401, "", {}, io.BytesIO(KEY.encode())), "key is wrong"), (HTTPError("", 429, "", {}, io.BytesIO()), "few seconds"),
            (URLError("offline"), "internet"), (TimeoutError(), "too long"), ([], "cannot read"),
        ):
            with self.subTest(words), self.assertRaisesRegex(VoiceError, words) as caught:
                self.ears(answer).hear(b"x", "audio/webm")
            self.assertNotIn(KEY, str(caught.exception))
        for sound, kind, key in ((b"", "audio/webm", KEY), (b"x", "text/html", KEY), (b"x", "audio/webm", "")):
            with self.subTest(kind), self.assertRaises(VoiceError):
                self.ears({}, key).hear(sound, kind)

    def scribe(self, answers, key="", now=0):
        """answers: for each language code (None is the first question) what Scribe says, or an exception."""
        self.codes = []

        def send(request, timeout):
            if "groq" in request.full_url:
                return io.BytesIO(b'{"text": "from groq", "language": "english"}')
            code = next((c for c in ("hi", "gu", "fr", "ar") if f'name="language_code"\r\n\r\n{c}\r\n'.encode() in request.data), None)
            self.codes.append(code)
            if isinstance(answers[code], Exception):
                raise answers[code]
            text, language, score, share = answers[code]
            words = [{"type": "word", "logprob": score}] if text else []
            return io.BytesIO(json.dumps({"text": text, "language_code": language, "language_probability": share, "words": words}).encode())
        return Ears(key, send, "scribe-key", lambda: self.now)

    def test_clear_speech_needs_one_request(self):
        for text, code, name in (("Hi there", "eng", "English"), ("કેમ છો", "guj", "Gujarati"), ("तू कसा आहेस", "mar", "Marathi"), ("Hola", "spa", "Spanish")):
            with self.subTest(name):
                ears = self.scribe({None: (text, code, -0.02, 0.97)})
                self.assertEqual(ears.hear(b"x", "audio/wav", "Hindi"), {"text": text, "language": name})
                self.assertEqual(self.codes, [None])
        self.assertEqual(self.scribe({None: ("yes", "eng", 0, 0.12)}).hear(b"x", "audio/wav"), {"text": "yes", "language": "English"})
        self.assertEqual(self.scribe({None: ("", "eng", 0, 0.12)}).hear(b"x", "audio/wav"), {"text": "", "language": ""})

    def test_unclear_speech_is_tried_as_hindi_and_gujarati(self):  # scores from real recordings
        bengali = {None: ("দেড় কানি", "ben", -0.2, 0.98), "hi": ("देर का नहीं", "hin", -0.29, 1), "gu": ("દેડકાની જેમ", "guj", -0.12, 1)}
        self.assertEqual(self.scribe(bengali).hear(b"x", "audio/wav"), {"text": "દેડકાની જેમ", "language": "Gujarati"})
        self.assertEqual(sorted(self.codes, key=str), [None, "gu", "hi"])
        tamil = {None: ("டேர் கானி", "tam", -0.36, 1), "hi": ("देर का", "hin", -0.79, 1), "gu": ("દેડકા ની", "guj", -0.44, 1)}
        self.assertEqual(self.scribe(tamil).hear(b"x", "audio/wav")["language"], "Tamil")
        self.assertEqual(self.scribe(tamil).hear(b"x", "audio/wav", "Gujarati")["language"], "Gujarati")
        story = {None: ("मनी वार्ता कहो", "hin", -0.06, 0.87), "hi": ("मनी वार्ता कहो", "hin", -0.06, 1), "gu": ("મની વાર્તા કહો", "guj", -0.14, 1)}
        self.assertEqual(self.scribe(story).hear(b"x", "audio/wav", "Gujarati")["language"], "Gujarati")
        switch = {None: ("मुझे कहानी सुनाओ", "hin", -0.01, 0.87), "hi": ("मुझे कहानी सुनाओ", "hin", -0.01, 1), "gu": ("मुझे कहानी सुनाओ", "guj", -0.01, 1)}
        self.assertEqual(self.scribe(switch).hear(b"x", "audio/wav", "Gujarati")["language"], "Hindi")  # the child changed the language
        joke = {None: ("Joke சாம்பரோ", "tam", -0.55, 1), "hi": VoiceError("x"), "gu": ("Joke સાંભળો", "guj", -0.4, 1)}
        self.assertEqual(self.scribe(joke).hear(b"x", "audio/wav")["text"], "Joke સાંભળો")
        other_script = {None: ("みんな", "jpn", -0.5, 1), "hi": ("みんな", "hin", -0.1, 1), "gu": VoiceError("x")}
        self.assertEqual(self.scribe(other_script).hear(b"x", "audio/wav")["language"], "Japanese")

    def test_the_languages_of_the_app(self):
        doubt = {None: ("shu cran", "eng", -0.6, 0.5), "fr": ("chou cran", "fra", -0.5, 1), "ar": ("شكرا", "ara", -0.1, 1)}
        ears = self.scribe(doubt)
        ears.tries = Ears(languages=("en", "fr", "ar")).tries
        self.assertEqual(ears.hear(b"x", "audio/wav"), {"text": "شكرا", "language": "Arabic"})
        self.assertEqual(sorted(self.codes, key=str), [None, "ar", "fr"])
        one = self.scribe({"fr": ("bonjour", "fra", -0.9, 1)})
        one.only, one.tries = "fr", Ears(languages=("fr",)).tries
        self.assertEqual(one.hear(b"x", "audio/wav")["text"], "bonjour")
        self.assertEqual(self.codes, ["fr"])  # told the language, and never asked twice
        with self.assertRaises(ValueError):
            Ears(languages=("en", "xx"))

    def inworld(self, *answers, key="", **more):
        self.requests, self.backup, answers = [], [], list(answers)

        def send(request, timeout):
            if "groq" in request.full_url:
                self.backup.append(request)
                return io.BytesIO(b'{"text": "from groq", "language": "english"}')
            self.requests.append(request)
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return io.BytesIO(json.dumps({"transcription": {"transcript": answer}}).encode())
        return Ears(key, send, "scribe-key", inworld_key="secret-inworld", **more)

    def test_inworld(self):
        for text, before, language in (("How are you?", "", "English"), ("J'aime les chats", "", "French"), ("مرحبا", "French", "Arabic"), ("Chat", "French", "French"),
                                       ("Chat", "", "English"), ("Thank you", "French", "English"), ("Le petit lapin mange trois pommes rouges.", "", "French"),
                                       ("The cat is here", "French", "English"), ("", "", ""), ("...", "", ""), ("Thanks for watching!", "", "")):
            with self.subTest(text, before=before):
                heard = self.inworld(text).hear(b"RIFF" + bytes(20) + (22050).to_bytes(4, "little") + bytes(20), "audio/wav", before)
                self.assertEqual(heard, {"text": text if language else "", "language": language})
        sent = json.loads(self.requests[0].data)["transcribeConfig"]
        self.assertEqual((sent["audioEncoding"], sent["sampleRateHertz"]), ("LINEAR16", 22050))
        self.assertNotIn("language", sent)
        self.inworld("Bonjour", languages=("fr",)).hear(b"x", "audio/webm")
        self.assertEqual(json.loads(self.requests[0].data)["transcribeConfig"]["language"], "fr")

    def test_inworld_arabic_with_persian_letters(self):
        ears = self.inworld("کلت مثل هوب", languages=("en", "fr", "ar"))
        self.assertEqual(ears.hear(b"x", "audio/webm")["language"], "Arabic")
        for before, hint in (("Arabic", "ar"), ("French", None), ("", None)):
            self.inworld("Hello", languages=("en", "fr", "ar")).hear(b"x", "audio/webm", before)
            self.assertEqual(json.loads(self.requests[0].data)["transcribeConfig"].get("language"), hint)

    def test_language_of_the_call(self):
        for text, only, groq, language in (("Il m'est donc très excité.", "en", True, "English"), ("I am very excited.", "en", False, "English"), ("Orange", "fr", False, "French"),
                                           ("Il m'est donc très excité.", "fr", False, "French"), ("Je suis content", "ar", True, "Arabic"), ("Bonjour", "xx", False, "French")):
            with self.subTest(text, only=only):
                heard = self.inworld(text, key=KEY, languages=("en", "fr", "ar")).hear(b"x", "audio/webm", "", only)
                self.assertEqual(heard, {"text": "from groq" if groq else text, "language": language})
                self.assertEqual(json.loads(self.requests[0].data)["transcribeConfig"].get("language"), only if only != "xx" else None)
                self.assertEqual(len(self.backup), 1 if groq else 0)
                if groq:  # Whisper is told the language
                    self.assertIn(f'name="language"\r\n\r\n{only}\r\n'.encode(), self.backup[0].data)
        heard = self.inworld("Il m'est donc très excité.", languages=("en", "fr")).hear(b"x", "audio/webm", "", "en")  # nobody to ask
        self.assertEqual(heard["language"], "English")

    def test_inworld_problems(self):
        failed = lambda code: HTTPError("", code, "", {}, io.BytesIO(b"secret-inworld"))
        self.assertEqual(self.inworld(failed(400)).hear(b"x", "audio/wav"), {"text": "", "language": ""})
        for error in (lambda: failed(401), lambda: failed(500), lambda: URLError("offline"), TimeoutError):
            with self.assertRaises(VoiceError) as caught:
                self.inworld(error()).hear(b"x", "audio/wav")
            self.assertNotIn("secret", str(caught.exception))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(self.inworld(error(), key=KEY).hear(b"x", "audio/wav")["text"], "from groq")

    def test_groq_listens_when_scribe_fails(self):
        self.now = 0
        ears = self.scribe({None: URLError("offline")}, KEY)
        with contextlib.redirect_stdout(io.StringIO()):
            for self.now, asked in ((0, 1), (30, 1), (61, 2)):  # not asked again for a minute
                self.assertEqual(ears.hear(b"x", "audio/wav")["text"], "from groq")
                self.assertEqual(len(self.codes), asked)
        with self.assertRaisesRegex(VoiceError, "internet"):
            self.scribe({None: URLError("offline")}).hear(b"x", "audio/wav")

    def test_api(self):
        server = make_server(0, ears=self.ears({"text": "Hi", "language": "english"}))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def post(data, **headers):
            request = Request(f"http://127.0.0.1:{server.server_port}/api/listen", data, headers)
            with contextlib.redirect_stderr(io.StringIO()):
                try:
                    with urlopen(request) as reply:
                        return reply.status, json.load(reply)
                except HTTPError as error:
                    with error:
                        return error.code, json.load(error)

        kind = {"Content-Type": "audio/webm;codecs=opus"}
        self.assertEqual(post(b"x", **kind), (200, {"text": "Hi", "language": "English"}))
        self.assertEqual(post(b"x", **{"Content-Type": "text/plain"})[0], 403)
        self.assertEqual(post(b"x", **kind, Host="evil.example")[0], 403)
        self.assertEqual(post(b"x", **{**kind, "Content-Length": str(MAX_SOUND + 1)})[0], 400)


if __name__ == "__main__":
    unittest.main()
