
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

        # 4. Simple Numbered with Context: 1. \n https or 1. Author
        numbered_pattern = r"(?m)^(\d{1,5}\.\s*(?:\n|[A-Z]|http))"
        if re.search(numbered_pattern, text):
            citations = re.split(numbered_pattern, text)
            combined = []
            for i in range(1, len(citations), 2):
                combined.append(citations[i] + citations[i+1])
            if len(combined) > 5:
                return [c.strip() for c in combined if len(c.strip()) > 15]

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
