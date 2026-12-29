"""Verificación transparente de apoyo textual, sin modelo de IA."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass

from .citations import ARTICLE_RE, extract_article_refs, extract_boe_ids, extract_quotes

STOPWORDS = {
    "a", "al", "ante", "bajo", "como", "con", "contra", "cuando", "de", "del",
    "desde", "donde", "durante", "e", "el", "ella", "en", "entre", "es", "esta",
    "este", "esto", "ha", "han", "hasta", "la", "las", "le", "les", "lo", "los",
    "mas", "más", "me", "mediante", "mi", "no", "o", "para", "pero", "por",
    "que", "qué", "se", "segun", "según", "ser", "si", "sin", "sobre", "su",
    "sus", "tambien", "también", "tras", "un", "una", "unas", "unos", "y", "ya",
}

NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)*\b")
# Puntos que no terminan una frase: «art. 14», «núm. 3», «18.000».
ABBREVIATION_RE = re.compile(
    r"\b(?:arts?|núms?|nº|págs?|aps?|apdos?|párrs?|ss|cfr|sr|sra|dña|disp|adic|trans)\.(?=\s)",
    re.IGNORECASE,
)
NEGATION_RE = re.compile(r"\b(?:no|nunca|jamas|tampoco|ningun|ninguna|ninguno|nadie)\b")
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
TOKEN_RE = re.compile(r"[a-záéíóúüñ0-9]+")


def normalize(text: str) -> str:
    """Minúsculas, sin acentos ni puntuación, con espacios simples."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    without_marks = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9ñ ]+", " ", without_marks)).strip()


NORMALIZED_STOPWORDS = {normalize(word) for word in STOPWORDS}


def content_tokens(text: str) -> set[str]:
    return {
        token
        for token in TOKEN_RE.findall(text.lower())
        if len(token) > 2 and normalize(token) not in NORMALIZED_STOPWORDS
    }


def split_sentences(text: str) -> list[str]:
    """Separa por frases sin cortar en abreviaturas ni en puntos entre cifras."""
    protected = ABBREVIATION_RE.sub(lambda match: match.group(0)[:-1] + "\0", text)
    protected = re.sub(r"(?<=\d)\.(?=\d)", "\0", protected)
    return [raw.replace("\0", ".") for raw in re.findall(r"[^.!?\n]+[.!?]?", protected)]


def split_claims(answer: str) -> list[str]:
    claims = []
    for raw in split_sentences(answer):
        claim = raw.strip(" \t\r\n-*")
        if len(content_tokens(claim)) >= 3:
            claims.append(claim)
    return claims


def extract_numbers(text: str) -> set[str]:
    """Cifras del texto, también las escritas en letra: «diez días» y «10 días» dan «10»."""
    numbers = set()
    for value in NUMBER_RE.findall(text):
        if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", value):
            value = value.replace(".", "")
        numbers.add(value.replace(",", "."))
    total = current = 0
    active = False
    words = normalize(text).split() + [""]
    for index, word in enumerate(words):
        if word in NUMBER_WORDS:
            current += NUMBER_WORDS[word]
            active = True
        elif word == "mil":
            total, current, active = (current or 1) * 1000, 0, True
        elif word == "y" and active and 30 <= current % 100 <= 90 and NUMBER_WORDS.get(words[index + 1], 99) < 10:
            continue
        elif active:
            numbers.add(str(total + current))
            total, current, active = 0, 0, False
    return numbers


def has_negation(text: str) -> bool:
    return bool(NEGATION_RE.search(normalize(text)))


def negation_differs(claim: str, source_sentences: list[tuple[str, set[str]]]) -> bool:
    """¿Niega la afirmación lo que la frase más parecida de la fuente afirma, o al revés?"""
    tokens = content_tokens(claim)
    best, _ = max(source_sentences, key=lambda item: len(tokens & item[1]), default=("", set()))
    return has_negation(claim) != has_negation(best)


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
    negation_mismatch: bool = False
    article: str | None = None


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


class _Source:
    """Un texto de referencia ya analizado; `article` es su título si es parte de una norma."""

    def __init__(self, text: str, article: str | None = None):
        self.article = article
        self.tokens = content_tokens(text)
        self.numbers = extract_numbers(text)
        self.sentences = [(sentence, content_tokens(sentence)) for sentence in split_sentences(text)]


def _check_claim(claim: str, source: _Source) -> ClaimCheck:
    # La cita BOE y la referencia al artículo identifican la fuente; ni sus
    # palabras ni sus números son contenido que deba aparecer en el texto.
    content = re.sub(r"\bBOE-A-\d{4}-\d+\b", "", claim, flags=re.IGNORECASE)
    content = ARTICLE_RE.sub("", content)
    tokens = content_tokens(content)
    matched = sorted(tokens & source.tokens)
    coverage = len(matched) / len(tokens) if tokens else 0.0
    missing_numbers = sorted(extract_numbers(content) - source.numbers)
    mismatch = negation_differs(claim, source.sentences)
    if missing_numbers or coverage < 0.35:
        status = "unsupported"
    elif coverage >= 0.65 and not mismatch:
        status = "supported"
    else:
        status = "review"
    return ClaimCheck(
        claim=claim,
        status=status,
        token_coverage=round(coverage, 3),
        missing_numbers=missing_numbers,
        matched_terms=matched,
        negation_mismatch=mismatch,
        article=source.article,
    )


def _closest(claim: str, sources: list[_Source]) -> ClaimCheck:
    """Contrasta con el artículo que más se parece, no con el que mejor nota daría."""
    if len(sources) == 1:
        return _check_claim(claim, sources[0])
    tokens = content_tokens(ARTICLE_RE.sub("", claim))
    overlap = [len(tokens & source.tokens) for source in sources]
    best = max(overlap)
    checks = [_check_claim(claim, source) for source, value in zip(sources, overlap) if value == best]
    order = {"supported": 0, "review": 1, "unsupported": 2}
    return min(checks, key=lambda check: order[check.status])


def check_claims(
    answer: str, source: str, articles: list[tuple[str, str]] | None = None
) -> list[ClaimCheck]:
    sources = [_Source(text, title) for title, text in articles or []] or [_Source(source)]
    return [_closest(claim, sources) for claim in split_claims(answer)]


def verify_answer(
    answer: str,
    source: str,
    source_label: str = "fuente",
    articles: list[tuple[str, str]] | None = None,
) -> dict:
    """Compara una respuesta con una fuente y devuelve un informe serializable.

    Con `articles` (título y texto) cada afirmación se contrasta solo con el
    artículo más parecido: en una ley entera casi cualquier cifra aparece en algún sitio.
    """
    claims = check_claims(answer, source, articles)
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
