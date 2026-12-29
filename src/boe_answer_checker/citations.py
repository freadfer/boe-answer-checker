"""Extracción de citas jurídicas españolas."""

from __future__ import annotations

import re

BOE_ID_RE = re.compile(r"\bBOE-A-\d{4}-\d+\b", re.IGNORECASE)
_ARTICLE_NUMBER = r"\d+(?:\s*(?:bis|ter|qu[aá]ter|quinquies|sexies|septies|octies|nonies|decies)\b)?(?:\.\d+)*"
# Admite «art. 14», «artículo 14 bis» y listas como «arts. 394, 395 y 245».
ARTICLE_RE = re.compile(
    rf"\bart(?:ículos?|s?\.)\s*({_ARTICLE_NUMBER}(?:\s*(?:,|y|e|o|a)\s*{_ARTICLE_NUMBER})*)",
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
        for number in re.findall(_ARTICLE_NUMBER, match.group(1), re.IGNORECASE):
            value = re.sub(r"\s+", " ", number.strip().lower())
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
