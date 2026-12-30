"""Extracción de citas jurídicas españolas."""

from __future__ import annotations

import re

NUMBER_WORDS = {
    "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8,
    "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14,
    "quince": 15, "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19,
    "veinte": 20, "veintiun": 21, "veintiuno": 21, "veintidos": 22, "veintitres": 23,
    "veinticuatro": 24, "veinticinco": 25, "veintiseis": 26, "veintisiete": 27,
    "veintiocho": 28, "veintinueve": 29, "treinta": 30, "cuarenta": 40, "cincuenta": 50,
    "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90, "cien": 100, "ciento": 100,
    "doscientos": 200, "trescientos": 300, "cuatrocientos": 400, "quinientos": 500,
    "seiscientos": 600, "setecientos": 700, "ochocientos": 800, "novecientos": 900,
}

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
