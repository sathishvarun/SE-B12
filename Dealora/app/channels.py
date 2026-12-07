"""WhatsApp (Meta Cloud API) and Telegram (Bot API) sending. Keys come from .env via set-keys.sh."""
import re

import httpx

from . import config


def whatsapp(phone, text):
    if not config.whatsapp_ready():
        return False, "Not sent: WhatsApp is not set up yet (admin → Setup → Connections)."
    num = re.sub(r"\D", "", phone or "")
    if len(num) == 10:
        num = "91" + num
    if len(num) < 11:
        return False, "Not sent: no valid phone number (add country code)."
    ver = config.get("WHATSAPP_API_VERSION", "v21.0")
    r = httpx.post(f"https://graph.facebook.com/{ver}/{config.get('WHATSAPP_PHONE_ID')}/messages",
                   headers={"Authorization": f"Bearer {config.get('WHATSAPP_TOKEN')}"},
                   json={"messaging_product": "whatsapp", "to": num, "type": "text", "text": {"body": text}},
                   timeout=20)
    if r.status_code == 200:
        return True, f"Sent to +{num}"
    return False, f"WhatsApp refused: {r.status_code} {r.text[:160]}"


def telegram(chat_id, text):
    if not config.telegram_ready():
        return False, "Not sent: Telegram is not set up yet (admin → Setup → Connections)."
    if not chat_id:
        return False, "Not sent: add the person's Telegram chat ID on the record first."
    r = httpx.post(f"https://api.telegram.org/bot{config.get('TELEGRAM_BOT_TOKEN')}/sendMessage",
                   json={"chat_id": chat_id, "text": text}, timeout=20)
    if r.status_code == 200 and r.json().get("ok"):
        return True, "Sent on Telegram"
    return False, f"Telegram refused: {r.status_code} {r.text[:160]}"
