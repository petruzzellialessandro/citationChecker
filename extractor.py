
import fitz  # PyMuPDF
import re

class CitationExtractor:
    def __init__(self):
        # Broad keywords to find the references section in various document types
        self.ref_keywords = ["References", "Bibliography", "REFERENCES", "BIBLIOGRAPHY", "Appendix D", "Manuscript"]

    def clean_text(self, text):
        """Removes standalone manuscript line numbers while preserving layout spacing."""
        lines = text.split('\n')
        cleaned_lines = []
        for line in lines:
            # Skip lines that are just a manuscript line number (usually 1 to 70)
            # but preserve empty lines (blanks) by not skipping them
            if re.match(r'^\s*\d{1,2}\s*$', line):
                cleaned_lines.append("") # Keep the slot empty to preserve vertical spacing
                continue
            cleaned_lines.append(line)
        return '\n'.join(cleaned_lines)

    def extract_references_text(self, pdf_path):
        """Locates the references section and returns all text from that point onwards."""
        doc = fitz.open(pdf_path)
        num_pages = len(doc)

        found_refs = False
        all_text = ""

        # Search window: For manuscripts and long surveys, the bibliography can be deep.
        search_window = min(num_pages, 85) if num_pages > 30 else 10
        start_search = max(0, num_pages - search_window)

        for pno in range(start_search, num_pages):
            page = doc.load_page(pno)
            text = page.get_text()
            text = self.clean_text(text)

            if not found_refs:
                for keyword in self.ref_keywords:
                    match = re.search(fr"(?i)\n\s*{keyword}\s*\n|\b{keyword}\b", text)
                    if match:
                        found_refs = True
                        all_text += text[match.end():]
                        break
            else:
                all_text += text

        doc.close()

        # Clean up manuscript artifacts like "In review", "Manuscript", etc. at the start
        # These are often page headers that get included with the first reference
        all_text = re.sub(r"^(In review|Manuscript|Author|Submitted|Preprint)[^\n]*\n\s*", "", all_text, flags=re.IGNORECASE)

        return all_text

    def split_citations(self, text):
        """Splits the raw text into individual citation strings using various heuristics."""

        # 1. Numbered Bracket Pattern: [1], [2]
        if re.search(r"(?m)^\[\d{1,4}\]", text):
            citations = re.split(r"(?m)^(\[\d{1,4}\])", text)
            combined = []
            for i in range(1, len(citations), 2):
                combined.append(citations[i] + citations[i+1])
            return [c.strip() for c in combined if len(c.strip()) > 10]

        # 2. Author-Year Tags: [Author et al., 2024]
        author_year_pattern = r"(?m)^(\[[^\]]+, \d{4}[a-z]?\])"
        if re.search(author_year_pattern, text):
            citations = re.split(author_year_pattern, text)
            combined = []
            for i in range(1, len(citations), 2):
                combined.append(citations[i] + citations[i+1])
            return [c.strip() for c in combined if len(c.strip()) > 10]

        # 3. APA style / Author Name Start (Most robust for modern surveys)
        # Surname, I. or Surname, F. F. at start of line
        apa_pattern = r"(?m)^([A-Z][a-zA-Z\s\-']+, [A-Z](?:\.\s?[A-Z])?\.)"
        if re.search(apa_pattern, text):
            citations = re.split(apa_pattern, text)
            combined = []
            if len(citations[0].strip()) > 50:
                combined.append(citations[0])
            for i in range(1, len(citations), 2):
                combined.append(citations[i] + citations[i+1])

            # If the split worked well, return
            if len(combined) > 5:
                return [c.strip() for c in combined if len(c.strip()) > 20]

        # 4a. Numbered pattern with space before period: "1 ." (common in PDFs with embedded line numbers)
        # Matches: "number space period" which is the format when PDFs embed line/page numbers
        numbered_pattern_space = r"(?m)^(\d{1,5}\s+\.)\s*"
        if re.search(numbered_pattern_space, text):
            citations = re.split(numbered_pattern_space, text)
            combined = []
            for i in range(1, len(citations), 2):
                if i+1 < len(citations):
                    combined.append(citations[i] + citations[i+1])

            # Check if we have a meaningful number of citations
            if len(combined) >= 2:  # Accept if at least 2 citations (could be a short doc)
                filtered = []
                for c in combined:
                    c_stripped = c.strip()
                    # Remove embedded line numbers (typically 3-4 digits on their own line)
                    c_stripped = re.sub(r"\n\s*\d{3,4}\s*\n", "\n", c_stripped)
                    c_stripped = re.sub(r"[\n\s]+\d{3,4}\s*$", "", c_stripped)  # Remove trailing line numbers
                    # Remove figure captions
                    c_stripped = re.sub(r"[\n\s]+Figure\s+\d+.*$", "", c_stripped, flags=re.IGNORECASE | re.DOTALL)
                    c_stripped = re.sub(r"[\n\s]+JPEG.*$", "", c_stripped, flags=re.IGNORECASE | re.DOTALL)
                    c_stripped = c_stripped.strip()

                    if not re.search(r"(?i)^(figure|image|jpeg|Frontiers|In review)", c_stripped):
                        if len(c_stripped) > 15:
                            filtered.append(c_stripped)

                # Return if we got meaningful results (at least 2, or all of what we found if in small doc)
                if len(filtered) >= 2 or (len(filtered) >= 1 and len(text) < 2000):
                    return filtered

        # 4b. Simple Numbered with Context: 1. ... 2. or 1. ...
        # This handles numbered citations that may not be at line start
        numbered_pattern = r"(?m)^(\d{1,5}\.\s+)"
        if re.search(numbered_pattern, text):
            citations = re.split(numbered_pattern, text)
            combined = []
            for i in range(1, len(citations), 2):
                if i+1 < len(citations):
                    combined.append(citations[i] + citations[i+1])
            # Accept if we got at least 2 citations, or if it looks like we split well
            if len(combined) >= 2:
                filtered = []
                for c in combined:
                    c_stripped = c.strip()

                    # Remove figure captions that appear at the end
                    # (they might be appended to the previous citation)
                    c_stripped = re.sub(r"[\n\s]+Figure\s+\d+.*$", "", c_stripped, flags=re.IGNORECASE | re.DOTALL)
                    c_stripped = re.sub(r"[\n\s]+JPEG.*$", "", c_stripped, flags=re.IGNORECASE | re.DOTALL)
                    c_stripped = re.sub(r"[\n\s]+Image\s+\d+.*$", "", c_stripped, flags=re.IGNORECASE | re.DOTALL)
                    c_stripped = c_stripped.strip()

                    # Skip if it's entirely a figure/image caption
                    if not re.search(r"(?i)^(figure|image|jpeg)", c_stripped):
                        if len(c_stripped) > 15:
                            filtered.append(c_stripped)
                # Return if we have meaningful citations
                if len(filtered) >= 2 or (len(filtered) == 1 and len(text) < 500):
                    return filtered

        # 4c. Also try splitting inline numbered pattern (e.g., "text 8. Author...")
        # This catches numbers not at line start
        if re.search(r"\s\d{1,5}\.\s+[A-Z][a-zA-Z]", text):
            # Try splitting on numbers followed by capitalized text
            inline_pattern = r"(\s+)(\d{1,5}\.\s+)(?=[A-Z])"
            parts = re.split(inline_pattern, text)
            citations = []
            i = 0
            while i < len(parts):
                if i+2 < len(parts) and re.match(r"\d+\.", parts[i+1]):
                    # Found a number pattern
                    citation_text = parts[i+1] + (parts[i+2] if i+2 < len(parts) else "")
                    i += 3
                    # Continue collecting until next number
                    while i < len(parts):
                        if re.match(r"\s+\d+\.", parts[i]):
                            break
                        citation_text += parts[i]
                        i += 1
                    c_stripped = citation_text.strip()
                    if len(c_stripped) > 15 and not re.search(r"(?i)^(figure|image|jpeg)", c_stripped):
                        citations.append(c_stripped)
                else:
                    i += 1

            if len(citations) > 5:
                return citations

        # 5. Fallback: Table row markers or specific keywords
        # Split by "Scite" or "PubSources" if they look like record ends
        if "Scite" in text or "PubSources" in text:
            blocks = re.split(r"(?i)\n\s*(?:Scite|PubSources)\s*\n", text)
            if len(blocks) > 5:
                return [b.strip() for b in blocks if len(b.strip()) > 30]

        # 6. Fallback: Double newline
        if "\n\n" in text:
            blocks = [c.strip() for c in text.split("\n\n") if len(c.strip()) > 30]
            if len(blocks) > 3:
                return blocks

        return [text]

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        extractor = CitationExtractor()
        raw_text = extractor.extract_references_text(sys.argv[1])
        print(f"--- Raw References Extracted ({len(raw_text)} chars) ---")
        citations = extractor.split_citations(raw_text)
        print(f"--- Found {len(citations)} citations ---")
        for i, c in enumerate(citations[:3]):
            print(f"--- Citation {i+1} ---\n{c[:300]}...\n")
