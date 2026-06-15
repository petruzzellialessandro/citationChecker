import unittest

from matcher import PaperMatcher
from parser import CitationParser


class CitationParserTests(unittest.TestCase):
    def test_repairs_pdf_hyphenation_and_extracts_identifiers(self):
        parser = CitationParser()
        citation = (
            "[2] Hongru Cai, Yongqi Li, Ruifeng Yuan, Wenjie Wang, Zhen Zhang, "
            "Wenjie Li, and Tat-Seng Chua. 2025. Exploring Training and Inference "
            "Scaling Laws in Genera- tive Retrieval. arXiv:2501.12345v2. "
            "https://doi.org/10.1145/1234567.8901234."
        )

        parsed = parser.parse(citation)

        self.assertEqual(
            parsed["title"],
            "Exploring Training and Inference Scaling Laws in Generative Retrieval"
        )
        self.assertEqual(parsed["arxiv"], "2501.12345v2")
        self.assertEqual(parsed["doi"], "10.1145/1234567.8901234")

    def test_extracts_old_style_arxiv_identifier_from_url(self):
        parser = CitationParser()
        citation = (
            "Doe, J. 2001. A compact test title for parsing. "
            "https://arxiv.org/abs/cs/0112017v1"
        )

        parsed = parser.parse(citation)

        self.assertEqual(parsed["arxiv"], "cs/0112017v1")


class PaperMatcherTests(unittest.TestCase):
    def test_extracts_normalized_surnames_from_common_author_formats(self):
        matcher = PaperMatcher()

        self.assertEqual(
            matcher.extract_author_surnames(
                "Sebastian Böck, Filip Korzeniowski, Jan Schlüter, Florian Krebs, and Gerhard Widmer"
            ),
            ["bock", "korzeniowski", "schluter", "krebs", "widmer"]
        )
        self.assertEqual(
            matcher.extract_author_surnames("Sun, F.; Liu, J.; Wu, J.; Pei, C."),
            ["sun", "liu", "wu", "pei"]
        )

    def test_author_verification_accepts_accent_folded_overlap(self):
        matcher = PaperMatcher()

        self.assertEqual(
            matcher.verify_authors(
                "Sebastian Böck, Filip Korzeniowski, Jan Schlüter",
                ["Sebastian Bock", "Filip Korzeniowski", "Jan Schluter"]
            ),
            "Correct"
        )

    def test_arxiv_title_query_is_term_based(self):
        matcher = PaperMatcher()

        query = matcher._build_arxiv_title_query(
            "Exploring Training and Inference Scaling Laws in Generative Retrieval"
        )

        self.assertIn("ti:exploring", query)
        self.assertIn("ti:generative", query)
        self.assertNotIn('"', query)

    def test_identifier_match_can_succeed_without_title(self):
        class FakeMatcher(PaperMatcher):
            def search_crossref_by_doi(self, doi):
                return [{
                    "title": "A Known Paper",
                    "authors": ["Jane Doe"],
                    "year": "2024",
                    "doi": doi,
                    "source": "CrossRef",
                }]

            def search_dblp(self, title):
                return []

            def search_semantic_scholar(self, title):
                return []

            def search_crossref(self, title):
                return []

            def search_arxiv(self, title, arxiv_id=""):
                return []

        matcher = FakeMatcher()

        result = matcher.match_citation({
            "title": "Unknown Title",
            "authors": "Doe, J.",
            "year": "2024",
            "doi": "10.1234/example",
            "arxiv": "",
        })

        self.assertEqual(result["status"], "match_scholar_only")
        self.assertEqual(result["author_verification"], "Correct")
        self.assertEqual(result["best_scores"]["crossref"], 1.0)

    def test_arxiv_is_used_as_fallback_when_other_sources_are_weak(self):
        class FakeMatcher(PaperMatcher):
            def __init__(self):
                super().__init__()
                self.arxiv_calls = 0

            def search_dblp(self, title):
                return []

            def search_semantic_scholar(self, title):
                return []

            def search_crossref(self, title):
                return []

            def search_crossref_by_doi(self, doi):
                return []

            def search_arxiv(self, title, arxiv_id=""):
                self.arxiv_calls += 1
                return [{
                    "title": title,
                    "authors": ["Jane Doe"],
                    "year": "2024",
                    "url": "https://arxiv.org/abs/2401.12345",
                    "arxiv_id": "2401.12345",
                    "source": "arXiv",
                }]

        matcher = FakeMatcher()

        result = matcher.match_citation({
            "title": "A Known Paper",
            "authors": "Doe, J.",
            "year": "2024",
            "doi": "",
            "arxiv": "",
        })

        self.assertEqual(matcher.arxiv_calls, 1)
        self.assertEqual(result["status"], "match_scholar_only")
        self.assertEqual(result["best_scores"]["arxiv"], 1.0)


if __name__ == "__main__":
    unittest.main()
