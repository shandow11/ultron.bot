import base64
import httpx
from config import GEMINI_KEYS, GEMINI_MODEL, GROQ_API_KEY, GROQ_MODEL


async def _gemini(key, messages, system):
    contents = [{"role": "model" if m["role"] == "assistant" else "user",
                 "parts": [{"text": m["content"]}]} for m in messages]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            url,
            headers={"x-goog-api-key": key},
            json={"systemInstruction": {"parts": [{"text": system}]}, "contents": contents},
        )
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]


async def _groq(messages, system):
    body = {"model": GROQ_MODEL,
            "messages": [{"role": "system", "content": system}] + messages}
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
            json=body,
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]


def _code(e):
    resp = getattr(e, "response", None)
    return str(resp.status_code) if resp is not None else type(e).__name__


async def complete(messages, system, preferred="gemini"):
    """Returns (provider_label, reply). Tries the preferred provider first, then the other."""
    errors = []
    order = ["gemini", "groq"] if preferred == "gemini" else ["groq", "gemini"]
    for provider in order:
        if provider == "gemini":
            for i, key in enumerate(GEMINI_KEYS, 1):
                try:
                    reply = await _gemini(key, messages, system)
                    return f"gemini-key{i}", reply.strip()
                except Exception as e:
                    errors.append(f"gemini-key{i}:{_code(e)}")
        elif GROQ_API_KEY:
            try:
                reply = await _groq(messages, system)
                return "groq", reply.strip()
            except Exception as e:
                errors.append(f"groq:{_code(e)}")
    raise RuntimeError("; ".join(errors) or "no brain key configured")


async def describe_image(image_bytes, mime, prompt):
    body = {"contents": [{"parts": [
        {"text": prompt},
        {"inline_data": {"mime_type": mime, "data": base64.b64encode(image_bytes).decode()}},
    ]}]}
    errors = []
    for i, key in enumerate(GEMINI_KEYS, 1):
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                r = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
                    headers={"x-goog-api-key": key}, json=body)
                r.raise_for_status()
                return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        except Exception as e:
            errors.append(f"gemini-key{i}:{_code(e)}")
    raise RuntimeError("; ".join(errors) or "no Gemini key configured")
