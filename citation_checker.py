
import sys
import json
from pathlib import Path
from extractor import CitationExtractor
from parser import CitationParser
from matcher import PaperMatcher

def main():
    if len(sys.argv) < 2:
        print("Usage: python citation_checker.py <pdf_path> [--limit <n>]")
        sys.exit(1)
        
    pdf_path = sys.argv[1]
    pdf_file = Path(pdf_path)
    limit = None
    if "--limit" in sys.argv:
        idx = sys.argv.index("--limit")
        if len(sys.argv) > idx + 1:
            limit = int(sys.argv[idx+1])
    
    extractor = CitationExtractor()
    parser = CitationParser()
    matcher = PaperMatcher()
    
    print(f"[*] Processing {pdf_path}...")
    
    # 1. Extract References Section
    raw_refs = extractor.extract_references_text(pdf_path)
    if not raw_refs:
        print("[!] No references section found.")
        sys.exit(1)
        
    print(f"[*] Extracted {len(raw_refs)} characters from References section.")
    
    # 2. Split into individual citations
    citation_strings = extractor.split_citations(raw_refs)
    if limit:
        citation_strings = citation_strings[:limit]
    print(f"[*] Found {len(citation_strings)} citation entries.")
    

    # 3. Parse and Match each citation
    print(f"[*] Matching citations using multithreading...")
    results = [None] * len(citation_strings)
    total = len(citation_strings)
    
    from concurrent.futures import ThreadPoolExecutor
    import threading

    print_lock = threading.Lock()
    completed = 0

    def process_citation(idx):
        nonlocal completed
        cit_str = citation_strings[idx]
        parsed = parser.parse(cit_str)
        match_info = matcher.match_citation(parsed)
        
        combined = {
            "index": idx + 1,
            "extracted": parsed,
            "verification": {
                "status": match_info["status"],
                "author_check": match_info.get("author_verification", "N/A"),
                "best_scores": match_info.get("best_scores", {})
            },
            "matched_metadata": match_info.get("match_data"),
            "all_matches": match_info.get("all_matches", [])
        }
        
        with print_lock:
            completed += 1
            print(f"\r[*] Completed {completed}/{total}...", end="", flush=True)
            results[idx] = combined

    # Use a small number of workers to not overwhelm APIs/get 429s too easily
    max_workers = 4 
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        list(executor.map(process_citation, range(total)))
        
    print(f"\n[*] Matching complete.")
    
    # 4. Show summary/results
    print("\n--- Matching Report Summary ---")
    summary = {"match_both": 0, "match_dblp_only": 0, "match_scholar_only": 0, "no_match": 0}
    for res in results:
        if res:
            status = res["verification"]["status"]
            summary[status] = summary.get(status, 0) + 1
        
    for k, v in summary.items():
        print(f"  {k:18}: {v}")

    # Save to JSON
    output_path = pdf_file.with_name(f"{pdf_file.stem}_verified_citations.json")
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\n[*] Detailed report saved to {output_path}")

    # Save Manual Check file (only no_match)
    manual_check_results = [res for res in results if res and res["verification"]["status"] == "no_match"]
    if manual_check_results:
        manual_path = pdf_file.with_name(f"{pdf_file.stem}_manual_check.json")
        with open(manual_path, "w") as f:
            json.dump(manual_check_results, f, indent=2)
        print(f"[*] Manual review required for {len(manual_check_results)} citations. Saved to {manual_path}")

if __name__ == "__main__":
    main()
