"""Verificación transparente de apoyo textual, sin modelo de IA."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass

from .citations import extract_article_refs, extract_boe_ids, extract_quotes

STOPWORDS = {
    "a", "al", "ante", "bajo", "como", "con", "contra", "cuando", "de", "del",
    "desde", "donde", "durante", "e", "el", "ella", "en", "entre", "es", "esta",
    "este", "esto", "ha", "han", "hasta", "la", "las", "le", "les", "lo", "los",
    "mas", "más", "me", "mediante", "mi", "no", "o", "para", "pero", "por",
    "que", "qué", "se", "segun", "según", "ser", "si", "sin", "sobre", "su",
    "sus", "tambien", "también", "tras", "un", "una", "unas", "unos", "y", "ya",
}

NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)?\b")
SENTENCE_RE = re.compile(r"[^.!?\n]+[.!?]?")
TOKEN_RE = re.compile(r"[a-záéíóúüñ0-9]+")


def normalize(text: str) -> str:
    """Minúsculas, sin acentos ni puntuación, con espacios simples."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    without_marks = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9ñ ]+", " ", without_marks)).strip()


def content_tokens(text: str) -> set[str]:
    return {
        token
        for token in TOKEN_RE.findall(text.lower())
        if len(token) > 2 and normalize(token) not in {normalize(word) for word in STOPWORDS}
    }


def split_claims(answer: str) -> list[str]:
    claims = []
    for raw in SENTENCE_RE.findall(answer):
        claim = raw.strip(" \t\r\n-*")
        if len(content_tokens(claim)) >= 3:
            claims.append(claim)
    return claims


@dataclass
class QuoteCheck:
    quote: str
    exact_match: bool
    token_coverage: float


@dataclass
class ClaimCheck:
    claim: str
    status: str
    token_coverage: float
    missing_numbers: list[str]
    matched_terms: list[str]


def check_quotes(answer: str, source: str) -> list[QuoteCheck]:
    normalized_source = normalize(source)
    source_tokens = content_tokens(source)
    checks = []
    for quote in extract_quotes(answer):
        tokens = content_tokens(quote)
        coverage = len(tokens & source_tokens) / len(tokens) if tokens else 0.0
        checks.append(
            QuoteCheck(
                quote=quote,
                exact_match=normalize(quote) in normalized_source,
                token_coverage=round(coverage, 3),
            )
        )
    return checks


def check_claims(answer: str, source: str) -> list[ClaimCheck]:
    source_tokens = content_tokens(source)
    source_numbers = set(NUMBER_RE.findall(source))
    checks = []
    for claim in split_claims(answer):
        tokens = content_tokens(claim)
        matched = sorted(tokens & source_tokens)
        coverage = len(matched) / len(tokens) if tokens else 0.0
        # Los números de una cita BOE o de la referencia al artículo identifican
        # la fuente; no son datos sustantivos que deban aparecer en el texto.
        claim_without_citations = re.sub(r"\bBOE-A-\d{4}-\d+\b", "", claim, flags=re.IGNORECASE)
        claim_without_citations = re.sub(
            r"\bart(?:ículo|\.)\s*\d+(?:\s*(?:bis|ter|quater))?(?:\.\d+)*",
            "",
            claim_without_citations,
            flags=re.IGNORECASE,
        )
        missing_numbers = sorted(set(NUMBER_RE.findall(claim_without_citations)) - source_numbers)
        if missing_numbers or coverage < 0.35:
            status = "unsupported"
        elif coverage >= 0.65:
            status = "supported"
        else:
            status = "review"
        checks.append(
            ClaimCheck(
                claim=claim,
                status=status,
                token_coverage=round(coverage, 3),
                missing_numbers=missing_numbers,
                matched_terms=matched,
            )
        )
    return checks


def verify_answer(answer: str, source: str, source_label: str = "fuente") -> dict:
    """Compara una respuesta con una fuente y devuelve un informe serializable."""
    claims = check_claims(answer, source)
    quotes = check_quotes(answer, source)
    counts = {"supported": 0, "review": 0, "unsupported": 0}
    for claim in claims:
        counts[claim.status] += 1
    return {
        "source": source_label,
        "boe_ids_cited": extract_boe_ids(answer),
        "article_refs_cited": extract_article_refs(answer),
        "summary": counts,
        "quotes": [asdict(quote) for quote in quotes],
        "claims": [asdict(claim) for claim in claims],
        "warning": (
            "Apoyo textual no equivale a corrección jurídica. "
            "Una persona debe revisar vigencia, contexto, interpretación y aplicabilidad."
        ),
    }
