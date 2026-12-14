"""AI helpers, tested without calling the real API."""

import json

import pytest

from money_wrapped import ai
from money_wrapped.models import Category


def test_extract_json_handles_code_fences():
    assert ai._extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert ai._extract_json('Sure! [{"x": 2}]') == [{"x": 2}]
    with pytest.raises(ValueError):
        ai._extract_json("no json here")


def test_classify_merchants_uses_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(ai, "CACHE_PATH", tmp_path / "cache.json")
    calls = []

    def fake_ask(system, user, max_tokens=1024):
        calls.append(user)
        return json.dumps([{"merchant": "Zzqx Holdings", "category": "Shopping",
                            "confidence": 0.8},
                           {"merchant": "Not Asked For", "category": "Fees", "confidence": 1}])

    monkeypatch.setattr(ai, "ask", fake_ask)
    first = ai.classify_merchants(["Zzqx Holdings"])
    assert first == {"Zzqx Holdings": (Category.SHOPPING, 0.8)}
    second = ai.classify_merchants(["Zzqx Holdings"])
    assert second == first
    assert len(calls) == 1  # second call came from the cache
    assert "Not Asked For" not in json.loads((tmp_path / "cache.json").read_text())


def test_bad_ai_reply_is_ignored(tmp_path, monkeypatch):
    monkeypatch.setattr(ai, "CACHE_PATH", tmp_path / "cache.json")
    monkeypatch.setattr(ai, "ask", lambda *a, **k: '[{"merchant": "X", "category": "Nonsense"}]')
    assert ai.classify_merchants(["X"]) == {}


def test_ai_unavailable_without_key(monkeypatch):
    monkeypatch.setattr(ai, "_load_env", lambda: None)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert ai.ai_available() is False
