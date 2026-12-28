import unittest

from boe_answer_checker.boe import parse_index_xml, resolve_article_block, xml_to_text
from boe_answer_checker.citations import extract_article_refs, extract_boe_ids, extract_quotes
from boe_answer_checker.verify import normalize, verify_answer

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


if __name__ == "__main__":
    unittest.main()
