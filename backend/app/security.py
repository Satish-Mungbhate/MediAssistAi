from datetime import datetime, timedelta, timezone
import hmac, hashlib, secrets
import jwt
from pwdlib import PasswordHash
from fastapi import HTTPException, Request, Response
from .config import settings

password_hash = PasswordHash.recommended()
COOKIE_NAME = "ma_access"
CSRF_COOKIE = "ma_csrf"

def hash_password(password: str) -> str:
    return password_hash.hash(password)

def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)

def issue_session(response: Response, user_id: int, role: str):
    now = datetime.now(timezone.utc)
    token = jwt.encode({"sub": str(user_id), "role": role, "iat": now,
                        "exp": now + timedelta(minutes=settings.access_token_minutes),
                        "jti": secrets.token_urlsafe(16)}, settings.jwt_secret,
                       algorithm=settings.jwt_algorithm)
    csrf = secrets.token_urlsafe(32)
    response.set_cookie(COOKIE_NAME, token, httponly=True, secure=settings.cookie_secure,
                        samesite="lax", max_age=settings.access_token_minutes * 60, path="/")
    response.set_cookie(CSRF_COOKIE, csrf, httponly=False, secure=settings.cookie_secure,
                        samesite="lax", max_age=settings.access_token_minutes * 60, path="/")
    return csrf

def current_claims(request: Request) -> dict:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(401, "Authentication required")
    try:
        claims = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm],
                            options={"require": ["sub", "exp", "iat", "jti"]})
        return claims
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired session")

def require_csrf(request: Request):
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    cookie = request.cookies.get(CSRF_COOKIE)
    header = request.headers.get("X-CSRF-Token")
    if not cookie or not header or not hmac.compare_digest(cookie, header):
        raise HTTPException(403, "CSRF token missing or invalid")

def verify_webhook_signature(raw_body: bytes, supplied: str, secret: str) -> bool:
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, supplied.removeprefix("sha256="))
