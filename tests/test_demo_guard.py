"""Tests des garde-fous de démo : quotas, cache, clé visiteur."""

from __future__ import annotations

import json
from pathlib import Path

from doc_aero.demo_guard import (
    GlobalRateLimiter,
    ResponseCache,
    cache_key,
    decide,
    load_demo_cache,
    looks_like_api_key,
    normalize_question,
    seed_cache,
    session_remaining,
)
from doc_aero.models import Answer

FAKE_KEY = "sk-ant-" + "x" * 40


def test_normalize_question() -> None:
    assert normalize_question("  Quelle  COULEUR ?  ") == normalize_question("quelle couleur")
    assert normalize_question("Probabilité") == normalize_question("probabilite")


def test_cache_key_depends_on_filters() -> None:
    assert cache_key("Q ?", 6, ["CS"]) != cache_key("Q ?", 6, None)
    assert cache_key("Q ?", 6, ["AMC", "CS"]) == cache_key("q", 6, ["CS", "AMC"])


def test_response_cache_skips_degraded_and_marks_hits() -> None:
    cache = ResponseCache()
    cache.put("a", Answer(question="a", text="", sources=[], degraded=True))
    assert cache.get("a") is None
    cache.put("b", Answer(question="b", text="ok", sources=[]))
    hit = cache.get("b")
    assert hit is not None and hit.from_cache


def test_response_cache_is_bounded() -> None:
    cache = ResponseCache(max_entries=2)
    for k in "abc":
        cache.put(k, Answer(question=k, text="ok", sources=[]))
    assert len(cache) == 2
    assert cache.get("a") is None


def test_global_rate_limiter_window(tmp_path: Path) -> None:
    limiter = GlobalRateLimiter(tmp_path / "rl.sqlite", limit_per_hour=2)
    assert limiter.try_acquire(now=1000.0)
    assert limiter.try_acquire(now=1001.0)
    assert not limiter.try_acquire(now=1002.0)
    assert limiter.try_acquire(now=1000.0 + 3601)  # la fenêtre a glissé
    # persistance : une nouvelle instance voit les appels existants
    assert GlobalRateLimiter(tmp_path / "rl.sqlite", 2).used(now=4601.0) == 2


def test_decide_session_quota(tmp_path: Path) -> None:
    limiter = GlobalRateLimiter(tmp_path / "rl.sqlite", limit_per_hour=100)
    state: dict = {}
    for _ in range(3):
        assert decide(state, limiter, 3, None, server_key_available=True).allowed
    refused = decide(state, limiter, 3, None, server_key_available=True)
    assert not refused.allowed and "3 questions" in (refused.reason or "")
    assert session_remaining(state, 3) == 0
    # une clé visiteur lève la limite, sans consommer le quota global
    used_before = limiter.used()
    visitor = decide(state, limiter, 3, FAKE_KEY, server_key_available=True)
    assert visitor.allowed and visitor.use_visitor_key
    assert limiter.used() == used_before


def test_decide_global_quota(tmp_path: Path) -> None:
    limiter = GlobalRateLimiter(tmp_path / "rl.sqlite", limit_per_hour=1)
    assert decide({}, limiter, 10, None, True).allowed
    d = decide({}, limiter, 10, None, True)
    assert not d.allowed and "limite horaire" in (d.reason or "")


def test_decide_without_server_key(tmp_path: Path) -> None:
    limiter = GlobalRateLimiter(tmp_path / "rl.sqlite", limit_per_hour=10)
    assert not decide({}, limiter, 10, None, server_key_available=False).allowed


def test_looks_like_api_key() -> None:
    assert looks_like_api_key(FAKE_KEY)
    assert not looks_like_api_key("hello")
    assert not looks_like_api_key(None)


def test_load_and_seed_demo_cache(tmp_path: Path) -> None:
    path = tmp_path / "demo_cache.json"
    answer = Answer(question="Q ?", text="Réponse (CS 25.1309 [1])", sources=[])
    path.write_text(
        json.dumps({"examples": [{"question": "Q ?", "top_k": 6, "answer": answer.model_dump()}]})
    )
    examples = load_demo_cache(path)
    cache = ResponseCache()
    seed_cache(cache, examples)
    hit = cache.get(cache_key("q", 6, None))
    assert hit is not None and hit.text.startswith("Réponse")
    assert load_demo_cache(tmp_path / "absent.json") == []


def test_apply_secrets_copies_scalars_without_overriding() -> None:
    from doc_aero.config import apply_secrets

    env = {"LLM_MODEL": "deja-defini"}
    copied = apply_secrets(
        {"anthropic_api_key": "sk-ant-test", "LLM_MODEL": "autre", "section": {"a": 1}}, env
    )
    assert copied == ["ANTHROPIC_API_KEY"]
    assert env == {"LLM_MODEL": "deja-defini", "ANTHROPIC_API_KEY": "sk-ant-test"}
