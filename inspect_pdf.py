
import fitz # PyMuPDF
import sys

def inspect_pdf(file_path):
    doc = fitz.open(file_path)
    num_pages = len(doc)
    print(f"File: {file_path}, Pages: {num_pages}")
    
    # Check the last 3 pages (or all if less than 3)
    start_page = max(0, num_pages - 3)
    for i in range(start_page, num_pages):
        page = doc.load_page(i)
        text = page.get_text()
        print(f"--- Page {i+1} ---")
        print(text[:500] + "..." if len(text) > 500 else text)
        
if __name__ == "__main__":
    if len(sys.argv) > 1:
        inspect_pdf(sys.argv[1])
