import httpx
from config import DB_URL, DB_KEY

HEADERS = {"apikey": DB_KEY, "Content-Type": "application/json", "Prefer": "return=representation"}
if not DB_KEY.startswith("sb_"):
    # Older-style keys are JWTs and also go in the Authorization header
    HEADERS["Authorization"] = f"Bearer {DB_KEY}"


def _url(table):
    return f"{DB_URL}/rest/v1/{table}"


def insert(table, row):
    r = httpx.post(_url(table), headers=HEADERS, json=row, timeout=15)
    r.raise_for_status()
    return r.json()


def select(table, params):
    r = httpx.get(_url(table), headers=HEADERS, params=params, timeout=15)
    r.raise_for_status()
    return r.json()


def update(table, params, row):
    r = httpx.patch(_url(table), headers=HEADERS, params=params, json=row, timeout=15)
    r.raise_for_status()
    return r.json()
