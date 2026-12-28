"""Extracción de citas jurídicas españolas."""

from __future__ import annotations

import re

BOE_ID_RE = re.compile(r"\bBOE-A-\d{4}-\d+\b", re.IGNORECASE)
ARTICLE_RE = re.compile(
    r"\bart(?:ículo|\.)\s*(\d+(?:\s*(?:bis|ter|quater))?(?:\.\d+)*)",
    re.IGNORECASE,
)
QUOTE_RE = re.compile(r"«([^»]{12,})»|“([^”]{12,})”|\"([^\"]{12,})\"")


def extract_boe_ids(text: str) -> list[str]:
    """Devuelve identificadores BOE únicos, en orden de aparición."""
    seen: list[str] = []
    for match in BOE_ID_RE.finditer(text):
        value = match.group(0).upper()
        if value not in seen:
            seen.append(value)
    return seen


def extract_article_refs(text: str) -> list[str]:
    """Devuelve referencias a artículos únicas, normalizadas sin espacios."""
    seen: list[str] = []
    for match in ARTICLE_RE.finditer(text):
        value = re.sub(r"\s+", " ", match.group(1).strip().lower())
        if value not in seen:
            seen.append(value)
    return seen


def extract_quotes(text: str) -> list[str]:
    """Extrae citas literales entre comillas españolas, tipográficas o rectas."""
    quotes: list[str] = []
    for match in QUOTE_RE.finditer(text):
        value = next(group for group in match.groups() if group).strip()
        if value not in quotes:
            quotes.append(value)
    return quotes
