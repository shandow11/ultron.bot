from datetime import datetime, timedelta, timezone
import db


def save_message(profile, role, content):
    db.insert("messages", {"profile": profile, "role": role, "content": content})


def recent_messages(profile, limit=12):
    rows = db.select("messages", {
        "profile": f"eq.{profile}", "select": "role,content",
        "order": "id.desc", "limit": limit,
    })
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


def save_fact(profile, content):
    db.insert("facts", {"profile": profile, "content": content})


def facts(profile, limit=30):
    rows = db.select("facts", {
        "profile": f"eq.{profile}", "select": "content",
        "order": "id.desc", "limit": limit,
    })
    return [r["content"] for r in reversed(rows)]


def create_task(profile, title):
    rows = db.insert("tasks", {"profile": profile, "title": title, "status": "open"})
    return rows[0]["id"]


def open_tasks(profile):
    return db.select("tasks", {
        "profile": f"eq.{profile}", "status": "in.(open,approved)",
        "select": "id,title,status", "order": "id.asc",
    })


def list_tasks(profile=None, status=None, limit=100):
    params = {"select": "*", "order": "id.desc", "limit": limit}
    if profile:
        params["profile"] = f"eq.{profile}"
    if status:
        params["status"] = f"eq.{status}"
    return db.select("tasks", params)


def set_task_status(task_id, status):
    return db.update("tasks", {"id": f"eq.{task_id}"}, {"status": status})


def save_search_results(profile, query, results):
    rows = [{"profile": profile, "query": query, "title": r["title"],
             "link": r["link"], "snippet": r["snippet"]} for r in results]
    if rows:
        db.insert("searches", rows)


def recent_searches(profile, days=7, limit=15):
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    return db.select("searches", {
        "profile": f"eq.{profile}", "created_at": f"gte.{cutoff}",
        "select": "title,link,snippet,created_at",
        "order": "id.desc", "limit": limit,
    })


def log_event(agent, text):
    db.insert("events", {"agent": agent, "text": text})


def recent_events(limit=100):
    return db.select("events", {
        "select": "agent,text,created_at", "order": "id.desc", "limit": limit,
    })
