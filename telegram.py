import httpx
from config import TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, TELEGRAM_WEBHOOK_SECRET

API = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
FILE_API = f"https://api.telegram.org/file/bot{TELEGRAM_TOKEN}"


def send(text):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram not configured")
        return
    try:
        r = httpx.post(f"{API}/sendMessage",
                       json={"chat_id": TELEGRAM_CHAT_ID, "text": text[:4000]}, timeout=10)
        r.raise_for_status()
    except Exception as e:
        print(f"Telegram send failed: {type(e).__name__}")


def send_voice(audio: bytes) -> bool:
    """Sends MP3 audio as a Telegram voice note. Returns False so the caller can fall back to text."""
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID or not audio:
        return False
    try:
        r = httpx.post(f"{API}/sendVoice", data={"chat_id": TELEGRAM_CHAT_ID},
                       files={"voice": ("reply.mp3", audio, "audio/mpeg")}, timeout=30)
        r.raise_for_status()
        return True
    except Exception as e:
        print(f"Telegram voice send failed: {type(e).__name__}")
        return False


def download_file(file_id: str) -> bytes:
    """Downloads a file sent to the bot, such as a voice note. Returns b"" on failure."""
    try:
        info = httpx.get(f"{API}/getFile", params={"file_id": file_id}, timeout=10)
        info.raise_for_status()
        path = info.json()["result"]["file_path"]
        r = httpx.get(f"{FILE_API}/{path}", timeout=30)
        r.raise_for_status()
        return r.content
    except Exception as e:
        print(f"Telegram download failed: {type(e).__name__}")
        return b""


def set_webhook(url):
    r = httpx.post(f"{API}/setWebhook",
                   json={"url": url, "secret_token": TELEGRAM_WEBHOOK_SECRET,
                         "allowed_updates": ["message"]}, timeout=10)
    r.raise_for_status()
    return r.json()
