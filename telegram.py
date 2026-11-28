import httpx
from config import TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, TELEGRAM_WEBHOOK_SECRET


def send(text):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram not configured")
        return
    try:
        r = httpx.post(
            f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
            json={"chat_id": TELEGRAM_CHAT_ID, "text": text[:4000]},
            timeout=10,
        )
        r.raise_for_status()
    except Exception as e:
        print(f"Telegram send failed: {type(e).__name__}")


def set_webhook(url):
    r = httpx.post(
        f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/setWebhook",
        json={"url": url, "secret_token": TELEGRAM_WEBHOOK_SECRET,
              "allowed_updates": ["message"]},
        timeout=10,
    )
    r.raise_for_status()
    return r.json()
