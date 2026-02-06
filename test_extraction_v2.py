
import fitz
import re

def clean_manuscript_text(text):
    # Remove line numbers (often 1-65 on a single line)
    lines = text.split('\n')
    cleaned_lines = []
    for line in lines:
        if re.match(r'^\s*\d{1,2}\s*$', line):
            continue
        cleaned_lines.append(line)
    return '\n'.join(cleaned_lines)

def extract_references_v2(pdf_path):
    doc = fitz.open(pdf_path)
    num_pages = len(doc)
    
    ref_keywords = ["References", "Bibliography", "Appendix D"] # Added Appendix D for this case
    
    found_refs = False
    all_text = ""
    
    # Search from the back, but with a larger window for long docs
    search_window = min(num_pages, 80) if num_pages > 50 else num_pages
    start_page = num_pages - search_window
    
    print(f"[*] Searching from page {start_page+1} to {num_pages}")
    
    for pno in range(start_page, num_pages):
        page = doc.load_page(pno)
        text = page.get_text()
        text = clean_manuscript_text(text)
        
        if not found_refs:
            # Check for header
            for kw in ref_keywords:
                match = re.search(fr'\b{kw}\b', text, re.IGNORECASE)
                if match:
                    print(f"[*] Found header '{kw}' on page {pno+1}")
                    found_refs = True
                    all_text += text[match.end():]
                    break
        else:
            all_text += text
            
    doc.close()
    return all_text

if __name__ == "__main__":
    pdf = "Survey/ISFI-D-25-02159_reviewer.pdf"
    raw = extract_references_v2(pdf)
    print(f"[*] Extracted {len(raw)} chars")
    # Show last few chars
    print("--- Sample ---")
    print(raw[:500] + "...")
