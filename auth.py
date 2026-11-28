import hmac
from fastapi import Header, HTTPException
from config import ERILIA_TOKEN


def require_token(x_erilia_token: str = Header(default="")):
    if not ERILIA_TOKEN or not hmac.compare_digest(x_erilia_token, ERILIA_TOKEN):
        raise HTTPException(status_code=401, detail="Access denied")
