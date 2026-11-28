import io
import re
import uuid
import httpx
from pypdf import PdfReader
from config import DB_URL, DB_KEY
import brain
import db

BUCKET = "erilia-files"
MAX_BYTES = 10 * 1024 * 1024
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
IMAGE_PROMPT = ("Describe this image clearly for a student or business owner. "
                "Then transcribe any text in it exactly, under the heading 'Text in image'.")


def _safe_name(name):
    return re.sub(r"[^A-Za-z0-9._-]", "_", name)[:120] or "file"


def extract_text(data, filename, mime):
    name = filename.lower()
    if name.endswith(".pdf") or mime == "application/pdf":
        reader = PdfReader(io.BytesIO(data))
        return "\n\n".join((p.extract_text() or "") for p in reader.pages).strip()
    if name.endswith((".txt", ".md")) or mime in ("text/plain", "text/markdown"):
        return data.decode("utf-8", errors="ignore").strip()
    raise ValueError("Unsupported file. Send a PDF, TXT, MD, or an image (JPG, PNG, WEBP).")


def split_sections(text, size=1200):
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks, current = [], ""
    for p in paragraphs:
        if current and len(current) + len(p) > size:
            chunks.append(current.strip())
            current = ""
        current += p + "\n\n"
    if current.strip():
        chunks.append(current.strip())
    return chunks


def store_original(data, filename, mime):
    """Keeps the original file in Supabase Storage. Returns the path, or None if it fails."""
    if not DB_URL or not DB_KEY:
        return None
    path = f"{uuid.uuid4()}/{_safe_name(filename)}"
    headers = {"apikey": DB_KEY, "Content-Type": mime or "application/octet-stream",
               "x-upsert": "false"}
    if not DB_KEY.startswith("sb_"):
        headers["Authorization"] = f"Bearer {DB_KEY}"
    try:
        r = httpx.post(f"{DB_URL}/storage/v1/object/{BUCKET}/{path}",
                       headers=headers, content=data, timeout=30)
        r.raise_for_status()
        return path
    except Exception as e:
        print(f"Storage upload failed: {type(e).__name__}")
        return None


def save_notes(profile, source, kind, file_path, sections):
    rows = [{"profile": profile, "source": source, "kind": kind, "section": str(i + 1),
             "content": c, "file_path": file_path} for i, c in enumerate(sections)]
    if rows:
        db.insert("notes", rows)


def find_notes(profile, question, limit=6):
    """Finds stored sections that share words with the question."""
    words = list(dict.fromkeys(re.findall(r"[a-zA-Z]{4,}", question.lower())))[:5]
    found, seen = [], set()
    for w in words:
        rows = db.select("notes", {"profile": f"eq.{profile}", "content": f"ilike.*{w}*",
                                   "select": "source,section,content", "limit": limit})
        for r in rows:
            key = (r["source"], r["section"])
            if key not in seen:
                seen.add(key)
                found.append(r)
    return found[:limit]


async def process_upload(profile, data, filename, mime):
    if not data:
        raise ValueError("That file is empty.")
    if len(data) > MAX_BYTES:
        raise ValueError("That file is over 10 MB. Send a smaller one.")
    mime = mime or ""
    if mime in IMAGE_TYPES or filename.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        image_mime = mime if mime in IMAGE_TYPES else "image/jpeg"
        text = await brain.describe_image(data, image_mime, IMAGE_PROMPT)
        kind = "image"
    else:
        text = extract_text(data, filename, mime)
        kind = "document"
    if not text.strip():
        raise ValueError("I couldn't find any readable text in that file. Scanned PDFs need OCR.")
    path = store_original(data, filename, mime)
    sections = split_sections(text)
    save_notes(profile, filename, kind, path, sections)
    return {"file": filename, "kind": kind, "sections": len(sections), "stored": path is not None}
