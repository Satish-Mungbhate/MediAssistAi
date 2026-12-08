from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
import ipaddress
import socket
from urllib.parse import urlparse

import pyotp
from fastapi import FastAPI, Depends, HTTPException, Request, Response, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from .config import settings
from .database import Base, engine, get_db
from .models import (User, HealthRecord, CheckIn, AnalysisResult, Alert,
                     Intervention, Notification, ConsentRecord, AuditLog)
from .schemas import (RegisterIn, LoginIn, UserOut, RecordIn, RecordOut,
                      CheckInCreate, CheckInOut, AnalysisOut, AlertStatusIn,
                      InterventionCreate, InterventionOut)
from .security import (hash_password, verify_password, issue_session,
                       current_claims, require_csrf, COOKIE_NAME, CSRF_COOKIE)

limiter = Limiter(key_func=get_remote_address, default_limits=["120/minute"])
STAFF_ROLES = {"counsellor", "district", "state", "national", "national_admin", "admin"}
ADMIN_ROLES = {"national_admin", "admin"}

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Convenient local development only. Use reviewed migrations in production.
    if settings.app_env == "development":
        Base.metadata.create_all(bind=engine)
    yield

app = FastAPI(title="MediAssist AI API", version="1.1.0", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token", "X-Request-ID"],
    expose_headers=["X-CSRF-Token"],
)
if settings.app_env == "production":
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.trusted_hosts)


def utcnow():
    return datetime.now(timezone.utc)


def claims_user(claims: dict, db: Session) -> User:
    user = db.get(User, int(claims["sub"]))
    if not user or not user.is_active:
        raise HTTPException(401, "Account unavailable")
    return user


def authenticated(request: Request, db: Session = Depends(get_db)) -> User:
    return claims_user(current_claims(request), db)


def mutate_csrf(request: Request):
    require_csrf(request)


def require_roles(*roles):
    def dependency(user: User = Depends(authenticated)):
        if user.role not in roles:
            raise HTTPException(403, "Insufficient permissions")
        return user
    return dependency


def audit(db: Session, actor_id: int | None, action: str,
          resource_type: str, resource_id=None, details=None):
    db.add(AuditLog(actor_user_id=actor_id, action=action,
                    resource_type=resource_type,
                    resource_id=str(resource_id) if resource_id is not None else None,
                    details=details or {}))


def analyze_text(text: str) -> dict:
    """Transparent English keyword baseline for a prototype, not a clinical model."""
    lowered = text.casefold()
    negative = {
        "sad": 1, "hopeless": 3, "overwhelmed": 2, "anxious": 2,
        "panic": 2, "alone": 1, "worthless": 3, "depressed": 2,
        "exhausted": 1, "can't cope": 2, "cannot cope": 2,
        "no reason to live": 5, "want to die": 5, "kill myself": 5,
        "suicide": 5, "self harm": 4, "hurt myself": 4,
    }
    positive = {"hopeful": 1, "calm": 1, "grateful": 1, "supported": 1,
                "better": 1, "happy": 1, "safe": 1}
    neg = sum(weight for phrase, weight in negative.items() if phrase in lowered)
    pos = sum(weight for phrase, weight in positive.items() if phrase in lowered)
    urgent = any(p in lowered for p in ("want to die", "kill myself", "suicide", "no reason to live"))
    score = min(100.0, max(0.0, 25.0 + neg * 12.0 - pos * 7.0))
    sentiment = "negative" if neg > pos else "positive" if pos > neg else "mixed_or_neutral"
    if urgent:
        level, review, explanation = "urgent_human_review", True, "Potentially urgent wording detected by a simple keyword rule; human review is required."
    elif score >= 60:
        level, review, explanation = "review_recommended", True, "Distress-related wording detected; consider a human follow-up."
    else:
        level, review, explanation = "routine", False, "Prototype keyword estimate only; it cannot determine safety or diagnose a condition."
    return {"method": "english-keyword-baseline-v1", "sentiment": sentiment,
            "distress_score": round(score, 1), "review_level": level,
            "needs_human_review": review, "explanation": explanation}


def serialize_checkin(row: CheckIn, analysis: AnalysisResult | None):
    return {"id": row.id, "message": row.message, "mood": row.mood,
            "language": row.language, "created_at": row.created_at,
            "analysis": AnalysisOut.model_validate(analysis) if analysis else None}


def can_view_alert(user: User, alert: Alert) -> bool:
    if user.role in ADMIN_ROLES:
        return True
    if user.role == "counsellor":
        return alert.assigned_counsellor_id in (None, user.id)
    return alert.owner_id == user.id


@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(select(1))
        return {"status": "ok", "database": "connected", "service": "mediassist-api"}
    except Exception:
        raise HTTPException(503, "Database unavailable")


@app.post("/api/auth/register", response_model=UserOut, status_code=201)
@limiter.limit("5/minute")
def register(data: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)):
    if not data.consent:
        raise HTTPException(422, "Consent is required to create an account")
    if db.scalar(select(User).where(User.email == data.email)):
        raise HTTPException(409, "Email is already registered")
    if db.scalar(select(User).where(User.mobile == data.mobile)):
        raise HTTPException(409, "Mobile number is already registered")
    user = User(full_name=data.full_name.strip(), email=data.email,
                mobile=data.mobile, preferred_language=data.preferred_language,
                consent_given=True, consent_at=utcnow(),
                password_hash=hash_password(data.password), role="victim")
    db.add(user)
    db.flush()
    db.add(ConsentRecord(user_id=user.id, consent_version="v1", consented=True))
    audit(db, user.id, "account_registered", "user", user.id)
    db.commit(); db.refresh(user)
    csrf = issue_session(response, user.id, user.role)
    response.headers["X-CSRF-Token"] = csrf
    return user


@app.post("/api/auth/login")
@limiter.limit("8/minute")
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email))
    if not user or not user.is_active or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    if user.mfa_enabled:
        if not user.mfa_secret or not data.otp or not pyotp.TOTP(user.mfa_secret).verify(data.otp, valid_window=1):
            raise HTTPException(401, "A valid authenticator code is required")
    csrf = issue_session(response, user.id, user.role)
    audit(db, user.id, "login_success", "user", user.id)
    db.commit()
    return {"user": UserOut.model_validate(user), "csrf_token": csrf}


@app.post("/api/auth/logout")
def logout(response: Response, request: Request, user: User = Depends(authenticated),
           _: None = Depends(mutate_csrf), db: Session = Depends(get_db)):
    audit(db, user.id, "logout", "user", user.id)
    db.commit()
    response.delete_cookie(COOKIE_NAME, path="/", secure=settings.cookie_secure, httponly=True, samesite="lax")
    response.delete_cookie(CSRF_COOKIE, path="/", secure=settings.cookie_secure, samesite="lax")
    return {"message": "Logged out"}


@app.get("/api/auth/me", response_model=UserOut)
def me(user: User = Depends(authenticated)):
    return user


@app.post("/api/auth/mfa/setup")
def mfa_setup(user: User = Depends(authenticated), _: None = Depends(mutate_csrf), db: Session = Depends(get_db)):
    if user.mfa_enabled:
        raise HTTPException(409, "MFA is already enabled")
    user.mfa_secret = pyotp.random_base32()
    db.commit()
    return {"secret": user.mfa_secret,
            "otpauth_uri": pyotp.TOTP(user.mfa_secret).provisioning_uri(name=user.email, issuer_name="MediAssist AI"),
            "message": "Store this secret privately, add it to an authenticator app, and confirm the code to enable MFA."}


@app.post("/api/auth/mfa/confirm")
def mfa_confirm(request: Request, code: str, user: User = Depends(authenticated),
                _: None = Depends(mutate_csrf), db: Session = Depends(get_db)):
    if not user.mfa_secret or not pyotp.TOTP(user.mfa_secret).verify(code, valid_window=1):
        raise HTTPException(400, "Invalid authenticator code")
    user.mfa_enabled = True
    audit(db, user.id, "mfa_enabled", "user", user.id)
    db.commit()
    return {"mfa_enabled": True}


@app.get("/api/records", response_model=list[RecordOut])
def list_records(user: User = Depends(authenticated), db: Session = Depends(get_db)):
    q = select(HealthRecord)
    if user.role not in ADMIN_ROLES:
        q = q.where(HealthRecord.owner_id == user.id)
    return list(db.scalars(q.order_by(HealthRecord.created_at.desc())).all())


@app.post("/api/records", response_model=RecordOut, status_code=201)
def create_record(data: RecordIn, user: User = Depends(authenticated),
                  _: None = Depends(mutate_csrf), db: Session = Depends(get_db)):
    row = HealthRecord(owner_id=user.id, title=data.title.strip(), notes=data.notes)
    db.add(row); db.flush(); audit(db, user.id, "record_created", "health_record", row.id)
    db.commit(); db.refresh(row)
    return row


@app.get("/api/records/{record_id}", response_model=RecordOut)
def get_record(record_id: int, user: User = Depends(authenticated), db: Session = Depends(get_db)):
    row = db.get(HealthRecord, record_id)
    if not row or (row.owner_id != user.id and user.role not in ADMIN_ROLES):
        raise HTTPException(404, "Record not found")
    return row


@app.delete("/api/records/{record_id}")
def delete_record(record_id: int, user: User = Depends(authenticated),
                  _: None = Depends(mutate_csrf), db: Session = Depends(get_db)):
    row = db.get(HealthRecord, record_id)
    if not row or (row.owner_id != user.id and user.role not in ADMIN_ROLES):
        raise HTTPException(404, "Record not found")
    db.delete(row); audit(db, user.id, "record_deleted", "health_record", record_id); db.commit()
    return {"deleted": True}


@app.post("/api/check-ins", status_code=201)
def create_checkin(data: CheckInCreate, user: User = Depends(authenticated),
                   _: None = Depends(mutate_csrf), db: Session = Depends(get_db)):
    row = CheckIn(user_id=user.id, message=data.message.strip(), mood=data.mood,
                  language=data.language)
    db.add(row); db.flush()
    result = analyze_text(row.message) if data.language == "English" else {
        "method": "not-configured-for-language-v1", "sentiment": "not_assessed",
        "distress_score": None, "review_level": "human_review_available",
        "needs_human_review": True,
        "explanation": "Automated text analysis is only configured for English. This is not a clinical assessment."}
    analysis = AnalysisResult(check_in_id=row.id, **result)
    db.add(analysis); db.flush()
    if analysis.needs_human_review:
        alert = Alert(check_in_id=row.id, owner_id=user.id, severity=analysis.review_level,
                      status="open", reason=analysis.explanation)
        db.add(alert)
        db.add(Notification(user_id=user.id, title="Check-in saved",
                            message="Your check-in was saved. Automated text analysis is limited and is not a diagnosis."))
    audit(db, user.id, "checkin_created", "check_in", row.id,
          {"analysis_method": analysis.method, "review_level": analysis.review_level})
    db.commit(); db.refresh(row); db.refresh(analysis)
    return serialize_checkin(row, analysis)


@app.get("/api/check-ins", response_model=list[CheckInOut])
def list_checkins(user: User = Depends(authenticated), db: Session = Depends(get_db)):
    rows = db.scalars(select(CheckIn).where(CheckIn.user_id == user.id).order_by(CheckIn.created_at.desc()).limit(100)).all()
    output = []
    for row in rows:
        analysis = db.scalar(select(AnalysisResult).where(AnalysisResult.check_in_id == row.id))
        output.append(serialize_checkin(row, analysis))
    return output


@app.get("/api/check-ins/{checkin_id}", response_model=CheckInOut)
def get_checkin(checkin_id: int, user: User = Depends(authenticated), db: Session = Depends(get_db)):
    row = db.get(CheckIn, checkin_id)
    if not row or row.user_id != user.id:
        raise HTTPException(404, "Check-in not found")
    analysis = db.scalar(select(AnalysisResult).where(AnalysisResult.check_in_id == row.id))
    return serialize_checkin(row, analysis)


@app.get("/api/alerts")
def list_alerts(user: User = Depends(authenticated), db: Session = Depends(get_db)):
    q = select(Alert).order_by(Alert.created_at.desc()).limit(200)
    rows = db.scalars(q).all()
    return [{"id": a.id, "check_in_id": a.check_in_id, "owner_id": a.owner_id,
             "severity": a.severity, "status": a.status, "reason": a.reason,
             "created_at": a.created_at, "assigned_counsellor_id": a.assigned_counsellor_id}
            for a in rows if can_view_alert(user, a)]


@app.patch("/api/alerts/{alert_id}")
def update_alert(alert_id: int, data: AlertStatusIn, user: User = Depends(require_roles("counsellor", "district", "state", "national", "national_admin", "admin")),
                 _: None = Depends(mutate_csrf), db: Session = Depends(get_db)):
    alert = db.get(Alert, alert_id)
    if not alert or not can_view_alert(user, alert):
        raise HTTPException(404, "Alert not found")
    alert.status = data.status
    if user.role == "counsellor" and alert.assigned_counsellor_id is None:
        alert.assigned_counsellor_id = user.id
    if data.status == "acknowledged": alert.acknowledged_at = utcnow()
    if data.status == "resolved": alert.resolved_at = utcnow()
    audit(db, user.id, "alert_status_updated", "alert", alert.id, {"status": data.status})
    db.commit()
    return {"id": alert.id, "status": alert.status}


@app.get("/api/interventions", response_model=list[InterventionOut])
def list_interventions(user: User = Depends(authenticated), db: Session = Depends(get_db)):
    if user.role not in STAFF_ROLES:
        raise HTTPException(403, "Staff access required")
    if user.role not in ADMIN_ROLES and user.role != "counsellor":
        return []  # Regional aggregate roles must not read private intervention notes.
    q = select(Intervention).order_by(Intervention.created_at.desc()).limit(200)
    rows = db.scalars(q).all()
    if user.role == "counsellor":
        rows = [r for r in rows if r.counsellor_id == user.id]
    return rows


@app.post("/api/interventions", response_model=InterventionOut, status_code=201)
def create_intervention(data: InterventionCreate, user: User = Depends(require_roles("counsellor", "district", "state", "national", "national_admin", "admin")),
                        _: None = Depends(mutate_csrf), db: Session = Depends(get_db)):
    alert = db.get(Alert, data.alert_id)
    if not alert or not can_view_alert(user, alert):
        raise HTTPException(404, "Alert not found")
    if user.role == "counsellor" and alert.assigned_counsellor_id is None:
        alert.assigned_counsellor_id = user.id
    row = Intervention(alert_id=alert.id, counsellor_id=user.id,
                       action_type=data.action_type.strip(), notes=data.notes)
    db.add(row); db.flush(); audit(db, user.id, "intervention_created", "intervention", row.id)
    db.commit(); db.refresh(row)
    return row


@app.get("/api/notifications")
def list_notifications(user: User = Depends(authenticated), db: Session = Depends(get_db)):
    rows = db.scalars(select(Notification).where(Notification.user_id == user.id).order_by(Notification.created_at.desc()).limit(100)).all()
    return [{"id": n.id, "title": n.title, "message": n.message,
             "read_at": n.read_at, "created_at": n.created_at} for n in rows]


@app.get("/api/dashboard/summary")
def dashboard_summary(user: User = Depends(authenticated), db: Session = Depends(get_db)):
    if user.role == "victim":
        total = db.scalar(select(func.count(CheckIn.id)).where(CheckIn.user_id == user.id)) or 0
        latest = db.scalar(select(CheckIn).where(CheckIn.user_id == user.id).order_by(CheckIn.created_at.desc()).limit(1))
        return {"role": user.role, "total_checkins": total,
                "last_checkin_at": latest.created_at if latest else None}
    if user.role not in STAFF_ROLES:
        raise HTTPException(403, "Dashboard access denied")
    return {"role": user.role,
            "total_users": db.scalar(select(func.count(User.id)).where(User.role == "victim")) or 0,
            "total_checkins": db.scalar(select(func.count(CheckIn.id))) or 0,
            "open_alerts": db.scalar(select(func.count(Alert.id)).where(Alert.status != "resolved")) or 0,
            "interventions": db.scalar(select(func.count(Intervention.id))) or 0}


ALLOWED_UPLOAD_TYPES = {"application/pdf", "text/plain", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
MAX_BYTES = settings.max_upload_mb * 1024 * 1024

@app.post("/api/uploads")
@limiter.limit("10/minute")
async def upload_file(request: Request, file: UploadFile = File(...),
                      user: User = Depends(authenticated), _: None = Depends(mutate_csrf)):
    suffix = Path(file.filename or "").suffix.lower()
    allowed_suffixes = {".pdf", ".txt", ".docx"}
    if suffix not in allowed_suffixes or file.content_type not in ALLOWED_UPLOAD_TYPES:
        raise HTTPException(415, "Only PDF, TXT, and DOCX uploads are allowed")
    content = await file.read(MAX_BYTES + 1)
    if not content or len(content) > MAX_BYTES:
        raise HTTPException(413, f"File must be smaller than {settings.max_upload_mb} MB")
    if suffix == ".pdf" and not content.startswith(b"%PDF-"):
        raise HTTPException(415, "Invalid PDF signature")
    if suffix == ".docx" and not content.startswith(b"PK"):
        raise HTTPException(415, "Invalid DOCX signature")
    return {"filename": Path(file.filename or "upload").name[:180], "bytes": len(content),
            "message": "Upload validated only; file storage is intentionally disabled until private storage and scanning are configured."}


def validate_outbound_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise HTTPException(400, "Only public HTTPS URLs are accepted")
    try:
        addresses = socket.getaddrinfo(parsed.hostname, parsed.port or 443, type=socket.SOCK_STREAM)
        if not addresses: raise ValueError()
        for addr in addresses:
            if not ipaddress.ip_address(addr[4][0]).is_global: raise ValueError()
    except Exception:
        raise HTTPException(400, "Destination is not a permitted public host")
    return url


@app.get("/api/security/status")
def security_status():
    return {"security_controls": {
        "csrf": "double-submit token on cookie-authenticated mutations",
        "uploads": "validation only; persistence disabled", "object_authorization": "owner checks on private records",
        "rate_limiting": True, "password_hashing": "Argon2 via pwdlib", "mfa": "optional TOTP",
        "jwt": "short-lived HttpOnly cookie", "cors": settings.allowed_origins,
        "ai_analysis": "English keyword baseline only; not a clinical model",
        "production_ready": False}}
