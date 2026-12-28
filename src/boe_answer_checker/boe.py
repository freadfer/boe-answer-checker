"""Cliente mínimo para la API de legislación consolidada del BOE."""

from __future__ import annotations

import json
import re
import urllib.request
import xml.etree.ElementTree as ET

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


def xml_to_text(payload: bytes) -> str:
    """Extrae texto legible de una respuesta XML del BOE."""
    root = ET.fromstring(payload)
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
