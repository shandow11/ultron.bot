import httpx
from config import GROQ_API_KEY


async def transcribe(audio: bytes, filename: str = "voice.ogg", mime: str = "audio/ogg") -> str:
    """Turns speech into text with Groq's free Whisper model. Returns "" on failure."""
    if not GROQ_API_KEY or not audio:
        return ""
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                "https://api.groq.com/openai/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
                files={"file": (filename, audio, mime)},
                data={"model": "whisper-large-v3-turbo"},
            )
            r.raise_for_status()
            return r.json().get("text", "").strip()
    except Exception as e:
        print(f"Transcription failed: {type(e).__name__}")
        return ""
