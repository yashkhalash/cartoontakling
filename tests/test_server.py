"""Run with: python -m unittest discover tests"""

import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import make_server, riva_animation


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

    def test_character_is_a_rive_file(self):
        with urlopen(self.address + "/character.riv") as reply:
            self.assertEqual(reply.read(4), b"RIVE")


if __name__ == "__main__":
    unittest.main()
