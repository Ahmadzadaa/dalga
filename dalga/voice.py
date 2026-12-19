"""Read a demo reply aloud with ElevenLabs. Demo UI only: POST /chat never calls this.

The key lives only in the server environment (ELEVENLABS_API_KEY) and is never sent to the browser,
logged or stored. Without a key the feature is off and the UI hides its buttons.
"""
import hashlib
import json
import os
import re
import threading
import urllib.error
import urllib.request
from collections import OrderedDict

API = "https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_64"
DEFAULT_VOICES = "DZaip8UahF0Qri1FxU8M:Qadın,ocQBuvVZ5pyrWVLjoczx:Kişi"
MAX_TEXT = 900   # characters sent per request: one reply, not a document
_cache, _lock = OrderedDict(), threading.Lock()


def _key():
    return os.environ.get("ELEVENLABS_API_KEY", "").strip()


def voices():
    out = []
    for item in os.environ.get("ELEVENLABS_VOICES", DEFAULT_VOICES).split(","):
        vid, _, label = item.partition(":")
        if re.fullmatch(r"[A-Za-z0-9]{10,40}", vid.strip()):
            out.append({"id": vid.strip(), "label": (label or vid).strip()[:20]})
    return out


STT_API = "https://api.elevenlabs.io/v1/speech-to-text"
MAX_AUDIO = 2_500_000   # bytes: about a minute of browser Opus audio
AUDIO_TYPES = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "m4a", "audio/mpeg": "mp3", "audio/wav": "wav"}


OPENAI_STT_API = "https://api.openai.com/v1/audio/transcriptions"


def _openai_key():
    return os.environ.get("OPENAI_API_KEY", "").strip()


def config():
    scribe = bool(_key()) and os.environ.get("ELEVENLABS_STT", "1") != "0"
    return {"enabled": bool(_key()), "voices": voices() if _key() else [], "stt": bool(_openai_key()) or scribe}


def _multipart(url, headers, fields, audio, ext, mime, timeout):
    boundary = "dalga" + hashlib.sha256(audio[:64] + os.urandom(8)).hexdigest()[:24]
    body = b"".join(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
                    for k, v in fields.items())
    body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"voice.{ext}\"\r\n"
             f"Content-Type: {mime}\r\n\r\n".encode() + audio + f"\r\n--{boundary}--\r\n".encode())
    req = urllib.request.Request(url, body, {**headers, "Accept": "application/json",
                                             "Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            if res.status != 200:
                return None
            data = json.loads(res.read(1024 * 1024).decode("utf-8"))
    except (OSError, urllib.error.URLError, ValueError):
        return None   # never log the error body
    text = data.get("text") if isinstance(data, dict) else None
    if not isinstance(text, str):
        return None
    text = re.sub(r"\s+", " ", re.sub(r"\([^)]{0,40}\)", " ", text)).strip()   # drop "(musiqi)"-style tags
    return text[:300] or None


def transcribe(audio, mime):
    """Azerbaijani speech to text. OpenAI (gpt-4o-transcribe) when OPENAI_API_KEY is set, ElevenLabs Scribe
    otherwise or when OpenAI does not answer. Returns the text or None. Audio is not stored or logged."""
    mime = (mime or "").split(";")[0].strip().lower()
    ext = AUDIO_TYPES.get(mime)
    if not ext or not (1000 <= len(audio) <= MAX_AUDIO):
        return None
    if _openai_key():
        text = _multipart(OPENAI_STT_API, {"Authorization": "Bearer " + _openai_key()},
                          {"model": os.environ.get("OPENAI_STT_MODEL", "gpt-4o-transcribe"), "language": "az",
                           "response_format": "json",
                           "prompt": "Azərbaycan dili. Mobil operator: GB, MB, AZN, manat, paket, tarif, balans, pulqabı."},
                          audio, ext, mime, 15)
        if text:
            return text
    if _key() and os.environ.get("ELEVENLABS_STT", "1") != "0":
        return _multipart(STT_API, {"xi-api-key": _key()},
                          {"model_id": os.environ.get("ELEVENLABS_STT_MODEL", "scribe_v2"), "language_code": "az",
                           "tag_audio_events": "false"}, audio, ext, mime, 20)
    return None


def speech_text(text):
    """The reply as it should be heard: money in manat and qəpik, units in words, no symbols."""
    blocks = [b for b in text.split("\n\n") if b.strip()]
    latin = [b for b in blocks if not re.search(r"[\u0400-\u04ff]", b)]
    if latin and len(latin) < len(blocks):   # a reply in both scripts: read it once
        text = "\n\n".join(latin)
    elif not latin:
        from .cyrillic import _latin
        text = _latin(text)
    t = text.replace("\u2063", " ")
    t = re.sub(r"(\d+),00\s*AZN", r"\1 manat", t)
    t = re.sub(r"(\d+),(\d{2})\s*AZN", lambda m: f"{m[1]} manat {int(m[2])} qəpik", t)
    t = re.sub(r"\bAZN\b", "manat", t)
    t = re.sub(r"(\d)\s*GB\b", r"\1 giqabayt", t)
    t = re.sub(r"(\d)\s*MB\b", r"\1 meqabayt", t)
    t = re.sub(r"[•·]", ",", t)
    t = re.sub(r"[«»“”\"✓✗]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:MAX_TEXT]


def speak(text, voice):
    """MP3 bytes for the text, or None. Same text and voice are served from a small cache."""
    key = _key()
    if not key or voice not in {v["id"] for v in voices()}:
        return None
    spoken = speech_text(text)
    if not spoken:
        return None
    model = os.environ.get("ELEVENLABS_MODEL", "eleven_v3")
    tag = hashlib.sha256(f"{voice}\0{model}\0{spoken}".encode()).hexdigest()
    with _lock:
        if tag in _cache:
            _cache.move_to_end(tag)
            return _cache[tag]
    body = {"text": spoken, "model_id": model}
    if model == "eleven_v3":
        body["language_code"] = "az"
    req = urllib.request.Request(API.format(voice=voice), json.dumps(body).encode(),
                                 {"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            if res.status != 200 or "audio" not in res.headers.get("Content-Type", ""):
                return None
            audio = res.read(4 * 1024 * 1024)
    except (OSError, urllib.error.URLError, ValueError):
        return None   # never log the error body: it may echo request headers
    with _lock:
        _cache[tag] = audio
        while len(_cache) > 200:
            _cache.popitem(last=False)
    return audio
