import edge_tts

VOICE = "en-ZA-LeahNeural"  # South African English, female
RATE = "+15%"               # faster, still clear
PITCH = "+0Hz"              # normal pitch
MAX_CHARS = 1500


async def synthesize(text: str) -> bytes:
    """Returns MP3 audio, or empty bytes if the voice service fails."""
    if not text.strip():
        return b""
    try:
        communicate = edge_tts.Communicate(text[:MAX_CHARS], VOICE, rate=RATE, pitch=PITCH)
        audio = bytearray()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio.extend(chunk["data"])
        return bytes(audio)
    except Exception as e:
        print(f"Voice synthesis failed: {type(e).__name__}")
        return b""
