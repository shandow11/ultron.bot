import os
from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel
from config import ALLOWED_ORIGINS, TELEGRAM_CHAT_ID, TELEGRAM_TOKEN, TELEGRAM_WEBHOOK_SECRET
from auth import require_token
from profiles import PROFILES
from transcribe import transcribe
from tts import synthesize
import agents
import feed
import files
import memory
import telegram

app = FastAPI(title="Erilia")
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS,
                   allow_methods=["*"], allow_headers=["*"])


class ChatIn(BaseModel):
    message: str
    agent: str = "prime"


class TaskIn(BaseModel):
    profile: str
    title: str


class SpeakIn(BaseModel):
    text: str


@app.on_event("startup")
def register_telegram_webhook():
    base = os.getenv("RENDER_EXTERNAL_URL")
    if not (base and TELEGRAM_TOKEN and TELEGRAM_WEBHOOK_SECRET):
        print("Telegram webhook not registered: missing settings")
        return
    try:
        telegram.set_webhook(f"{base}/telegram/webhook")
        print("Telegram webhook registered")
    except Exception as e:
        print(f"Telegram webhook failed: {type(e).__name__}")


@app.get("/api/health")
def health():
    return {"ok": True, "name": "Erilia"}


@app.get("/api/profiles", dependencies=[Depends(require_token)])
def profiles():
    return {"profiles": [{"id": k, "label": v["label"], "provider": v["provider"]}
                         for k, v in PROFILES.items()]}


@app.post("/api/chat", dependencies=[Depends(require_token)])
async def chat(body: ChatIn):
    text = body.message.strip()[:4000]
    if not text:
        raise HTTPException(status_code=400, detail="Empty message")
    feed.log(body.agent, f"Received: {text[:80]}")
    try:
        profile, reply = await agents.run(body.agent, text)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        feed.log("system", f"Error: {type(e).__name__}")
        raise HTTPException(status_code=503, detail="Brain unavailable")
    return {"reply": reply, "profile": profile}


@app.post("/api/speak", dependencies=[Depends(require_token)])
async def speak(body: SpeakIn):
    audio = await synthesize(body.text.strip())
    if not audio:
        raise HTTPException(status_code=503, detail="Voice unavailable")
    return Response(content=audio, media_type="audio/mpeg")


@app.post("/api/transcribe", dependencies=[Depends(require_token)])
async def transcribe_upload(file: UploadFile = File(...)):
    audio = await file.read()
    text = await transcribe(audio, filename=file.filename or "voice.webm",
                            mime=file.content_type or "audio/webm")
    return {"text": text}


@app.post("/api/files", dependencies=[Depends(require_token)])
async def upload_file(file: UploadFile = File(...), profile: str = "study"):
    if profile != "study":
        raise HTTPException(status_code=400, detail="Uploads go to the Study helper")
    data = await file.read()
    try:
        return await files.process_upload(profile, data, file.filename or "upload",
                                          file.content_type or "")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/feed", dependencies=[Depends(require_token)])
def get_feed():
    return {"events": memory.recent_events()}


@app.get("/api/memory/{profile}", dependencies=[Depends(require_token)])
def get_memory(profile: str):
    if profile not in PROFILES:
        raise HTTPException(status_code=404, detail="Unknown profile")
    return {"facts": memory.facts(profile), "tasks": memory.list_tasks(profile)}


@app.get("/api/tasks", dependencies=[Depends(require_token)])
def get_tasks(profile: str | None = None, status: str | None = None):
    return {"tasks": memory.list_tasks(profile, status)}


@app.post("/api/tasks", dependencies=[Depends(require_token)])
def new_task(body: TaskIn):
    if body.profile not in PROFILES:
        raise HTTPException(status_code=404, detail="Unknown profile")
    return {"id": memory.create_task(body.profile, body.title[:300])}


@app.post("/api/tasks/{task_id}/{action}", dependencies=[Depends(require_token)])
def task_action(task_id: int, action: str):
    status = {"approve": "approved", "done": "done", "cancel": "cancelled"}.get(action)
    if not status:
        raise HTTPException(status_code=400, detail="Unknown action")
    memory.set_task_status(task_id, status)
    feed.log("system", f"Task {task_id} {status}")
    return {"id": task_id, "status": status}


def build_status() -> str:
    events = memory.recent_events(5)
    tasks = memory.list_tasks(status="open", limit=5)
    lines = ["Recent activity:"] + [f"- {e['agent']}: {e['text']}" for e in events]
    waiting = [f"- #{t['id']} {t['profile']}: {t['title']}" for t in tasks] or ["- nothing"]
    return "\n".join(lines + ["", "Waiting for approval:"] + waiting)


@app.post("/telegram/webhook")
async def telegram_webhook(request: Request):
    if not TELEGRAM_WEBHOOK_SECRET or \
            request.headers.get("x-telegram-bot-api-secret-token") != TELEGRAM_WEBHOOK_SECRET:
        raise HTTPException(status_code=401, detail="Access denied")

    update = await request.json()
    message = update.get("message", {})
    chat_id = str(message.get("chat", {}).get("id", ""))
    if chat_id != str(TELEGRAM_CHAT_ID):
        return {"ok": True}  # ignore everyone else silently

    doc, photo = message.get("document"), message.get("photo")
    if doc or photo:
        if doc:
            data = telegram.download_file(doc["file_id"])
            filename, mime = doc.get("file_name", "upload"), doc.get("mime_type", "")
        else:
            data = telegram.download_file(photo[-1]["file_id"])
            filename, mime = "photo.jpg", "image/jpeg"
        if not data:
            telegram.send("I couldn't download that file. Telegram limits bot downloads to 20 MB.")
            return {"ok": True}
        try:
            result = await files.process_upload("study", data, filename, mime)
            telegram.send(f"Saved {result['file']} ({result['kind']}, "
                          f"{result['sections']} sections). Ask me about it anytime.")
        except ValueError as e:
            telegram.send(str(e))
        except Exception as e:
            feed.log("system", f"Upload error: {type(e).__name__}")
            telegram.send("I couldn't process that file. Try again?")
        return {"ok": True}

    voice_in = message.get("voice")
    if voice_in:
        audio_in = telegram.download_file(voice_in["file_id"])
        text = await transcribe(audio_in)
        if not text:
            telegram.send("I couldn't hear that voice note. Try again?")
            return {"ok": True}
        wants_voice = True
    else:
        text = (message.get("text") or "").strip()
        wants_voice = False
    if not text:
        return {"ok": True}

    if text.lower() == "status":
        reply = build_status()
    else:
        try:
            _, reply = await agents.run("prime", text)
        except Exception:
            reply = "Something went wrong. Try again in a moment."

    if wants_voice:
        audio_out = await synthesize(reply)
        if audio_out and telegram.send_voice(audio_out):
            return {"ok": True}
    telegram.send(reply)  # text replies, or fallback if voice failed
    return {"ok": True}
