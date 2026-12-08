import os
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://user:pass@localhost:5432/testdb")
os.environ.setdefault("JWT_SECRET", "test-only-secret-change-me-please-123456789")
from app.security import hash_password, verify_password, verify_webhook_signature
import hmac, hashlib

def test_password_hashing():
    hashed = hash_password("A-very-long-test-password!123")
    assert hashed != "A-very-long-test-password!123"
    assert verify_password("A-very-long-test-password!123", hashed)
    assert not verify_password("wrong", hashed)

def test_webhook_signature():
    body = b'{"event":"test"}'
    secret = "test-secret"
    sig = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    assert verify_webhook_signature(body, sig, secret)
    assert not verify_webhook_signature(body, "0" * 64, secret)
