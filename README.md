# Citation Matcher

A tool to extract, parse, and verify research paper citations against academic APIs (DBLP, Semantic Scholar, CrossRef, arXiv) without using LLMs.

## Installation

1. Create a virtual environment:
   ```bash
   python3 -m venv .env
   ```
2. Activate and install dependencies:
   ```bash
   source .env/bin/activate
   pip install -r requirements.txt
   ```

## Usage

### Process a single PDF
```bash
./.env/bin/python citation_checker.py path/to/paper.pdf
```
This generates:
- `_verified_citations.json`: Full match report with scores and metadata.
- `_manual_check.json`: Filtered list of entries that could not be matched automatically.

### Process a folder of PDFs
```bash
chmod +x process_folder.sh
./process_folder.sh /path/to/folder
```

## How it works
1. **Extraction**: Locates the "References" section in the PDF.
2. **Parsing**: Uses structural heuristics to separate authors, titles, and years.
3. **Matching**: Concurrently queries academic APIs using fuzzy title matching and author verification.
4. **Verification**: Scores results and categories them as `match_both`, `match_only`, or `no_match`.
