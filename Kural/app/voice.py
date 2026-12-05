"""Voice complaints: store the recording safely and turn speech into text.
LIVE mode transcribes with OpenAI (gpt-4o-mini-transcribe, falling back to whisper-1).
DEMO mode uses the text the citizen's browser recognised; if there is none, the petition goes to 'needs review'."""
from __future__ import annotations

import secrets
from pathlib import Path

from . import config

VOICE_DIR = config.DATA_DIR / "voice"
ALLOWED = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "m4a", "audio/x-m4a": "m4a", "audio/mpeg": "mp3",
           "audio/wav": "wav", "audio/x-wav": "wav", "audio/aac": "aac", "video/webm": "webm"}
MAX_BYTES = 6 * 1024 * 1024
LANG_HINT = {"ta": "ta", "en": "en", "hi": "hi"}
MAGIC = (b"\x1aE\xdf\xa3", b"OggS", b"RIFF", b"ID3", b"\xff\xf1", b"\xff\xf9", b"\xff\xfb", b"\xff\xf3")


def looks_like_audio(data: bytes) -> bool:
    return data[:4] in (m[:4] for m in MAGIC) or data.startswith(MAGIC) or data[4:8] == b"ftyp"


def save(data: bytes, content_type: str, ext_id: str) -> str:
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    ext = ALLOWED.get((content_type or "").split(";")[0].strip(), "webm")
    name = f"{ext_id}-{secrets.token_hex(4)}.{ext}"
    (VOICE_DIR / name).write_bytes(data)
    return name


def path_of(name: str) -> Path | None:
    p = (VOICE_DIR / name).resolve()
    return p if p.parent == VOICE_DIR.resolve() and p.exists() else None


def transcribe(name: str, lang: str = "") -> str:
    """Return the transcript, or '' if no AI key / the service failed."""
    if config.mode() != "live":
        return ""
    p = path_of(name)
    if not p:
        return ""
    try:
        from openai import OpenAI
        client = OpenAI(api_key=config.OPENAI_API_KEY, timeout=60)
        for model in ("gpt-4o-mini-transcribe", "whisper-1"):
            try:
                with p.open("rb") as f:
                    kw = {"model": model, "file": f}
                    if LANG_HINT.get(lang):
                        kw["language"] = LANG_HINT[lang]
                    r = client.audio.transcriptions.create(**kw)
                text = (getattr(r, "text", "") or "").strip()
                if text:
                    return text[:2000]
            except Exception:  # noqa: BLE001
                continue
    except Exception:  # noqa: BLE001
        return ""
    return ""
