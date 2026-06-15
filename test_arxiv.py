
from matcher import PaperMatcher
import json

if __name__ == "__main__":
    matcher = PaperMatcher()
    title = "BERT4Rec: Sequential Recommendation with Bidirectional Encoder Representations from Transformer"
    print(f"[*] Testing arXiv search for: {title}")
    results = matcher.search_arxiv(title)
    print(json.dumps(results, indent=2))
