"""The rules for running on the internet: password, address and spending limits."""

import base64
import json
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import Handler, Public, make_server

PASSWORD = "a long pässword"
LINE = "Can you jump like a frog? Hop, hop, hop!"  # one of the lines in web/lines.json


class PublicTest(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.public = Public("elvo.example", PASSWORD, daily=3, per_minute=2, clock=lambda: self.now)
        self.server = make_server(0, public=self.public)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        quiet = patch.object(Handler, "log_message")
        quiet.start(); self.addCleanup(quiet.stop)

    def ask(self, path, data=None, password=PASSWORD, host="elvo.example", method=None):
        headers = {"Host": host, "Content-Type": "application/json"}
        if password is not None:
            headers["Authorization"] = "Basic " + base64.b64encode(f"me:{password}".encode()).decode()
        try:
            with urlopen(Request(f"http://127.0.0.1:{self.server.server_port}{path}", data, headers, method=method)) as reply:
                return reply.status, reply.read()
        except HTTPError as error:
            with error:
                return error.code, error.read()

    def speak(self, **options):
        return self.ask("/api/speak", b'{"text": "Hi"}', **options)[0]

    def test_everything_but_health_needs_the_password(self):
        self.assertEqual(self.ask("/health", password=None, host="other")[0], 200)
        for password in (None, "", "wrong"):
            for path, data, method in (("/", None, None), ("/", None, "HEAD"), ("/app.js", None, None), ("/api/status", None, None), ("/api/speak", b'{"text": "Hi"}', None), ("/api/listen", b"x", None)):
                with self.subTest(path=path, password=password, method=method):
                    self.assertEqual(self.ask(path, data, password, method=method)[0], 401)
        self.assertEqual(self.ask("/")[0], 200)
        for header in ("Basic ???", "Basic", "Bearer x", "Basic é"):
            self.assertFalse(self.public.knows(header))
        self.assertEqual(self.public.counts, {})

    def test_only_its_own_address(self):
        self.assertEqual(self.speak(), 200)
        for host in ("evil.example", "localhost"):
            self.assertEqual(self.speak(host=host), 403)

    def test_limits(self):
        self.assertEqual([self.speak() for _ in range(3)], [200, 200, 429])
        self.now = 60
        self.assertEqual([self.speak() for _ in range(2)], [200, 429])
        self.now = 120
        self.assertIn("tomorrow", json.loads(self.ask("/api/speak", b'{"text": "Hi"}')[1])["error"])
        self.assertEqual(self.ask("/api/chat", b'{"messages": [{"role": "user", "text": "Hi"}]}')[0], 200)
        self.now = 86400
        self.assertEqual(self.speak(), 200)

    def test_a_kept_line_does_not_count(self):
        self.server.RequestHandlerClass.keywords["voice"].kept[LINE] = [{"audio": "", "format": "file", "mouths": []}]
        for _ in range(5):
            self.assertEqual(self.ask("/api/speak", json.dumps({"text": LINE, "keep": True}).encode())[0], 200)
        self.assertEqual(self.public.counts, {})

    def test_settings(self):
        with patch.dict("os.environ", {"RAILWAY_PUBLIC_DOMAIN": "a.example", "APP_PASSWORD": "short"}, clear=True):
            with self.assertRaises(ValueError):
                Public.from_env(Path("missing"))
        with patch.dict("os.environ", {}, clear=True):
            self.assertIsNone(Public.from_env(Path("missing")))


if __name__ == "__main__":
    unittest.main()
