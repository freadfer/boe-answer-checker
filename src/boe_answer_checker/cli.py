"""Interfaz de línea de comandos."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from datetime import date

from .boe import fetch_articles, fetch_index, fetch_text, official_url, resolve_article_block
from .verify import verify_answer


def _read_answer(path: str) -> tuple[str, str | None]:
    text = Path(path).read_text(encoding="utf-8")
    if path.lower().endswith(".json"):
        data = json.loads(text)
        return str(data["answer"]), data.get("question")
    return text, None


def _print_human(report: dict, question: str | None) -> None:
    if question:
        print(f"Pregunta: {question}\n")
    print(f"Fuente: {report['source']}")
    print(f"Citas BOE detectadas: {', '.join(report['boe_ids_cited']) or 'ninguna'}")
    print(f"Artículos citados: {', '.join(report['article_refs_cited']) or 'ninguno'}")
    summary = report["summary"]
    print(
        "Resumen: "
        f"{summary['supported']} apoyadas, {summary['review']} a revisar, "
        f"{summary['unsupported']} sin apoyo suficiente"
    )
    for quote in report["quotes"]:
        mark = "exacta" if quote["exact_match"] else "no exacta"
        print(f"- Cita {mark} ({quote['token_coverage']:.0%}): {quote['quote']}")
    labels = {"supported": "APOYADA", "review": "REVISAR", "unsupported": "SIN APOYO"}
    for claim in report["claims"]:
        extra = ""
        if claim["missing_numbers"]:
            extra = f" | números no hallados: {', '.join(claim['missing_numbers'])}"
        if claim["article"]:
            extra += f" | contrastada con: {claim['article']}"
        if claim["negation_mismatch"]:
            extra += " | la negación no coincide con la fuente"
        print(f"- [{labels[claim['status']]} {claim['token_coverage']:.0%}] {claim['claim']}{extra}")
    print(f"\n{report['warning']}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="boe-answer-checker",
        description="Coteja respuestas jurídicas con legislación consolidada del BOE.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    check = subparsers.add_parser("check", help="Verifica una respuesta contra una fuente")
    check.add_argument("--answer", required=True, help="Archivo .txt, .md o .json con la respuesta")
    source = check.add_mutually_exclusive_group(required=True)
    source.add_argument("--source-file", help="Archivo local con el texto de la fuente")
    source.add_argument("--boe-id", help="Identificador, por ejemplo BOE-A-1978-31229")
    selector = check.add_mutually_exclusive_group()
    selector.add_argument("--block", help="Bloque del BOE, por ejemplo a14")
    selector.add_argument("--article", help="Artículo a resolver desde el índice, por ejemplo 14 o '14 bis'")
    check.add_argument("--json", action="store_true", help="Salida JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return _check(args)
    except (LookupError, ValueError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2


def _check(args: argparse.Namespace) -> int:
    answer, question = _read_answer(args.answer)
    articles = None
    if args.source_file:
        source_text = Path(args.source_file).read_text(encoding="utf-8")
        source_label = args.source_file
    else:
        block_id = args.block
        article = None
        if args.article:
            block = resolve_article_block(fetch_index(args.boe_id), args.article)
            block_id = block.id
            article = args.article
        if block_id:
            source_text = fetch_text(args.boe_id, block_id)
        else:
            articles = fetch_articles(args.boe_id)
            source_text = "\n".join(text for _, text in articles)
        source_label = official_url(args.boe_id)
    report = verify_answer(answer, source_text, source_label, articles)
    if not args.source_file:
        report["boe"] = {
            "id": args.boe_id.upper(),
            "article": article,
            "block": block_id,
            "consulted_on": date.today().isoformat(),
            "official_url": source_label,
        }
        if articles:
            report["warning"] = (
                "Cada afirmación se ha contrastado con el artículo más parecido de la norma; "
                "comprueba que sea el que corresponde o indícalo con --article. " + report["warning"]
            )
    if question:
        report["question"] = question
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_human(report, question)
    return 0


if __name__ == "__main__":
    sys.exit(main())
