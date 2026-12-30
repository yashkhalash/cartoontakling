"""Run with: python -m unittest discover tests. Inworld is a pretend server on a socket pair, so nothing is charged."""

import base64
import contextlib
import io
import json
import socket
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import live
from ears import Ears
from server import make_server
from voice import VoiceError

ID = "a-random-id-of-the-page"


class Inworld:
    """Answers one live talk with the given words, and keeps what it was sent."""
    def __init__(self, words="Hello there.", status=b"101 Switching Protocols"):
        self.words, self.status, self.sent, self.head = words, status, [], b""
        self.sock, self.far = socket.socketpair()
        threading.Thread(target=self.serve, daemon=True).start()

    def close(self):
        self.sock.close()

    def frame(self, kind, data, last=True):
        size = bytes([len(data)]) if len(data) < 126 else b"\x7e" + len(data).to_bytes(2, "big")
        self.far.sendall(bytes([(0x80 if last else 0) | kind]) + size + data)

    def serve(self):
        with contextlib.suppress(OSError, EOFError), self.far, self.far.makefile("rb") as file:
            while (line := file.readline()).strip():
                self.head += line
            self.far.sendall(b"HTTP/1.1 " + self.status + b"\r\n\r\n")
            while True:
                file.read(1); size = file.read(1)[0] & 127
                if size > 125:
                    size = int.from_bytes(file.read(2 if size == 126 else 8), "big")
                mask, data = file.read(4), file.read(size)
                self.sent.append(json.loads(bytes(b ^ mask[i % 4] for i, b in enumerate(data))))
                if "closeStream" in self.sent[-1]:
                    say = lambda text, final: json.dumps({"result": {"transcription": {"transcript": text, "isFinal": final}}}).encode()
                    self.frame(1, say("Hel", False)); self.frame(9, b"ping")
                    whole = say(self.words, True)
                    self.frame(1, whole[:20], last=False); self.frame(0, whole[20:])  # one message in two parts
                    self.frame(1, b'{"result": {"usage": {}}}')


class LiveTest(unittest.TestCase):
    def ears(self, service, key="", **more):
        patcher = patch.object(live, "fastest_connection", lambda host, connect: service if isinstance(service, Inworld) else self.fail_with(service))
        patcher.start(); self.addCleanup(patcher.stop)
        proxies = patch.object(live, "getproxies", dict); proxies.start(); self.addCleanup(proxies.stop)
        return Ears(key, languages=("en", "fr", "ar"), inworld_key="secret", **more)

    def fail_with(self, error):
        raise error

    def test_pieces_and_words(self):
        service = Inworld(); ears = self.ears(service)
        big = b"\x01\x02" * 40_000  # needs the longest kind of message
        self.assertEqual(ears.live(ID, 0, b"\0\0" * 10, 16000, only="en"), {})
        self.assertEqual(ears.live(ID, 1, big, 16000, only="en"), {})
        self.assertEqual(ears.live(ID, 2, b"", 16000, only="en", end="yes"), {"text": "Hello there.", "language": "English"})
        config = service.sent[0]["transcribeConfig"]
        self.assertEqual((config["sampleRateHertz"], config["language"]), (16000, "en"))
        self.assertEqual(b"".join(base64.b64decode(m["audioChunk"]["content"]) for m in service.sent if "audioChunk" in m), b"\0\0" * 10 + big)
        self.assertIn(b"Authorization: Basic secret", service.head)
        self.assertEqual(ears.lives, {})

    def test_wrong_language_goes_to_whisper(self):
        asked = []
        def send(request, timeout):
            asked.append(request); return io.BytesIO(b'{"text": "Hello", "language": "english"}')
        ears = self.ears(Inworld("Bonjour mon petit chat"), key="groq", send=send)
        self.assertEqual(ears.live(ID, 0, b"\0\0", 16000, only="en", end="yes")["text"], "Hello")
        self.assertIn(b"RIFF", asked[0].data)

    def test_problems_are_told_so_the_page_sends_the_whole_sound(self):
        for service in (Inworld(status=b"401 Unauthorized"), OSError("no internet")):
            with self.subTest(service), contextlib.redirect_stdout(io.StringIO()) as printed:
                ears = self.ears(service)
                with self.assertRaises(VoiceError):
                    ears.live(ID, 0, b"\0\0", 16000, end="yes")
                self.assertNotIn("secret", printed.getvalue())
                self.assertEqual(ears.lives, {})
        for ears, part in ((self.ears(Inworld()), 3), (Ears("groq"), 0)):  # an unknown talk, and a service without live listening
            with self.assertRaises(VoiceError) as caught:
                ears.live(ID, part, b"\0\0", 16000)
            self.assertEqual(caught.exception.status, 409)

    def test_dropped_and_forgotten_talks(self):
        now = [0]; ears = self.ears(Inworld(), clock=lambda: now[0]); ears.live(ID, 0, b"\0\0", 16000); talks = [ears.lives[ID][0]]
        self.assertEqual(ears.live(ID, 1, b"", 16000, end="drop"), {}); self.assertEqual(ears.lives, {})
        ears = self.ears(Inworld(), clock=lambda: now[0]); ears.live(ID, 0, b"\0\0", 16000); talks.append(ears.lives[ID][0]); now[0] = 40
        with self.assertRaises(VoiceError):
            ears.live("another-id-of-a-page", 5, b"", 16000)
        self.assertEqual(ears.lives, {})
        for talk in talks:  # both connections are closed soon
            self.assertTrue(talk.done.wait(2)); self.assertIsNone(talk.text)

    def test_over_http(self):
        with contextlib.redirect_stderr(io.StringIO()), make_server(0, None, None, self.ears(Inworld())) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            def post(**headers):
                headers = {"Content-Type": "audio/pcm", "X-Talk": ID, "X-Part": "0", "X-Rate": "16000", "X-Only": "en"} | {k.replace("_", "-"): v for k, v in headers.items()}
                with urlopen(Request(f"http://localhost:{server.server_port}/api/listen", b"\0\0", headers)) as reply:
                    return json.load(reply)
            self.assertEqual(post(), {}); self.assertEqual(post(X_Part="1", X_End="yes")["text"], "Hello there.")
            for wrong in ({"X_Part": "x"}, {"X_Talk": "short"}, {"X_Rate": ""}):
                with self.subTest(wrong), self.assertRaises(HTTPError) as caught:
                    post(**wrong)
                self.assertEqual(caught.exception.code, 400); caught.exception.close()
            server.shutdown()


if __name__ == "__main__":
    unittest.main()
