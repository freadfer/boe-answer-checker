import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path
from unittest import mock

from boe_answer_checker import cli
from boe_answer_checker.boe import Block, parse_index_xml, resolve_article_block, xml_to_text
from boe_answer_checker.citations import extract_article_refs, extract_boe_ids, extract_quotes
from boe_answer_checker.verify import extract_numbers, normalize, split_claims, verify_answer

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    "Los españoles son iguales ante la ley, sin que pueda prevalecer discriminación "
    "alguna por razón de nacimiento, raza, sexo, religión, opinión o cualquier otra "
    "condición o circunstancia personal o social."
)


class TestCitations(unittest.TestCase):
    def test_extracts_boe_id_and_article(self):
        text = "Según el artículo 14 de la Constitución (BOE-A-1978-31229)."
        self.assertEqual(extract_boe_ids(text), ["BOE-A-1978-31229"])
        self.assertEqual(extract_article_refs(text), ["14"])

    def test_extracts_spanish_quotes(self):
        self.assertEqual(extract_quotes("Dice «iguales ante la ley»."), ["iguales ante la ley"])


class TestVerify(unittest.TestCase):
    def test_normalize_removes_accents(self):
        self.assertEqual(normalize("Discriminación, razón."), "discriminacion razon")

    def test_supported_answer_and_exact_quote(self):
        answer = (
            "El artículo 14 establece que los españoles son iguales ante la ley. "
            f"El texto dice: «{SOURCE}»"
        )
        report = verify_answer(answer, SOURCE)
        self.assertTrue(report["quotes"][0]["exact_match"])
        self.assertGreaterEqual(report["summary"]["supported"], 1)

    def test_invented_deadline_is_unsupported(self):
        answer = "La reclamación debe presentarse en un plazo de 30 días desde la notificación."
        report = verify_answer(answer, SOURCE)
        self.assertEqual(report["claims"][0]["status"], "unsupported")
        self.assertEqual(report["claims"][0]["missing_numbers"], ["30"])

    def test_xml_to_text(self):
        payload = b"<norma><bloque><p>Articulo 14</p><p>Iguales ante la ley</p></bloque></norma>"
        self.assertIn("Iguales ante la ley", xml_to_text(payload))

    def test_xml_to_text_uses_latest_version_only(self):
        payload = (
            b"<bloque><version><p>Redaccion antigua</p></version>"
            b"<version><p>Redaccion vigente</p></version></bloque>"
        )
        text = xml_to_text(payload)
        self.assertIn("Redaccion vigente", text)
        self.assertNotIn("Redaccion antigua", text)

    def test_resolves_article_and_bis_from_index(self):
        payload = (
            "<response><data>"
            "<bloque><id>a14</id><titulo>Artículo 14</titulo></bloque>"
            "<bloque><id>a14bis</id><titulo>Artículo 14 bis</titulo></bloque>"
            "</data></response>"
        ).encode()
        blocks = parse_index_xml(payload)
        self.assertEqual(resolve_article_block(blocks, "14").id, "a14")
        self.assertEqual(resolve_article_block(blocks, "14 bis").id, "a14bis")
        with self.assertRaises(LookupError):
            resolve_article_block(blocks, "99")

    def test_whole_law_keeps_every_block(self):
        payload = (
            b"<texto><bloque><version><p>Uno viejo</p></version><version><p>Uno vigente</p></version></bloque>"
            b"<bloque><version><p>Dos vigente</p></version></bloque></texto>"
        )
        self.assertEqual(xml_to_text(payload), "Uno vigente\nDos vigente")

    def test_choice_of_version_follows_real_boe_cases(self):
        def text(*versions):
            xml = "".join(
                f'<version fecha_publicacion="{p}" fecha_vigencia="{v}"><p>{name}</p></version>'
                for name, p, v in versions
            )
            return xml_to_text(f"<bloque>{xml}</bloque>".encode(), date(2026, 12, 29))

        # Art. 243 LEC: la redacción de octubre de 2015 va antes que la de julio
        self.assertEqual(text(("octubre", "20151006", "20151007"), ("julio", "20150722", "20151001")), "octubre")
        # Art. 439 LEC: anulación publicada después, con vigencia anterior
        self.assertEqual(text(("reforma", "20250103", "20250403"), ("anulado", "20250228", "20250228")), "anulado")
        # Art. 573 LEC: reforma publicada que aún no está en vigor
        self.assertEqual(text(("vigente", "20000108", "20010108"), ("futura", "20261125", "20270125")), "vigente")

    def test_whole_law_is_compared_article_by_article(self):
        payload = (
            '<response><data><texto>'
            '<bloque id="ti" tipo="encabezado" titulo="TÍTULO I"><version><p>TÍTULO I</p></version></bloque>'
            '<bloque id="a1" tipo="precepto" titulo="Artículo 1"><version>'
            '<p>La tasación de costas podrá ser impugnada en el plazo de diez días.</p></version></bloque>'
            '<bloque id="a2" tipo="precepto" titulo="Artículo 2"><version>'
            '<p>El demandado contestará en el plazo de veinte días.</p></version></bloque>'
            '</texto></data></response>'
        ).encode()

        def check(answer):
            with mock.patch("boe_answer_checker.boe._get", return_value=payload), \
                    tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()) as out:
                path = Path(folder, "r.txt")
                path.write_text(answer, encoding="utf-8")
                cli.main(["check", "--answer", str(path), "--boe-id", "BOE-A-2000-323", "--json"])
            claim = json.loads(out.getvalue())["claims"][0]
            return claim["status"], claim["article"], claim["missing_numbers"]

        self.assertEqual(check("La tasación de costas podrá ser impugnada en diez días."),
                         ("supported", "Artículo 1", []))
        # Los 20 días existen en la norma, pero en otro artículo
        self.assertEqual(check("La tasación de costas podrá ser impugnada en veinte días."),
                         ("unsupported", "Artículo 1", ["20"]))

    def test_api_status_and_editorial_notes_are_not_law(self):
        payload = (
            b"<response><status><code>200</code><text>ok</text></status><data><bloque><version>"
            b"<p>Texto</p><blockquote><p>Se modifica por la Ley 42/2015</p></blockquote>"
            b"</version></bloque></data></response>"
        )
        self.assertEqual(xml_to_text(payload), "Texto")

    def test_resolves_titles_written_in_words(self):
        titles = ["Artículo primero", "Artículo ciento uno", "Artículo ciento ochenta y tres",
                  "Artículo veintidós quáter"]
        blocks = [Block(str(i), title) for i, title in enumerate(titles)]
        found = [resolve_article_block(blocks, a).id for a in ("1", "101", "183", "22 quater")]
        self.assertEqual(found, ["0", "1", "2", "3"])


class TestFalsosResultados(unittest.TestCase):
    def test_negated_claim_is_not_supported(self):
        claim = verify_answer("Los españoles no son iguales ante la ley.", SOURCE)["claims"][0]
        self.assertEqual(claim["status"], "review")
        self.assertTrue(claim["negation_mismatch"])

    def test_abbreviations_and_thousands_do_not_split_claims(self):
        text = "Conforme al art. 394.3 de la LEC, la cuantía máxima será de 18.000 euros."
        self.assertEqual(split_claims(text), [text])

    def test_numbers_in_words_match_digits(self):
        self.assertEqual(extract_numbers("veinte días y cuarenta y cinco euros"), {"20", "45"})
        self.assertEqual(extract_numbers("seis mil quinientos euros"), extract_numbers("6.500 euros"))
        source = "La parte podrá impugnar la tasación en el plazo de diez días."
        ok = verify_answer("La parte podrá impugnar la tasación en 10 días.", source)["claims"][0]
        bad = verify_answer("La parte podrá impugnar la tasación en veinte días.", source)["claims"][0]
        self.assertEqual((ok["status"], ok["missing_numbers"]), ("supported", []))
        self.assertEqual((bad["status"], bad["missing_numbers"]), ("unsupported", ["20"]))

    def test_article_lists(self):
        self.assertEqual(extract_article_refs("arts. 394, 395 y 245 LEC; artículos 14 bis y 15"),
                         ["394", "395", "245", "14 bis", "15"])


class TestArticuloCitado(unittest.TestCase):
    ARTICLES = [
        ("Artículo 1", "La tasación se trasladará a las partes por plazo común de diez días."),
        ("Artículo dos", "El recurso se interpondrá en veinte días ante el tribunal."),
    ]

    def claim(self, text):
        return verify_answer(text, "", articles=self.ARTICLES)["claims"][0]

    def test_wrong_article_is_not_hidden_by_a_better_match(self):
        text = "La tasación se trasladará a las partes por plazo común de diez días"
        self.assertEqual(self.claim(text)["status"], "supported")
        self.assertEqual(self.claim(f"{text} (art. 1.3)")["status"], "supported")
        wrong = self.claim(f"{text} (art. 2)")
        self.assertEqual((wrong["status"], wrong["article"]), ("unsupported", "Artículo dos"))

    def test_article_not_in_the_law_needs_review(self):
        check = self.claim("La tasación se trasladará a las partes por plazo común de diez días (art. 99)")
        self.assertEqual(check["status"], "review")
        self.assertTrue(check["cited_article_missing"])

    def test_markdown_report(self):
        out = io.StringIO()
        with redirect_stdout(out):
            cli.main(["check", "--answer", str(ROOT / "examples/answer-unsupported.json"),
                      "--source-file", str(ROOT / "examples/source-constitucion-art14.txt"), "--markdown"])
        self.assertIn("| Resultado | Afirmación | Observaciones |", out.getvalue())
        self.assertIn("| Sin apoyo |", out.getvalue())


if __name__ == "__main__":
    unittest.main()
