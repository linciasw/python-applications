"""Optional AI features (Anthropic API). Everything here is a bonus:
the app works fully without an API key.

Privacy rules enforced in this file:
  * categorization sends ONLY cleaned merchant names (no amounts, dates, accounts)
  * roasts send ONLY the safe summary built in roast.py (no income, no balances)
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

from money_wrapped.models import Category

DEFAULT_MODEL = "claude-haiku-5-5"
CACHE_PATH = Path(os.environ.get("MONEY_WRAPPED_CACHE", "cache")) / "merchant_categories.json"
BATCH_SIZE = 25


def _load_env() -> None:
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass


def api_key() -> str | None:
    _load_env()
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    return key or None


def ai_available() -> bool:
    if not api_key():
        return False
    try:
        import anthropic  # noqa: F401
    except ImportError:
        return False
    return True


def _client():
    import anthropic
    return anthropic.Anthropic(api_key=api_key())


def _model() -> str:
    return os.environ.get("MONEY_WRAPPED_MODEL", DEFAULT_MODEL)


def _extract_json(text: str):
    """Pull the first JSON object/array out of a model reply."""
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("\n") + 1:] if "\n" in text else text
    pairs = sorted((("{", "}"), ("[", "]")),
                   key=lambda p: text.find(p[0]) if p[0] in text else len(text))
    for opener, closer in pairs:  # try whichever bracket appears first
        start, end = text.find(opener), text.rfind(closer)
        if start != -1 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                continue
    raise ValueError("No JSON found in model reply")


def ask(system: str, user: str, max_tokens: int = 1024) -> str:
    response = _client().messages.create(
        model=_model(), max_tokens=max_tokens, system=system,
        messages=[{"role": "user", "content": user}],
    )
    return "".join(block.text for block in response.content if getattr(block, "type", "") == "text")


# ---------------------------------------------------------------------------
# Merchant categorization
# ---------------------------------------------------------------------------

class CategoryGuess(BaseModel):
    merchant: str
    category: Category
    confidence: float = Field(ge=0, le=1)


CATEGORY_SYSTEM = (
    "You categorize merchant names from bank statements in Trinidad and Tobago. "
    "Reply with JSON only: a list of objects with keys merchant, category, confidence (0-1). "
    "category must be exactly one of: " + ", ".join(c.value for c in Category) + ". "
    "Use Other with low confidence when unsure. Do not invent merchants."
)


def _read_cache() -> dict[str, dict]:
    try:
        return json.loads(CACHE_PATH.read_text("utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _write_cache(cache: dict[str, dict]) -> None:
    try:
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        CACHE_PATH.write_text(json.dumps(cache, indent=2, sort_keys=True), "utf-8")
    except OSError:
        pass  # read-only hosting: fine, we just don't cache


def classify_merchants(merchants: list[str]) -> dict[str, tuple[Category, float]]:
    """AI classifier compatible with categorize.categorize(ai_classifier=...)."""
    cache = _read_cache()
    answers: dict[str, tuple[Category, float]] = {}
    todo = []
    for m in merchants:
        if m in cache:
            answers[m] = (Category(cache[m]["category"]), float(cache[m]["confidence"]))
        else:
            todo.append(m)

    for i in range(0, len(todo), BATCH_SIZE):
        batch = todo[i:i + BATCH_SIZE]
        reply = ask(CATEGORY_SYSTEM, "Merchants:\n" + "\n".join(f"- {m}" for m in batch))
        try:
            data = _extract_json(reply)
            items = data if isinstance(data, list) else data.get("results", [])
        except ValueError:
            continue
        for item in items:
            try:
                guess = CategoryGuess.model_validate(item)
            except ValidationError:
                continue
            if guess.merchant in batch:
                answers[guess.merchant] = (guess.category, guess.confidence)
                cache[guess.merchant] = {"category": guess.category.value,
                                         "confidence": guess.confidence}
    _write_cache(cache)
    return answers


# ---------------------------------------------------------------------------
# Roasts
# ---------------------------------------------------------------------------

class RoastReply(BaseModel):
    roast: str
    closing_compliment: str


def ai_roast(summary: dict, tone: str, system: str) -> RoastReply:
    reply = ask(system, f"Tone: {tone}\nSpending summary (JSON):\n{json.dumps(summary)}",
                max_tokens=600)
    return RoastReply.model_validate(_extract_json(reply))
