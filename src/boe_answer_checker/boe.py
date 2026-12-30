"""Cliente mínimo para la API de legislación consolidada del BOE."""

from __future__ import annotations

import json
import re
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date

from .citations import NUMBER_WORDS

BASE_URL = "https://www.boe.es/datosabiertos/api/legislacion-consolidada"
BOE_ID_RE = re.compile(r"^BOE-A-\d{4}-\d+$")


def _validate_id(boe_id: str) -> str:
    value = boe_id.strip().upper()
    if not BOE_ID_RE.match(value):
        raise ValueError(f"Identificador BOE no válido: {boe_id!r}")
    return value


def _get(url: str, accept: str, timeout: float = 20.0) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": accept,
            "User-Agent": "boe-answer-checker (+https://github.com/freadfer/boe-answer-checker)",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - URL oficial fija
        return response.read()


def fetch_metadata(boe_id: str, timeout: float = 20.0) -> dict:
    """Obtiene metadatos JSON de una norma consolidada."""
    value = _validate_id(boe_id)
    payload = _get(f"{BASE_URL}/id/{value}/metadatos", "application/json", timeout)
    return json.loads(payload.decode("utf-8"))


@dataclass(frozen=True)
class Block:
    id: str
    title: str


def _normalize_label(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    without_marks = "".join(
        char for char in decomposed if not unicodedata.combining(char)
    )
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", without_marks)).strip()


def parse_index_xml(payload: bytes) -> list[Block]:
    """Lee el índice de bloques devuelto por la API del BOE."""
    root = ET.fromstring(payload)
    blocks: list[Block] = []
    for element in root.iter("bloque"):
        block_id = element.attrib.get("id") or element.findtext("id") or ""
        title = element.attrib.get("titulo") or element.findtext("titulo") or ""
        if block_id.strip():
            blocks.append(Block(id=block_id.strip(), title=title.strip()))
    return blocks


_TITLE_WORDS = {
    **NUMBER_WORDS, "uno": 1, "primero": 1, "segundo": 2, "tercero": 3, "cuarto": 4,
    "quinto": 5, "sexto": 6, "septimo": 7, "octavo": 8, "noveno": 9, "decimo": 10,
}


def _title_in_digits(title: str) -> str:
    """«Artículo ciento ochenta y tres», como los titula la LOPJ, pasa a «articulo 183»."""
    total, rest = 0, []
    for word in _normalize_label(title).removeprefix("articulo ").split():
        if word in _TITLE_WORDS:
            total += _TITLE_WORDS[word]
        elif word != "y":
            rest.append(word)
    return " ".join(["articulo", *([str(total)] if total else []), *rest])


def is_article(title: str, article: str) -> bool:
    """¿Es «title» el título del artículo «14» o «14 bis»?"""
    wanted = _normalize_label(f"articulo {article}")
    label = _normalize_label(title)
    return label == wanted or (label.startswith("articulo ") and _title_in_digits(title) == wanted)


def resolve_article_block(blocks: list[Block], article: str) -> Block:
    """Resuelve «14» o «14 bis» al bloque cuyo título es ese artículo."""
    for block in blocks:
        if is_article(block.title, article):
            return block
    raise LookupError(f"No se encontró el artículo {article} en el índice del BOE")


def fetch_index(boe_id: str, timeout: float = 20.0) -> list[Block]:
    value = _validate_id(boe_id)
    payload = _get(f"{BASE_URL}/id/{value}/texto/indice", "application/xml", timeout)
    return parse_index_xml(payload)


def _current_version(versions: list[ET.Element], today: str) -> ET.Element | None:
    """Redacción vigente: la última publicada entre las que ya han entrado en vigor.

    El orden en que las da la API no sirve: el art. 243 LEC termina con una
    redacción de julio de 2015 aunque rige la de octubre. Tampoco basta la fecha de
    vigencia: una anulación del Tribunal Constitucional puede tenerla anterior.
    """
    current = None
    for version in versions:
        if version.get("fecha_vigencia", "") > today:
            continue
        if current is None or version.get("fecha_publicacion", "") >= current.get("fecha_publicacion", ""):
            current = version
    return current


def _current_tree(payload: bytes, today: date | None) -> ET.Element:
    """Árbol con solo el texto vigente, sin el estado de la API ni las notas del BOE."""
    root = ET.fromstring(payload)
    day = (today or date.today()).strftime("%Y%m%d")
    data = root.find("data")
    root = root if data is None else data
    for parent in list(root.iter()):
        versions = parent.findall("version")
        current = _current_version(versions, day)
        for version in versions:
            if version is not current:
                parent.remove(version)
        # Las notas («Se modifica por la Ley…») no son texto de la norma y sus
        # fechas y cifras darían apoyo falso.
        for note in parent.findall("blockquote"):
            parent.remove(note)
    return root


def _text(element: ET.Element) -> str:
    return "\n".join(part.strip() for part in element.itertext() if part and part.strip())


def xml_to_text(payload: bytes, today: date | None = None) -> str:
    """Extrae el texto vigente de una norma o de un bloque."""
    return _text(_current_tree(payload, today))


def xml_to_articles(payload: bytes, today: date | None = None) -> list[tuple[str, str]]:
    """Título y texto vigente de cada artículo o disposición de una norma completa."""
    blocks = _current_tree(payload, today).iter("bloque")
    articles = [
        (block.get("titulo", "").strip() or block.get("id", ""), _text(block))
        for block in blocks
        if block.get("tipo") == "precepto"
    ]
    return [(title, text) for title, text in articles if text]


def fetch_articles(boe_id: str, timeout: float = 60.0) -> list[tuple[str, str]]:
    """Descarga una norma completa separada por artículos."""
    payload = _get(f"{BASE_URL}/id/{_validate_id(boe_id)}/texto", "application/xml", timeout)
    return xml_to_articles(payload)


def fetch_text(boe_id: str, block_id: str | None = None, timeout: float = 20.0) -> str:
    """Obtiene el texto consolidado completo o un bloque concreto.

    El texto consolidado del BOE es informativo; para fines jurídicos debe
    consultarse la publicación oficial.
    """
    value = _validate_id(boe_id)
    suffix = f"/texto/bloque/{block_id}" if block_id else "/texto"
    payload = _get(f"{BASE_URL}/id/{value}{suffix}", "application/xml", timeout)
    return xml_to_text(payload)


def official_url(boe_id: str) -> str:
    return f"https://www.boe.es/buscar/act.php?id={_validate_id(boe_id)}"
