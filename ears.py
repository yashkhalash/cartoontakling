"""Turns the child's recorded speech into text with Groq. The language is detected from the sound."""

import json
import re
import uuid
from urllib.error import HTTPError
from urllib.request import Request

from brain import SERVICES, explain
from voice import MAX_LETTERS, VoiceError, open_url

GROQ = SERVICES[0]
API = "https://api.groq.com/openai/v1/audio/transcriptions"
MODEL = "whisper-large-v3-turbo"  # told Gujarati from Hindi in our test, which whisper-large-v3 did not
KINDS = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "mp4", "audio/wav": "wav", "audio/mpeg": "mp3"}


def form(fields, name, data, kind):
    """A multipart form with one file. Gives the body and its content type."""
    edge = uuid.uuid4().hex
    parts = [f'--{edge}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items()]
    head = f'--{edge}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: {kind}\r\n\r\n'
    return b"".join([*parts, head.encode(), data, f"\r\n--{edge}--\r\n".encode()]), f"multipart/form-data; boundary={edge}"


# Words Whisper invents for noise and music, learned from video subtitles. Nobody says them to a cartoon.
INVENTED = re.compile(r"thank(s| you)( so much)? for watching|subtitles? (by|made)|amara\.org|(like and|please|don't forget to) subscribe", re.I)
POLITE = re.compile(r"\W*(thank you( very much)?|thanks|you|bye([\s-]bye)?|धन्यवाद|આભાર)\W*", re.I)  # may be real or invented


def is_speech(part):
    """False if Whisper doubts that this part is speech, so it is probably noise."""
    noise, sure, text = part.get("no_speech_prob", 0), part.get("avg_logprob", 0), part["text"]
    if noise >= 0.6 or sure < -1.5 or (noise > 0.3 and sure < -1) or part.get("compression_ratio", 1) > 2.8:
        return False
    return not INVENTED.search(text) and not (POLITE.fullmatch(text) and (noise > 0.25 or sure < -0.7))


class Ears:
    def __init__(self, key="", send=open_url):
        self.key, self.send = key, send

    def hear(self, sound, kind):
        """Gives {"text", "language"}. The text is empty when nobody spoke."""
        if kind not in KINDS or not sound:
            raise VoiceError("The recording could not be read. Type instead.", 400)
        if not self.key:
            raise VoiceError("I cannot hear yet. Add your Groq key, or type instead.", 400)
        body, content_type = form({"model": MODEL, "response_format": "verbose_json", "temperature": "0"}, f"speech.{KINDS[kind]}", sound, kind)
        try:
            request = Request(API, body, {
                "Content-Type": content_type, "Authorization": f"Bearer {self.key}", "User-Agent": "cartoon-chat/1.0",
            })
            with self.send(request, timeout=20) as reply:
                heard = json.load(reply)
            # Whisper invents words such as "Thank you" for noise, so drop the parts it doubts are speech.
            parts = heard.get("segments") or []
            spoken = [p["text"] for p in parts if is_speech(p)] if parts else [heard["text"]]
            text = " ".join("".join(spoken).split())[:MAX_LETTERS]
            return {"text": text, "language": str(heard.get("language") or "").title()}
        except HTTPError as error:
            with error:
                if error.code == 400:
                    return {"text": "", "language": ""}  # too short or not a sound
                raise explain(GROQ, error) from None
        except TimeoutError:
            raise VoiceError("Groq took too long to listen. Try again.") from None
        except OSError:
            raise VoiceError("Cannot reach Groq. Check your internet connection.") from None
        except Exception:
            raise VoiceError("Groq sent an answer this app cannot read. Try again.") from None
