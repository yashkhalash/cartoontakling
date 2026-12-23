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
