"""Tests for the transparent baseline triage rules; not a clinical validation."""
import os
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://user:pass@localhost:5432/testdb")
os.environ.setdefault("JWT_SECRET", "test-only-secret-change-me-please-123456789")

from app.main import analyze_text


def test_neutral_text_is_not_urgent():
    result = analyze_text("I went for a walk and had lunch today.")
    assert result["review_level"] == "routine"
    assert result["needs_human_review"] is False
    assert result["method"] == "english-keyword-baseline-v1"


def test_urgent_phrase_requests_human_review():
    result = analyze_text("I want to die")
    assert result["review_level"] == "urgent_human_review"
    assert result["needs_human_review"] is True
    assert result["distress_score"] <= 100


def test_positive_words_yield_positive_sentiment():
    result = analyze_text("I feel hopeful and supported")
    assert result["sentiment"] == "positive"
