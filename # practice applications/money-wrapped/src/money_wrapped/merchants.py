"""Turn messy bank descriptions into clean merchant names.

    "POS 4471 MASSY STR #12"  ->  "Massy Stores"
"""

from __future__ import annotations

import re
from functools import lru_cache
from importlib import resources

import yaml

# Things banks stick on descriptions that aren't part of the merchant name.
NOISE_PATTERNS = [
    r"^(POS|PURCHASE|DEBIT CARD|CARD PURCHASE|VISA|MC|PAYMENT TO|PMT TO|BILL PAYMENT TO)\s+",
    r"\bREF[:#]?\s*\S+",
    r"#\s?\d+",                     # store numbers
    r"\b\d{2}/\d{2}(/\d{2,4})?\b",  # dates
    r"\b\d{3,}\b",                  # terminal IDs, card refs, account numbers
    r"\*+\d*",                      # masked card numbers
    r"\b(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z])[A-Z0-9]{4,}\b",  # mixed codes like P1A2B3
]


def normalize(description: str) -> str:
    """Upper-case, strip noise, collapse spaces."""
    s = description.upper()
    for pattern in NOISE_PATTERNS:
        s = re.sub(pattern, " ", s)
    s = re.sub(r"[^\w&+./' -]", " ", s)
    s = re.sub(r"\s+", " ", s).strip(" -")
    return s


@lru_cache(maxsize=1)
def load_aliases() -> dict[str, list[str]]:
    text = resources.files("money_wrapped").joinpath("rules/merchants.yaml").read_text("utf-8")
    data = yaml.safe_load(text) or {}
    return {name: [p.upper() for p in patterns] for name, patterns in data.items()}


def contains_term(text: str, term: str) -> bool:
    """True if `term` appears in `text` as a whole word/phrase.

    Whole-word matching stops "BAR" matching "BARBER" or "ATM" matching "BATMAN".
    """
    term = term.strip().upper()
    if not term:
        return False
    return re.search(rf"(?<![A-Z0-9]){re.escape(term)}(?![A-Z0-9])", text.upper()) is not None


def merchant_name(description: str, aliases: dict[str, list[str]] | None = None) -> str:
    aliases = load_aliases() if aliases is None else aliases
    cleaned = normalize(description)
    for friendly, patterns in aliases.items():
        if any(contains_term(cleaned, p) for p in patterns):
            return friendly
    return _tidy(cleaned) or description.strip().title()


def _tidy(cleaned: str) -> str:
    words = cleaned.split()
    # Keep it short: the first few meaningful words usually name the merchant.
    keep = [w for w in words if len(w) > 1 or w in {"&"}][:4]
    return " ".join(w.capitalize() if w.isalpha() else w for w in keep)
