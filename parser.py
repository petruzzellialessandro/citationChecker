
import re

class CitationParser:

    def __init__(self):
        # Regex to find 4-digit years, possibly with a letter (e.g., 2024a)
        self.year_pattern = re.compile(r"\b(?:19|20)\d{2}[a-z]?\b")




    def parse(self, citation_str):
        """Parses a single citation string into a dictionary of metadata."""
        # Clean up the string: join lines, remove extra whitespace
        text = " ".join(citation_str.split())
        
        # 1. Handle Leading Tag (e.g., [1], [Achiam et al., 2023], or 1.)
        tag_match = re.match(r"^(\[\s*[^\]]+\s*\]|\d+[\.\)])\s*(.*)", text)
        if tag_match:
            tag = tag_match.group(1).strip()
            content = tag_match.group(2).strip()
        else:
            tag = ""
            content = text

        # 2. Extract Year
        years = self.year_pattern.findall(content)
        if tag:
            years_in_tag = self.year_pattern.findall(tag)
            if years_in_tag:
                years = years_in_tag + years
        year = years[0] if years else ""

        # 3. Extract Authors and Title
        # Strategy: Split by period, but join segments that look like initials or parts of names
        raw_segments = [s.strip() for s in content.split(".") if s.strip()]
        
        authors_segments = []
        remaining_segments = []
        
        in_authors = True
        for i, s in enumerate(raw_segments):
            # If we are in the author section, check if this segment looks like names
            if in_authors:
                # Indicators of an author segment:
                # - Contains a semicolon
                # - Is very short (initial)
                # - Contains "et al"
                # - Matches Name, I. pattern
                is_name = (";" in s or "," in s or len(s) <= 3 or "et al" in s.lower() or 
                           re.search(r"^[A-Z]\.?$", s) or re.search(r"^[A-Z][A-Za-z\-]+,\s*[A-Z]$", s))
                
                if is_name or i == 0: # Always include the first segment as part of authors
                    authors_segments.append(s)
                else:
                    in_authors = False
                    remaining_segments.append(s)
            else:
                remaining_segments.append(s)
        
        authors = ". ".join(authors_segments)
        title = "Unknown Title"
        
        # The title is the first long segment in the remaining ones
        for s in remaining_segments:
            # Skip page numbers/years
            if re.fullmatch(r"[\d\–\-]+", s) or self.year_pattern.fullmatch(s):
                continue
            # Skip short venue fragments
            if len(s) < 10:
                continue
            # Probable title
            title = s
            break
            
        # Refine title: if it starts with "In ", and there's another segment, 
        # the previous one might have been the title combined with authors.
        if title.startswith("In ") and len(authors_segments) > 0:
            # Maybe the last author segment actually contained the title?
            last_author = authors_segments[-1]
            if " " in last_author and len(last_author) > 15:
                # Split last author segment if it has a period? No, they were split by period.
                # This depends on the style. If it's "Author. Title", the title is in raw_segments[1].
                pass

        # Final check: if title is still unknown, just take the first remaining segment
        if title == "Unknown Title" and remaining_segments:
            title = remaining_segments[0]

        # Check for ArXiv/DOI
        arxiv_match = re.search(r"arXiv:\d{4}\.\d{4,5}", content, re.IGNORECASE)
        arxiv_id = arxiv_match.group(0) if arxiv_match else ""

        return {
            "tag": tag,
            "authors": authors,
            "title": title,
            "year": year,
            "arxiv": arxiv_id
        }

        # Check for ArXiv/DOI
        arxiv_match = re.search(r"arXiv:\d{4}\.\d{4,5}", content, re.IGNORECASE)
        arxiv_id = arxiv_match.group(0) if arxiv_match else ""

        return {
            "tag": tag,
            "authors": authors,
            "title": title,
            "year": year,
            "arxiv": arxiv_id
        }

if __name__ == "__main__":
    parser = CitationParser()
    test_cases = [
        "[Achiam et al., 2023] Josh Achiam, Steven Adler, Sandhini Agarwal, Lama Ahmad, Ilge Akkaya, Florencia Leoni Ale- man, Diogo Almeida, Janko Altenschmidt, Sam Altman, Shyamal Anadkat, et al. Gpt-4 technical report. arXiv preprint arXiv:2303.08774, 2023.",
        "[3] Yue Chen, Susen Yang, Tong Zhang, Chao Wang, Mingyue Cheng, Chenyi Lei, and Han Li. 2025. Lasso: Large Language Model-based User Simulator for Cross-Domain Recommendation. In Proceedings of the Nineteenth ACM Conference on Recommender Systems. 207–216."
    ]
    for i, tc in enumerate(test_cases):
        print(f"--- Case {i+1} ---")
        res = parser.parse(tc)
        for k, v in res.items():
            if k != "raw":
                print(f"  {k}: {v}")
