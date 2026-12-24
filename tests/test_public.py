"""The rules for running on the internet: address and spending limits."""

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


LINE = "Can you jump like a frog? Hop, hop, hop!"  # one of the lines in web/app.js


class PublicTest(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.public = Public("elvo.example", daily=3, per_minute=2, clock=lambda: self.now)
        self.server = make_server(0, public=self.public)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        quiet = patch.object(Handler, "log_message")
        quiet.start(); self.addCleanup(quiet.stop)

    def ask(self, path, data=None, host="elvo.example", method=None):
        headers = {"Host": host, "Content-Type": "application/json"}
        try:
            with urlopen(Request(f"http://127.0.0.1:{self.server.server_port}{path}", data, headers, method=method)) as reply:
                return reply.status, reply.read()
        except HTTPError as error:
            with error:
                return error.code, error.read()

    def speak(self, **options):
        return self.ask("/api/speak", b'{"text": "Hi"}', **options)[0]

    def test_no_password_is_asked(self):
        for path in ("/health", "/", "/app.js", "/api/status"):
            self.assertEqual(self.ask(path)[0], 200)
        self.assertEqual(self.ask("/", method="HEAD")[0], 200)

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
        with patch.dict("os.environ", {"RAILWAY_PUBLIC_DOMAIN": "A.example", "DAILY_LIMIT": "0"}, clear=True):
            with self.assertRaises(ValueError):
                Public.from_env(Path("missing"))
        with patch.dict("os.environ", {"RAILWAY_PUBLIC_DOMAIN": "A.example"}, clear=True):
            self.assertEqual(Public.from_env(Path("missing")).domain, "a.example")
        with patch.dict("os.environ", {}, clear=True):
            self.assertIsNone(Public.from_env(Path("missing")))


if __name__ == "__main__":
    unittest.main()
