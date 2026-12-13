"""WhatsApp Cloud API (official Meta API). Only people who opted in are messaged."""
import hashlib
import hmac

import httpx

from ..config import settings

GRAPH = "https://graph.facebook.com/v21.0"


def connected() -> bool:
    return bool(settings.WHATSAPP_TOKEN and settings.WHATSAPP_PHONE_ID)


def send_text(to_phone: str, text: str) -> str:
    """Returns 'sent', 'not_connected' or 'failed'."""
    if not connected() or settings.TESTING:
        return "not_connected"
    digits = "".join(ch for ch in to_phone if ch.isdigit())
    if len(digits) == 10:
        digits = "91" + digits
    try:
        r = httpx.post(
            f"{GRAPH}/{settings.WHATSAPP_PHONE_ID}/messages",
            headers={"Authorization": f"Bearer {settings.WHATSAPP_TOKEN}"},
            json={"messaging_product": "whatsapp", "to": digits, "type": "text", "text": {"body": text[:4000]}},
            timeout=15,
        )
        return "sent" if r.status_code < 300 else "failed"
    except httpx.HTTPError:
        return "failed"


def valid_signature(raw_body: bytes, header: str | None) -> bool:
    """Checks Meta's X-Hub-Signature-256 so nobody can fake incoming WhatsApp messages."""
    if not settings.WHATSAPP_APP_SECRET:
        return False
    if not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(settings.WHATSAPP_APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header[7:])
