"""Cliente mínimo para la API de legislación consolidada del BOE."""

from __future__ import annotations

import json
import re
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass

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
            "User-Agent": "boe-answer-checker/0.1 (+https://github.com/freadfer/boe-answer-checker)",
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


def resolve_article_block(blocks: list[Block], article: str) -> Block:
    """Resuelve «14» o «14 bis» al bloque cuyo título es ese artículo."""
    wanted = _normalize_label(f"articulo {article}")
    for block in blocks:
        if _normalize_label(block.title) == wanted:
            return block
    raise LookupError(f"No se encontró el artículo {article} en el índice del BOE")


def fetch_index(boe_id: str, timeout: float = 20.0) -> list[Block]:
    value = _validate_id(boe_id)
    payload = _get(f"{BASE_URL}/id/{value}/texto/indice", "application/xml", timeout)
    return parse_index_xml(payload)


def xml_to_text(payload: bytes) -> str:
    """Extrae texto legible, usando solo la última versión de cada bloque."""
    root = ET.fromstring(payload)
    versions = list(root.iter("version"))
    if versions:
        # La API devuelve las versiones en orden cronológico; mezclarlas
        # haría que una redacción derogada pareciera apoyo vigente.
        parts = [
            part.strip()
            for part in versions[-1].itertext()
            if part and part.strip()
        ]
        return "\n".join(parts)
    parts = [part.strip() for part in root.itertext() if part and part.strip()]
    return "\n".join(parts)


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
