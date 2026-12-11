"""Small unit tests for the parsers, citation resolver, and packager.

Run: python -m pytest tests/   (or python -m unittest discover tests)
"""
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "maryland-law" / "scripts"))

import build_regs  # noqa: E402
import build_statutes  # noqa: E402
import mdlaw  # noqa: E402
import package_skill  # noqa: E402
from common import normalize_text, slugify  # noqa: E402

FRAGMENT = (
    '<html><div style="text-align: center;"><span style="font-weight: bold;">Article - Agriculture</span></div>'
    '<br><br><div class="row"><div class="btn-group" role="group"><button class="btn sub-navbar-button Next">'
    'Next</button></div></div><br><br>&sect;2&ndash;1601.&nbsp;&nbsp;&nbsp;&nbsp;IN EFFECT<br><br>'
    '&nbsp;&nbsp;&nbsp;&nbsp;(a)&nbsp;&nbsp;&nbsp;&nbsp;In this subtitle the following words have the meanings indicated.<br><br>'
    '&nbsp;&nbsp;&nbsp;&nbsp;(b)&nbsp;&nbsp;&nbsp;&nbsp;&ldquo;Fund&rdquo; means the fund under &sect; 2&ndash;1602.<br><br>'
    '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;(1)&nbsp;&nbsp;&nbsp;&nbsp;nested item.<br><br></html>'
)


class TestText(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize_text("“Fund”  means § 2–1602’s"), "\"Fund\" means § 2-1602's")

    def test_slugify(self):
        self.assertEqual(slugify("Health - General"), "health-general")
        self.assertEqual(slugify("Corporations & Associations"), "corporations-and-associations")


class TestStatuteParser(unittest.TestCase):
    def test_fragment(self):
        num, status, body = build_statutes.section_body(build_statutes.parse_fragment(FRAGMENT))
        self.assertEqual(num, "2-1601")
        self.assertEqual(status, "IN EFFECT")
        self.assertEqual(body[0], "(a) In this subtitle the following words have the meanings indicated.")
        self.assertEqual(body[1], '(b) "Fund" means the fund under § 2-1602.')
        self.assertEqual(body[2], "  (1) nested item.")

    def test_title_of(self):
        self.assertEqual(build_statutes.title_of("1-1A-01"), "1")
        self.assertEqual(build_statutes.title_of("10A-101"), "10A")

    def test_const_article(self):
        self.assertEqual(build_statutes.const_article("c11a", "XI-A - Local Legislation")[2],
                         "11a-article-xi-a-local-legislation")


class TestRegsRenderer(unittest.TestCase):
    XML = """<container xmlns="https://open.law/schemas/library">
      <prefix>Chapter</prefix><num>02</num><heading>Test Chapter</heading>
      <section><prefix>Regulation</prefix><num>.01</num><heading>Scope.</heading>
        <para><num>A.</num><text>Applies to <cite path="x">COMAR 26.11.21.06A(4)</cite> things:</text>
          <para><num>(1)</num><text>One; and</text></para>
        </para>
        <text><table><tr><th>H1</th><th>H2</th></tr><tr><td>a</td><td>b|c</td></tr></table></text>
        <annotations><annotation type="History">Effective date: May 1, 2000</annotation>
          <annotation type="History" display="false"/></annotations>
      </section>
    </container>"""

    def test_render(self):
        root = ET.fromstring(self.XML)
        md = build_regs.render_chapter(root, "99.01.02", "Title 99 X", "Subtitle 01 Y", "2026-01-01")
        self.assertIn("## COMAR 99.01.02.01 - Scope.", md)
        self.assertIn("Source: <https://regs.maryland.gov/us/md/exec/comar/99.01.02.01>", md)
        self.assertIn("A. Applies to COMAR 26.11.21.06A(4) things:", md)
        self.assertIn("\n  (1) One; and", md)
        self.assertIn("| H1 | H2 |\n|---|---|\n| a | b\\|c |", md)
        self.assertIn("History: Effective date: May 1, 2000", md)
        self.assertNotIn("\n\n\n", md)


class TestCitations(unittest.TestCase):
    def test_find_article(self):
        for name in ("CR", "Crim. Law", "Criminal Law Article", "criminal-law", "gcr", "Md. Code Ann., Crim. Law"):
            self.assertEqual(mdlaw.find_article(name), ("gcr", "criminal-law"), name)
        self.assertEqual(mdlaw.find_article("Health - General")[0], "ghg")
        self.assertEqual(mdlaw.find_article("Corps. & Ass'ns")[0], "gca")

    @unittest.skipUnless((ROOT / "maryland-law" / "statute" / "real-property").is_dir(), "data not built")
    def test_lookup_against_data(self):
        cases = {
            "RP § 8-203": "Real Property § 8-203",
            "Real Property Article, §8-203": "Real Property § 8-203",
            "COMAR 10.09.24.02": "COMAR 10.09.24.02",
            "COMAR 13A.16.01.02": "COMAR 13A.16.01.02",
            "Md. Const. art. IV, § 1": "Art. IV, § 1",
            "Declaration of Rights art. 24": "Declaration of Rights, Art. 24",
            "Md. Const. art. XI-A, § 1": "Art. XI-A, § 1",
            "COMAR 10.15.03": "# COMAR 10.15.03 - ",
            "Agric. § 9.5-101": "Agriculture § 9.5-101",
        }
        for cite, want in cases.items():
            f, rx, err = mdlaw.lookup(cite)
            self.assertFalse(err, cite)
            m = rx.search(f.read_text(encoding="utf-8"))
            self.assertIsNotNone(m, cite)
            self.assertIn(want, mdlaw.extract(f.read_text(encoding="utf-8"), m).splitlines()[0])

    def test_query_parsing(self):
        terms = mdlaw.parse_query('landlord "security deposit" the 45')
        labels = [t[0] for t in terms]
        self.assertEqual(labels, ["security deposit", "landlord", "45"])
        self.assertTrue(terms[1][1].search("landlords"))
        self.assertFalse(terms[2][1].search("145"))


class TestSplitSections(unittest.TestCase):
    def test_context_and_bounds(self):
        text = "# Chapter A\n\n## Sec 1\n\nbody1\n\n# Chapter B\n\nintro\n\n## Sec 2\n\nbody2\n"
        secs = mdlaw.split_sections(text)
        self.assertEqual([(h, c) for h, _, _, c in secs], [("Sec 1", "Chapter A"), ("Sec 2", "Chapter B")])
        self.assertNotIn("Chapter B", text[secs[0][1]:secs[0][2]])


class TestPinpoints(unittest.TestCase):
    SEC = ("## Md. Code, Test § 1-101\n\nSource: <x>\n\nLead-in:\n\n  (1) one;\n\n  (2) two.\n\n"
           "(b) (1) Bee one\n\n    (i) roman\n\n      1. numbered\n\n### Version: § 1-101 // EFFECTIVE 2030 //\n\n(b) future\n")

    def paths(self):
        lines = self.SEC.split("\n")
        return {lines[i].strip()[:6]: mdlaw.fmt_path("", p) for i, p in mdlaw.line_paths(self.SEC) if lines[i].strip()}

    def test_paths(self):
        p = self.paths()
        self.assertEqual(p["(2) tw"], "(2)")          # unlettered lead-in: no phantom (1)(2)
        self.assertEqual(p["(i) ro"], "(b)(1)(i)")
        self.assertEqual(p["1. num"], "(b)(1)(i)1")   # Maryland style: no parentheses on "1."
        self.assertEqual(p["(b) fu"], "(b)")           # version line resets nesting

    def test_split_pinpoint(self):
        self.assertEqual(mdlaw.split_pinpoint("RP 8-203(e)(4)"), ("RP 8-203", ["e", "4"]))
        self.assertEqual(mdlaw.split_pinpoint("COMAR 10.15.03.06B(7)"), ("COMAR 10.15.03.06", ["B", "7"]))

    def test_version_split_in_builder(self):
        frag = FRAGMENT.replace("nested item.<br><br></html>",
                                "nested item.<br><br>&sect;2&ndash;1601. // EFFECTIVE JULY 1, 2030 //<br><br>"
                                "&nbsp;&nbsp;&nbsp;&nbsp;(a)&nbsp;&nbsp;&nbsp;&nbsp;Future text.<br><br></html>")
        num, status, body = build_statutes.section_body(build_statutes.parse_fragment(frag))
        self.assertIn("### Version: § 2-1601 // EFFECTIVE JULY 1, 2030 //", body)


class TestPending(unittest.TestCase):
    def test_pending_parse(self):
        import tempfile
        old_data, old_cache = mdlaw.DATA, mdlaw._PENDING
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "regs").mkdir()
            (Path(d) / "regs" / "PENDING.md").write_text("x\n```\n30.08.01 53:24 2026-12-21\n```\n", encoding="utf-8")
            mdlaw.DATA, mdlaw._PENDING = Path(d), None
            try:
                self.assertEqual(mdlaw.pending_for("COMAR 30.08.01.01 - Purpose."), ["Md. R. 53:24 (effective 2026-12-21)"])
                self.assertEqual(mdlaw.pending_for("COMAR 10.15.03.06"), [])
                self.assertIn("NOT reflected", mdlaw.pending_warning("# COMAR 30.08.01 - General"))
            finally:
                mdlaw.DATA, mdlaw._PENDING = old_data, old_cache


class TestOAG(unittest.TestCase):
    def test_citations(self):
        import oag_common as oc
        self.assertEqual(oc.citation_parts("110OAG003", "110OAG3"), (110, 3))
        self.assertEqual(oc.citation_parts("78 OAG 008", "78oag003"), (78, 8))
        self.assertIsNone(oc.citation_parts("96-023 Unpublished", "96-023"))
        self.assertEqual(oc.unpublished_number("6-027 Unpublished", "96-027"), "96-027")

    def test_small_caps(self):
        import build_oag
        self.assertEqual(build_oag.fix_small_caps("A UTHORITY T O I NITIATE W ELFARE"), "AUTHORITY TO INITIATE WELFARE")
        self.assertEqual(build_oag.fix_small_caps("A COUNTY MAY ACT"), "A COUNTY MAY ACT")

    def test_lookup_parsing(self):
        m = mdlaw.OAG_CITE.search("110 Op. Att'y Gen. 3, 7 (2025)")
        self.assertEqual(m.groups(), ("110", "3", "7"))
        self.assertEqual(mdlaw.OAG_CITE.search("79 OAG 347").groups()[:2], ("79", "347"))
        self.assertEqual(mdlaw.split_pinpoint("110 Op. Att'y Gen. 3 (2025)")[1], [])


class TestPackager(unittest.TestCase):
    def test_skill_valid(self):
        self.assertEqual(package_skill.validate(ROOT / "maryland-law"), [])


if __name__ == "__main__":
    unittest.main()
