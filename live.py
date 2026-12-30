"""Listening while the child still speaks. The sound goes to Inworld piece by piece, so the words are ready about 0.3 seconds
after the last piece, instead of more than a second. This is a small WebSocket client, so no packages are needed."""

import base64
import json
import os
import queue
import struct
import threading
from http.client import HTTPSConnection
from urllib.request import getproxies

from voice import VoiceError, fastest_connection

HOST, PATH = "api.inworld.ai", "/stt/v1/transcribe:streamBidirectional"
FORGOTTEN = 20  # seconds without a new piece, after which the page has gone away
ANSWER = 5  # seconds to wait for the words after the last piece. Then the whole sound is sent the usual way


def frame(kind, data):
    """One WebSocket message. Those of a client must be masked."""
    size, mask = len(data), os.urandom(4)
    head = bytes([0x80 | size]) if size < 126 else b"\xfe" + struct.pack(">H", size) if size < 65536 else b"\xff" + struct.pack(">Q", size)
    pattern = (mask * (size // 4 + 1))[:size]
    masked = (int.from_bytes(data, "big") ^ int.from_bytes(pattern, "big")).to_bytes(size, "big")
    return bytes([0x80 | kind]) + head + mask + masked


def messages(file):
    """The messages of the server as (kind, data), until it closes the connection."""
    def read(size):
        data = file.read(size)
        if len(data) < size:
            raise EOFError
        return data
    kind, whole = 0, b""
    while True:
        first, size = read(2)
        size &= 127
        if size > 125:
            size = int.from_bytes(read(2 if size == 126 else 8), "big")
        data = read(size)
        if first & 15 >= 8:  # ping or close, which may come between the parts of a message
            yield first & 15, data
            continue
        kind, whole = first & 15 or kind, whole + data
        if first & 0x80:
            yield kind, whole
            whole = b""


class Live:
    """What one child says, sent on while it is spoken: add() for each piece, then finish() for the words."""

    def __init__(self, key, model, rate, language=None, connect=HTTPSConnection):
        self.key, self.connect, self.rate, self.sound = key, connect, rate, b""
        self.config = {"modelId": model, "audioEncoding": "LINEAR16", "sampleRateHertz": rate, "numberOfChannels": 1,
                       "inworldSttV1Config": {"vadThreshold": 0}} | ({"language": language} if language else {})  # 0: the page decides when the child has finished
        self.pieces, self.done, self.text = queue.Queue(), threading.Event(), None
        threading.Thread(target=self._run, daemon=True).start()

    def add(self, sound):
        self.sound += sound
        self.pieces.put(sound)

    def finish(self):
        """The words, "" when there were none. Raises VoiceError when it did not work."""
        self.pieces.put(None)
        if not self.done.wait(ANSWER) or self.text is None:
            self.pieces.put(False)
            raise VoiceError("The live listening did not answer.")
        return self.text

    def cancel(self):
        self.pieces.put(False)

    def _run(self):
        connection = None
        try:
            if "https" in getproxies():
                raise OSError("a proxy is used")
            connection = fastest_connection(HOST, self.connect)
            self.text = self._talk(connection.sock)
        except Exception as error:  # finish() tells it, and the whole sound is sent the usual way. Nothing of the service is shown
            print(f"The live listening stopped: {type(error).__name__}")
        finally:
            self.done.set()
            if connection:
                connection.close()

    def _talk(self, sock):
        sock.settimeout(ANSWER)
        nonce = base64.b64encode(os.urandom(16)).decode()
        sock.sendall((f"GET {PATH} HTTP/1.1\r\nHost: {HOST}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Version: 13\r\n"
                      f"Sec-WebSocket-Key: {nonce}\r\nAuthorization: Basic {self.key}\r\n\r\n").encode())
        with sock.makefile("rb") as file:
            if b" 101 " not in file.readline():
                raise OSError("refused")
            while file.readline().strip():
                pass
            say = lambda data: sock.sendall(frame(1, json.dumps(data).encode()))
            say({"transcribeConfig": self.config})
            while (piece := self.pieces.get(timeout=FORGOTTEN)) is not None:
                if piece is False:
                    return None  # the child went on talking, or the call ended
                if piece:
                    say({"audioChunk": {"content": base64.b64encode(piece).decode()}})
            say({"closeStream": {}})
            words = []
            for kind, data in messages(file):
                if kind == 8:
                    raise EOFError
                if kind == 9:
                    sock.sendall(frame(10, data))
                if kind not in (1, 2):
                    continue
                message = json.loads(data)
                if message.get("error"):
                    raise OSError("an error message")
                result = message.get("result") or {}
                heard = result.get("transcription") or {}
                if heard.get("isFinal"):
                    words.append(heard.get("transcript") or "")
                if "usage" in result or heard.get("isFinal") and words[-1]:  # vadThreshold 0: everything is one turn
                    return " ".join(words)
