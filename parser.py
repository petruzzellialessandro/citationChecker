
import re

class CitationParser:

    def __init__(self):
        # Regex to find 4-digit years, possibly with a letter (e.g., 2024a)
        self.year_pattern = re.compile(r"\b(?:19|20)\d{2}[a-z]?\b")
        self.doi_pattern = re.compile(r"10\.\d{4,9}/[-._;()/:a-zA-Z0-9]+", re.IGNORECASE)
        self.url_pattern = re.compile(r"https?://[^\s]+")
        self.arxiv_patterns = [
            re.compile(r"(?:arxiv:\s*|https?://arxiv\.org/(?:abs|pdf)/)?(\d{4}\.\d{4,5})(v\d+)?", re.IGNORECASE),
            re.compile(r"(?:arxiv:\s*|https?://arxiv\.org/(?:abs|pdf)/)?([a-z-]+(?:\.[A-Z]{2})?/\d{7})(v\d+)?", re.IGNORECASE),
        ]

    def clean_citation_str(self, citation_str):
        """Cleans noise from the citation string before parsing."""
        # Replace multiple spaces/newlines
        text = " ".join(citation_str.split())
        # Repair common PDF line-break hyphenation after whitespace has been folded.
        text = re.sub(r"(\w)-\s+(\w)", r"\1\2", text)
        # Remove some common noise found in tables
        text = re.sub(r"\b(C9 Scite|PubSources|JA|CP|BC|PP|SLR|Denotes the scope)\b", "", text)
        # Remove manuscript/submission artifacts
        text = re.sub(r"^\s*(In review|Manuscript|Author|Submitted|Preprint)[:\s]*", "", text, flags=re.IGNORECASE)
        # Remove obvious non-citations like "Figure X:"
        text = re.sub(r"(?i)^figure\s+\d+[:\s]|^image\s+\d+[:\s]|^JPEG\s+|^(Page \d+)", "", text)
        # Remove embedded line numbers (e.g., "466", "467" that PDFs add)
        text = re.sub(r"\s+\d{3,4}\s+", " ", text)
        return text.strip()

    def normalize_doi(self, doi):
        """Normalizes DOI fragments extracted from noisy citation text."""
        if not doi:
            return ""
        return doi.rstrip(".,;:)])").lower()

    def extract_arxiv_id(self, text):
        """Extracts new- or old-style arXiv identifiers from citation text or URLs."""
        for pattern in self.arxiv_patterns:
            match = pattern.search(text)
            if match:
                version = match.group(2) or ""
                return f"{match.group(1)}{version}"
        return ""

    def parse(self, citation_str):
        """Parses a single citation string into a dictionary of metadata."""
        text = self.clean_citation_str(citation_str)
        
        # 1. Extract DOI/URL first if present
        doi_match = self.doi_pattern.search(text)
        doi = self.normalize_doi(doi_match.group(0)) if doi_match else ""
        
        url_match = self.url_pattern.search(text)
        url_val = url_match.group(0).rstrip(".,;:)])") if url_match else ""

        # Remove DOI/URL fragments from main body to avoid confusing the title/author logic
        clean_content = text
        if url_val:
             clean_content = clean_content.replace(url_val, "")
        if doi:
             clean_content = re.sub(re.escape(doi), "", clean_content, flags=re.IGNORECASE)

        # 2. Handle Leading Tag (e.g., [1], [Achiam et al., 2023], 1., or 1 .)
        tag_match = re.match(r"^(\[\s*[^\]]+\s*\]|\d+\s?\.\s?|\d+[\.\)])\s*(.*)", clean_content)
        if tag_match:
            tag = tag_match.group(1).strip()
            content = tag_match.group(2).strip()
        else:
            tag = ""
            content = clean_content

        # 3. Extract Year
        years = self.year_pattern.findall(content)
        if tag:
            years_in_tag = self.year_pattern.findall(tag)
            if years_in_tag:
                years = years_in_tag + years
        year = years[0] if years else ""

        # 4. Extract Authors and Title
        # Remove embedded citation numbers first (e.g., "8. Author" -> "Author")
        clean_content = re.sub(r"^\s*\d{1,5}\.\s+", "", content)
        clean_content = re.sub(r"\s+\d{1,5}\.\s+", " ", clean_content)

        # split by common separators, but protect initials
        raw_segments = [s.strip() for s in clean_content.split(".") if s.strip()]

        authors_segments = []
        remaining_segments = []

        in_authors = True
        for i, s in enumerate(raw_segments):
            if in_authors:
                # Indicators of an author segment:
                # - Contains a semicolon or ampersand
                # - Matches Name, I. pattern
                is_name = (";" in s or "&" in s or "," in s or len(s) <= 3 or "et al" in s.lower() or
                           re.search(r"^[A-Z]\.?$", s) or re.search(r"^[A-Z][A-Za-z\-']+,?\s*[A-Z]$", s))

                if is_name or i == 0:
                    authors_segments.append(s)
                else:
                    in_authors = False
                    remaining_segments.append(s)
            else:
                remaining_segments.append(s)

        authors = ". ".join(authors_segments)
        title = "Unknown Title"

        for s in remaining_segments:
            # Skip page numbers/years/standalone digits
            if re.fullmatch(r"[\d\–\-,]+", s) or self.year_pattern.fullmatch(s):
                continue
            if len(s) < 10:
                continue
            title = s
            break

        if title == "Unknown Title" and remaining_segments:
            title = remaining_segments[0]

        arxiv_id = self.extract_arxiv_id(text)

        return {
            "tag": tag,
            "authors": authors,
            "title": title,
            "year": year,
            "arxiv": arxiv_id,
            "doi": doi,
            "url": url_val
        }

if __name__ == "__main__":
    parser = CitationParser()
    test_cases = [
        "75. https://doi.org/10.1186/s12874-025-02528-y Boell, S. K., & Cecez-Kecmanovic, D. (2014). A hermeneutic approach for conducting literature reviews and literature searches. Communications of the Association for Information Systems, 34(1), 2014.",
        "Chen, Y., Yu, J., Yang, S., & Wei, J. (2018). Consumer’s intention to use self-service parcel delivery service in online retailing: An empirical study. Internet Research, 28(2), 500–519. http://doi.org/10.1108/IntR-11-2016-0334"
    ]
    for i, tc in enumerate(test_cases):
        print(f"--- Case {i+1} ---")
        res = parser.parse(tc)
        for k, v in res.items():
            print(f"  {k}: {v}")
