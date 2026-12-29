"""Run with: python -m unittest discover tests"""

import gzip
import os
import re
import socket
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import EARLY, WEB, make_server, riva_animation


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.server = make_server(0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.address = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def test_files_have_the_right_type(self):
        for path, kind in {
            "/": "text/html", "/app.js": "text/javascript", "/character.js": "text/javascript",
            "/rive/rive.js": "text/javascript", "/rive/rive.wasm": "application/wasm", "/character.riv": "application/octet-stream",
            "/blender/character3d.js": "text/javascript", "/blender/mascot.js": "text/javascript", "/blender/mascot.glb": "model/gltf-binary", "/blender/mascot_clips.json": "application/json",
            "/elvo/character3d.js": "text/javascript", "/elvo/elvo_mascot_static.glb": "model/gltf-binary",
        }.items():
            with self.subTest(path), urlopen(self.address + path) as reply:
                self.assertEqual(reply.headers.get_content_type(), kind)

    def test_riva_animation_setting(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ):
            os.environ.pop("RIVA_ANIMATION", None)
            path = Path(folder) / ".env"
            self.assertIsNone(riva_animation(path))
            for line, value in {"RIVA_ANIMATION=true": True, "RIVA_ANIMATION = false": False, "RIVA_ANIMATION='True'": True, "RIVA_ANIMATION=": None, "RIVA_ANIMATION=maybe": None}.items():
                with self.subTest(line):
                    path.write_text(line, "utf-8")
                    self.assertIs(riva_animation(path), value)
            os.environ["RIVA_ANIMATION"] = "true"  # the setting of an online host wins
            self.assertIs(riva_animation(path), True)

    def test_big_files_are_compressed(self):
        ask = lambda **headers: urlopen(Request(self.address + "/blender/mascot.glb", headers={name.replace("_", "-"): value for name, value in headers.items()}))
        whole = (WEB / "blender/mascot.glb").read_bytes()
        with ask() as reply:  # a browser that cannot unpack gets the file as it is
            self.assertIsNone(reply.headers["Content-Encoding"])
            self.assertEqual(reply.read(), whole)
        with ask(Accept_Encoding="gzip, deflate, br") as reply:
            self.assertEqual((reply.headers["Content-Encoding"], reply.headers.get_content_type()), ("gzip", "model/gltf-binary"))
            body, changed = reply.read(), reply.headers["Last-Modified"]
        self.assertEqual(gzip.decompress(body), whole)
        self.assertLess(len(body), len(whole) / 2)
        with self.assertRaises(HTTPError) as caught:  # not sent again on the next visit
            ask(Accept_Encoding="gzip", If_Modified_Since=changed)
        self.assertEqual(caught.exception.code, 304)
        caught.exception.close()
        for path in ("/../server.py", "/%2e%2e/phrases.json", "/none.js"):
            with self.subTest(path), self.assertRaises(HTTPError) as caught:
                urlopen(Request(self.address + path, headers={"Accept-Encoding": "gzip"}))
            self.assertEqual(caught.exception.code, 404)
            caught.exception.close()

    def test_page_names_the_files_of_its_character(self):
        for value, name in (("false", "blender"), ("true", "rive")):
            with self.subTest(name), patch.dict(os.environ, RIVA_ANIMATION=value), urlopen(self.address + "/") as reply:
                files = re.findall(r"<([^>]+)>; rel=preload", reply.headers["Link"])
                self.assertEqual(files, list(EARLY[name]))
                for file in files:
                    self.assertTrue((WEB / file).is_file(), file)
        with urlopen(self.address + "/app.js") as reply:
            self.assertIsNone(reply.headers["Link"])

    def test_many_visitors_at_once(self):
        visitors = []
        self.addCleanup(lambda: [visitor.close() for visitor in visitors])
        self.server.shutdown()  # nobody is served yet, so all of them wait
        for _ in range(100):
            visitors.append(socket.create_connection(self.server.server_address, timeout=2))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        for visitor in visitors:
            visitor.sendall(b"GET /health HTTP/1.0\r\n\r\n")
        for visitor in visitors:
            self.assertIn(b" 200 ", visitor.recv(100))

    def test_character_is_a_rive_file(self):
        with urlopen(self.address + "/character.riv") as reply:
            self.assertEqual(reply.read(4), b"RIVE")


if __name__ == "__main__":
    unittest.main()
