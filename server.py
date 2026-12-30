"""Milestone 3: a live call with the cartoon character. Needs only Python, no packages. Runs without keys too."""

import base64
import gzip
import hmac
import io
import json
import os
import sys
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from brain import MOODS, Brain
from ears import DEFAULT, GROQ, KINDS, Ears
from voice import MAX_LETTERS, RECORDED, ROOT, Voice, VoiceError, read_env

WEB = Path(__file__).resolve().parent / "web"
MAX_BODY = 20_000
MAX_SOUND = 2_000_000
LIVE = "audio/pcm"  # a piece of what a child is still saying
PACKED = {".glb", ".js", ".json", ".riv", ".wasm"}  # files that get much smaller when they are sent compressed
# What each character needs, so the browser can fetch all of it at once instead of finding one file after another.
MODULE, SCRIPT, DATA = "as=script; crossorigin", "as=script", "as=fetch; crossorigin"
EARLY = {
    "blender": {
        "blender/mascot.glb": DATA, "blender/mascot_clips.json": DATA, "blender/character3d.js": MODULE, "blender/mascot.js": MODULE,
        "elvo/three/three.module.min.js": MODULE, "elvo/three/three.core.min.js": MODULE,
        "elvo/three/loaders/GLTFLoader.js": MODULE, "elvo/three/utils/BufferGeometryUtils.js": MODULE,
    },
    "rive": {"rive/rive.js": SCRIPT, "rive/rive.wasm": DATA, "character.riv": DATA},
}


class Public:
    """The rules when the app is on the internet: its address, one shared password, and limits on spending.
    The counts are kept in memory, so a restart sets them back to zero."""

    def __init__(self, domain, password, daily=500, per_minute=40, clock=time.time):
        if len(password) < 12:
            raise ValueError("Set APP_PASSWORD to 12 or more characters before putting the app online.")
        if daily < 1:
            raise ValueError("DAILY_LIMIT must be 1 or more.")
        self.domain, self.password = domain.lower(), password.encode()
        self.daily, self.per_minute, self.clock = daily, per_minute, clock
        self.lock, self.counts = threading.Lock(), {}

    @classmethod
    def from_env(cls, path=ROOT / ".env"):
        """None when there is no domain: then the app only works on this computer."""
        values = read_env(path)
        get = lambda name, other="": os.getenv(name) or values.get(name) or other
        domain = get("APP_DOMAIN", os.getenv("RENDER_EXTERNAL_HOSTNAME") or os.getenv("RAILWAY_PUBLIC_DOMAIN", ""))
        return cls(domain, get("APP_PASSWORD"), int(get("DAILY_LIMIT", "500"))) if domain else None

    def knows(self, header):
        """True if the browser sent the right password. Any user name will do."""
        try:
            kind, _, code = header.partition(" ")
            password = base64.b64decode(code, validate=True).partition(b":")[2]
        except ValueError:
            return False
        return kind.lower() == "basic" and hmac.compare_digest(password, self.password)

    def spend(self, path):
        """Counts one paid request. Gives the reason if there may be no more."""
        now = self.clock()
        with self.lock:
            for seconds, most, problem in (
                (86400, self.daily, "That is all for today. Please come back tomorrow."),
                (60, self.per_minute, "I need a little rest. Wait a minute, then try again."),
            ):
                period, used = self.counts.get((path, seconds), (None, 0))
                if period == now // seconds and used >= most:
                    return problem
            for seconds in (86400, 60):
                period, used = self.counts.get((path, seconds), (None, 0))
                self.counts[path, seconds] = (now // seconds, used + 1 if period == now // seconds else 1)
        return None


def is_fixed(text):
    """True for a line that is written in our own files, so strangers cannot have their own words saved."""
    return " ".join(text.split()) in RECORDED


def riva_animation(path=ROOT / ".env"):
    """RIVA_ANIMATION in .env: True means only the Rive character, False only the Blender one, None that the page asks.
    It is read for each visit, so a change needs only a reload of the page."""
    value = os.getenv("RIVA_ANIMATION") or read_env(path).get("RIVA_ANIMATION", "")
    return {"true": True, "false": False}.get(value.strip().lower())


packed, packing = {}, threading.Lock()


def pack(path):
    """The file compressed. It is kept in memory, so this is done once for each version of the file."""
    with packing:
        changed = path.stat().st_mtime_ns
        if packed.get(path, (None,))[0] != changed:
            packed[path] = changed, gzip.compress(path.read_bytes(), 6)
        return packed[path][1]


def early_files():
    """The files of the character that the home page shows first."""
    return EARLY["blender" if riva_animation() is False else "rive"]


class Handler(SimpleHTTPRequestHandler):
    timeout = 60  # seconds without any data, so a stuck visitor does not hold the server
    # Set here because Windows can report the wrong type for some of these.
    extensions_map = SimpleHTTPRequestHandler.extensions_map | {
        ".js": "text/javascript",
        ".wasm": "application/wasm",
        ".riv": "application/octet-stream",
        ".glb": "model/gltf-binary",
        ".webmanifest": "application/manifest+json",
    }

    def __init__(self, *args, voice, brain, ears, public=None, **kwargs):
        self.public = public
        self.voice, self.brain, self.ears = voice, brain, ears
        super().__init__(*args, **kwargs)

    def send_response(self, code, message=None):
        super().send_response(code, message)
        if code in (200, 304) and self.command == "GET" and self.path.partition("?")[0] in ("/", "/index.html"):
            self.send_header("Link", ", ".join(f"<{file}>; rel=preload; {kind}" for file, kind in early_files().items()))

    def end_headers(self):
        # The browser asks each time if a file has changed, so it never mixes old and new files of the page.
        if self.command in ("GET", "HEAD") and not self.path.startswith("/api/"):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def send_head(self):
        """Sends the big files compressed when the browser can read that. Everything else goes the usual way."""
        path = Path(self.translate_path(self.path))
        coding = self.headers.get("Accept-Encoding", "").lower().replace(" ", "").split(",")
        if path.suffix not in PACKED or "gzip" not in coding or not path.is_file():
            return super().send_head()
        changed = self.date_time_string(path.stat().st_mtime)
        same = self.headers.get("If-Modified-Since") == changed  # the browser still has this version
        body = b"" if same else pack(path)
        self.send_response(304 if same else 200)
        if not same:
            self.send_header("Content-Type", self.guess_type(str(path)))
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(body)))
        self.send_header("Vary", "Accept-Encoding")
        self.send_header("Last-Modified", changed)
        self.end_headers()
        return None if same else io.BytesIO(body)

    def locked(self):
        """Asks for the password and gives True if the visitor has not sent it."""
        if not self.public or self.public.knows(self.headers.get("Authorization", "")):
            return False
        self.close_connection = True
        self.reply(401, {"error": "Reload the page and enter the password."}, {"WWW-Authenticate": 'Basic realm="Elvo", charset="UTF-8"'})
        return True

    def do_HEAD(self):
        if not self.locked():
            super().do_HEAD()

    def do_GET(self):
        if self.path == "/health":  # the host asks this to see that the app is running
            return self.reply(200, {"ok": True})
        if self.locked():
            return
        if self.path == "/api/status":
            self.reply(200, {"demo": self.voice.demo, "chat_demo": self.brain.demo, "max": MAX_LETTERS, "voice": self.voice.speaker.company, "letters": self.voice.letters, "riva_animation": riva_animation(), "languages": self.ears.languages, "live": bool(self.ears.inworld_key)})
        else:
            super().do_GET()

    def do_POST(self):
        if self.locked():
            return
        routes = {
            "/api/speak": lambda data, keep: self.voice.speak(data["text"], keep, data.get("mood") if data.get("mood") in MOODS else "happy"),
            "/api/chat": lambda data: self.brain.reply(data["messages"], data.get("language")),
        }
        listening = self.path == "/api/listen"
        if self.path not in routes and not listening:
            return self.reply(404, {"error": "Not found."})
        # Other websites must not be able to spend the credits: they cannot send JSON or sound here
        # without the browser asking first, and they cannot pretend to be this address.
        host = self.headers.get("Host", "").rsplit(":", 1)[0].lower()
        if host not in ([self.public.domain] if self.public else ["localhost", "127.0.0.1"]) or self.headers.get_content_type() not in ((*KINDS, LIVE) if listening else ["application/json"]):
            return self.reply(403, {"error": "Not allowed."})
        try:
            size = int(self.headers.get("Content-Length", ""))
            if not 0 <= size <= (MAX_SOUND if listening else MAX_BODY):
                raise ValueError
            data = self.rfile.read(size)
            if listening and self.headers.get_content_type() == LIVE:
                name, part, rate = self.headers.get("X-Talk", ""), int(self.headers.get("X-Part", "")), int(self.headers.get("X-Rate", ""))
                if not 16 <= len(name) <= 64 or part < 0:
                    raise ValueError
                if part == 0 and (problem := self.over_limit()):  # the pieces of one talk count as one request
                    return self.reply(429, {"error": problem})
                return self.answer(lambda: self.ears.live(name, part, data, rate, self.headers.get("X-Language", ""), self.headers.get("X-Only"), self.headers.get("X-End", "")))
            if listening:
                if problem := self.over_limit():
                    return self.reply(429, {"error": problem})
                return self.answer(lambda: self.ears.hear(data, self.headers.get_content_type(), self.headers.get("X-Language", ""), self.headers.get("X-Only")))
            data = json.loads(data)
            name, kind = ("text", str) if self.path == "/api/speak" else ("messages", list)
            if not isinstance(data[name], kind):
                raise TypeError
        except (ValueError, KeyError, TypeError):
            return self.reply(400, {"error": "The text could not be read."})
        keep = self.path == "/api/speak" and data.get("keep") is True and is_fixed(data["text"])
        if not (keep and self.voice.has(data["text"])):  # a kept line costs nothing
            if problem := self.over_limit():
                return self.reply(429, {"error": problem})
        if self.path == "/api/speak":
            return self.stream(routes[self.path](data, keep), keep)
        self.answer(lambda: routes[self.path](data))

    def over_limit(self):
        return self.public and self.public.spend(self.path)

    def stream(self, pieces, keep=False):
        """Sends each piece of speech as one line of JSON, as soon as it is ready."""
        try:
            first = next(pieces)
        except VoiceError as error:
            self.log_message("%s", error)
            return self.reply(error.status, {"error": str(error)})
        send = lambda data: self.wfile.write(json.dumps(data).encode() + b"\n")
        self.close_connection = True
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Cache-Control", "no-store")
        try:
            self.end_headers()
            send(first)
            try:
                for piece in pieces:
                    send(piece)
            except VoiceError as error:
                self.log_message("%s", error)
                send({"error": str(error)})
        except ConnectionError:
            if keep:  # the child skipped it, but the line is paid for: get the rest for next time
                try:
                    for _ in pieces:
                        pass
                except VoiceError as error:
                    self.log_message("%s", error)

    def answer(self, work):
        try:
            self.reply(200, work())
        except VoiceError as error:
            self.log_message("%s", error)
            self.reply(error.status, {"error": str(error)})

    def reply(self, status, data, headers={}):
        body = json.dumps(data).encode()
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for name, value in headers.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)
        except ConnectionError:
            self.close_connection = True  # Stop was pressed before the answer came


class Server(ThreadingHTTPServer):
    # New connections that may wait. Python's own number is 5: when many visitors came at once, the others were dropped and got stuck.
    request_queue_size = 1024


def make_server(port, voice=None, brain=None, ears=None, public=None):
    return Server(("0.0.0.0" if public else "127.0.0.1", port), partial(Handler, directory=WEB, voice=voice or Voice(), brain=brain or Brain(), ears=ears or Ears(), public=public))


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    try:
        public, voice, brain = Public.from_env(), Voice.from_env(), Brain.from_env()
        setting = lambda name: os.getenv(name) or read_env(ROOT / ".env").get(name, "")
        languages = tuple(code.strip().lower() for code in setting("APP_LANGUAGES").split(",") if code.strip()) or DEFAULT
        # Who listens does not depend on who speaks. Groq is the backup of both.
        eleven = setting("ELEVEN_LISTENING").strip().lower()
        if eleven not in ("true", "false", ""):
            raise ValueError("ELEVEN_LISTENING must be true or false.")
        inworld = setting("INWORLD_API_KEY") if eleven == "false" else ""
        if eleven == "false" and not inworld:
            raise ValueError("ELEVEN_LISTENING=false needs INWORLD_API_KEY.")
        ears = Ears(next((key for service, key in brain.services if service is GROQ), ""), scribe_key=setting("ELEVENLABS_API_KEY"), languages=languages, inworld_key=inworld)
    except ValueError as error:
        sys.exit(f"Not started. {error}")
    with make_server(port, voice, brain, ears, public) as server:
        print(f"Demo mode: add your {voice.speaker.company} key to .env for a real voice." if voice.demo else f"Voice: {voice.speaker.company}, {voice.speaker.model}.")
        print(f"Listening: {'Inworld' if ears.inworld_key else 'ElevenLabs' if ears.scribe_key else 'Groq' if ears.key else 'no key'}.")
        print("Demo chat: add your Groq key to .env for real answers." if brain.demo else f"Chat replies: {', then '.join(brain.names)}.")
        print(f"Online at https://{public.domain}, with a password." if public else f"Open http://localhost:{port} in your browser. Press Ctrl+C to stop.")
        # Compressed now, so the first child does not wait for it.
        threading.Thread(target=lambda: [pack(WEB / file) for file in early_files()], daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Stopped.")
