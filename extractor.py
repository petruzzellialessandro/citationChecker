
import fitz  # PyMuPDF
import re

class CitationExtractor:
    def __init__(self):
        self.ref_keywords = ["References", "Bibliography", "REFERENCES", "BIBLIOGRAPHY"]


    def extract_references_text(self, pdf_path):
        """Locates the References section and returns all text blocks from that point onwards."""
        doc = fitz.open(pdf_path)
        num_pages = len(doc)
        
        found_refs = False
        all_blocks = []
        
        # Search for References header in the last 5 pages
        start_page = max(0, num_pages - 10) # Some long surveys have many references
        for pno in range(start_page, num_pages):
            page = doc.load_page(pno)
            blocks = page.get_text("blocks")
            
            for b in blocks:
                text = b[4].strip()

                if not found_refs:
                    for keyword in self.ref_keywords:
                        # Header pattern: Looking for the word "References" or "Bibliography"
                        # as a standalone word in a block, often at the start
                        if re.search(fr"\b{keyword}\b", text, re.IGNORECASE):
                            found_refs = True
                            # If there is text after the keyword in the same block, include it
                            parts = re.split(fr"\b{keyword}\b", text, flags=re.IGNORECASE)
                            if len(parts) > 1:
                                all_blocks.append(parts[1].strip())
                            break
                elif found_refs:
                    all_blocks.append(text)
        
        doc.close()
        # Join blocks with a space if they look like they were part of the same paragraph, 
        # or newline if they are separate. For splitting, a newline is safer.
        return "\n".join(all_blocks)

    def split_citations(self, text):
        """Splits the references text block into individual citation strings."""
        
        # Pattern 1: [1], [2]
        if re.search(r"^\[\d+\]", text, re.MULTILINE):
            citations = re.split(r"(?m)^(\[\d+\])", text)
            combined = []
            for i in range(1, len(citations), 2):
                combined.append(citations[i] + citations[i+1])
            return [c.strip() for c in combined if len(c.strip()) > 10]
            
        # Pattern 2: [Author et al., Year] or [Author, Year]
        # Robust regex for [Name..., Year]
        author_year_pattern = r"(?m)^(\[[^\]]+, \d{4}[a-z]?\])"
        if re.search(author_year_pattern, text):
            citations = re.split(author_year_pattern, text)
            combined = []
            for i in range(1, len(citations), 2):
                combined.append(citations[i] + citations[i+1])
            return [c.strip() for c in combined if len(c.strip()) > 10]

        # Pattern 3: 1. Author...
        if re.search(r"^\d+\.\s+", text, re.MULTILINE):
            citations = re.split(r"(?m)^(\d+\.\s+)", text)
            combined = []
            for i in range(1, len(citations), 2):
                combined.append(citations[i] + citations[i+1])
            return [c.strip() for c in combined if len(c.strip()) > 10]

        # Pattern 4: Author, Year. Title... (No brackets, start of line)
        # This is riskier. Let's stick with the above for now.

        # If it's just one big block, maybe it failed to split.
        # Fallback to double newline if present
        if "\n\n" in text:
            return [c.strip() for c in text.split("\n\n") if len(c.strip()) > 10]
            
        return [text]

        # If no clear pattern, maybe it's just blocks separated by double newlines or similar
        # Fallback: simple split by lines that look like they start a new citation
        # (e.g. starts with capital letter after a period or something)
        # This is hard. For now, let's return the whole block if no pattern found.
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
            print(f"Citation {i+1}: {c[:100]}...")
