
import requests
import difflib
import time
import re
import xml.etree.ElementTree as ET

class PaperMatcher:
    def __init__(self):
        self.dblp_url = "https://dblp.org/search/publ/api"
        self.scholar_url = "https://api.semanticscholar.org/graph/v1/paper/search"
        self.crossref_url = "https://api.crossref.org/works"
        self.arxiv_url = "http://export.arxiv.org/api/query"
        self.headers = {
            "User-Agent": "CitationChecker/1.0 (mailto:alepetruz@example.com)"
        }

    def _clean_text(self, text):
        """Removes punctuation and extra spaces for better matching."""
        if not text:
            return ""
        text = text.lower()
        # Remove hyphenation at end of lines
        text = re.sub(r"(\w)-\s+(\w)", r"\1\2", text)
        # Remove non-alphanumeric chars except space
        text = re.sub(r"[^a-z0-9\s]", " ", text)
        return " ".join(text.split())

    def calculate_similarity(self, s1, s2):
        """Calculates text similarity ratio between two strings."""
        return difflib.SequenceMatcher(None, self._clean_text(s1), self._clean_text(s2)).ratio()

    def search_api(self, api_name, url, params):
        """Helper to make API requests with status logging."""
        try:
            # print(f"[*] Requesting {api_name}...")
            response = requests.get(url, params=params, headers=self.headers, timeout=12)
            if response.status_code == 200:
                # ArXiv returns metadata in XML, handle separately if needed
                if "arxiv" in url:
                    return response.content
                return response.json()
            elif response.status_code == 429:
                # print(f"[!] {api_name} Rate Limit (429)")
                pass
            elif response.status_code == 500:
                # print(f"[!] {api_name} Server Error (500)")
                pass
            else:
                # print(f"[!] {api_name} Status {response.status_code}")
                pass
        except Exception as e:
            # print(f"[!] {api_name} Connection Error: {e}")
            pass
        return None

    def search_dblp(self, title):
        """Searches DBLP."""
        clean_title = re.sub(r"[^a-zA-Z0-9\s]", " ", title)
        query = " ".join(clean_title.split())
        params = {"q": query, "format": "json", "h": 5}
        
        data = self.search_api("DBLP", self.dblp_url, params)
        if not data or not isinstance(data, dict): return []
        
        hits = data.get("result", {}).get("hits", {}).get("hit", [])
        results = []
        for hit in hits:
            info = hit.get("info", {})
            auths_container = info.get("authors", {}).get("author", [])
            auth_list = [auths_container] if isinstance(auths_container, dict) else auths_container
            author_names = [a.get("text") for a in auth_list if isinstance(a, dict)]
            
            results.append({
                "title": info.get("title"),
                "authors": author_names,
                "year": info.get("year"),
                "doi": info.get("doi"),
                "source": "DBLP"
            })
        return results

    def search_semantic_scholar(self, title):
        """Searches Semantic Scholar."""
        params = {"query": title, "limit": 5, "fields": "title,authors,year,url"}
        data = self.search_api("Scholar", self.scholar_url, params)
        if not data or not isinstance(data, dict): return []
        
        hits = data.get("data", [])
        results = []
        for hit in hits:
            results.append({
                "title": hit.get("title"),
                "authors": [a.get("name") for a in hit.get("authors", [])],
                "year": str(hit.get("year")) if hit.get("year") else "",
                "url": hit.get("url"),
                "source": "Scholar"
            })
        return results

    def search_crossref(self, title):
        """Searches CrossRef as a robust backup/alternative."""
        params = {"query.title": title, "rows": 5}
        data = self.search_api("CrossRef", self.crossref_url, params)
        if not data or not isinstance(data, dict): return []
        
        items = data.get("message", {}).get("items", [])
        results = []
        for item in items:
            title_list = item.get("title", [""])
            title_val = title_list[0] if title_list else ""
            auths = []
            for a in item.get("author", []):
                name = f"{a.get('given', '')} {a.get('family', '')}".strip()
                if name: auths.append(name)
            
            results.append({
                "title": title_val,
                "authors": auths,
                "year": str(item.get("created", {}).get("date-parts", [[ ""]])[0][0]),
                "doi": item.get("DOI"),
                "source": "CrossRef"
            })
        return results

    def search_arxiv(self, title, arxiv_id=""):
        """Searches arXiv using their XML API."""
        if arxiv_id:
            # Clean arXiv ID (e.g., arXiv:2303.08774 -> 2303.08774)
            clean_id = re.search(r'\d{4}\.\d{4,5}', arxiv_id)
            if clean_id:
                params = {"id_list": clean_id.group(0), "max_results": 1}
                content = self.search_api("arXiv-ID", self.arxiv_url, params)
                if content:
                    results = self._parse_arxiv_xml(content)
                    if results: return results

        # Title-based fallback
        # arXiv search ti: is very strict. Let's try to just use words or quote the whole thing.
        clean_title = re.sub(r'[^a-zA-Z0-9\s]', ' ', title)
        # Use first 5 meaningful words
        words = [w for w in clean_title.split() if len(w) > 3]
        if words:
            query = f'ti:"{" ".join(words[:5])}"'
        else:
            query = f'ti:"{title[:50]}"'
            
        params = {"search_query": query, "max_results": 5}
        content = self.search_api("arXiv-Title", self.arxiv_url, params)
        if not content or not isinstance(content, (bytes, str)): return []
        
        return self._parse_arxiv_xml(content)

    def _parse_arxiv_xml(self, content):
        """Helper to parse arXiv Atom XML results."""
        try:
            root = ET.fromstring(content)
            ns = {'atom': 'http://www.w3.org/2005/Atom'}
            results = []
            for entry in root.findall('atom:entry', ns):
                title_node = entry.find('atom:title', ns)
                published_node = entry.find('atom:published', ns)
                id_node = entry.find('atom:id', ns)
                
                auths = []
                for author in entry.findall('atom:author', ns):
                    name_node = author.find('atom:name', ns)
                    if name_node is not None:
                        auths.append(name_node.text.strip())
                
                # Check for "no results" - arXiv returns an entry with "No results found" title if not found
                title_text = title_node.text.strip().replace('\n', ' ') if title_node is not None else ""
                if "Error" in title_text or not auths:
                    continue

                results.append({
                    "title": title_text,
                    "authors": auths,
                    "year": published_node.text[:4] if published_node is not None else "",
                    "url": id_node.text.strip() if id_node is not None else "",
                    "source": "arXiv"
                })
            return results
        except Exception:
            return []

    def match_citation(self, parsed_cit):
        """Matches a parsed citation against multiple APIs."""
        title = parsed_cit.get("title")
        if not title or title == "Unknown Title":
            return {"status": "no_match", "reason": "No title extracted"}

        # Use all available APIs
        dblp_results = self.search_dblp(title)
        scholar_results = self.search_semantic_scholar(title)
        crossref_results = self.search_crossref(title)
        arxiv_results = self.search_arxiv(title, arxiv_id=parsed_cit.get("arxiv"))
        
        def find_best(results):
            best = None
            best_score = 0
            for res in results:
                score = self.calculate_similarity(title, res["title"])
                if score > best_score:
                    best_score = score
                    best = res
            return best, best_score

        best_dblp, dblp_score = find_best(dblp_results)
        best_scholar, scholar_score = find_best(scholar_results)
        best_crossref, crossref_score = find_best(crossref_results)
        best_arxiv, arxiv_score = find_best(arxiv_results)
        
        threshold = 0.8
        match_dblp = best_dblp if dblp_score > threshold else None
        match_scholar = best_scholar if scholar_score > threshold else None
        match_crossref = best_crossref if crossref_score > threshold else None
        match_arxiv = best_arxiv if arxiv_score > threshold else None
        
        # Determine Status
        has_dblp = match_dblp is not None
        has_scholar = (match_scholar is not None or match_crossref is not None or match_arxiv is not None)
        
        status = "no_match"
        if has_dblp and has_scholar:
            status = "match_both"
        elif has_dblp:
            status = "match_dblp_only"
        elif has_scholar:
            status = "match_scholar_only"
            
        # Compile match details
        details = []
        if match_dblp: details.append(match_dblp)
        if match_scholar: details.append(match_scholar)
        if match_arxiv: details.append(match_arxiv)
        if match_crossref and not match_scholar: details.append(match_crossref)

        # Basic author check if matched
        author_check = "N/A"
        if details:
            extracted_authors = parsed_cit.get("authors", "").lower()
            match_authors = " ".join(details[0].get("authors", [])).lower()
            # Simple overlap check: check if at least one surname matches
            found_overlap = False
            for part in extracted_authors.replace(",", " ").replace(";", " ").split():
                if len(part) > 3 and part in match_authors:
                    found_overlap = True
                    break
            author_check = "Correct" if found_overlap else "Mismatch/Unclear"

        return {
            "status": status,
            "best_scores": {
                "dblp": round(dblp_score, 2),
                "scholar": round(max(scholar_score, crossref_score, arxiv_score), 2)
            },
            "author_verification": author_check,
            "match_data": details[0] if details else None
        }

if __name__ == "__main__":
    matcher = PaperMatcher()
    test_cit = {
        "title": "BERT4Rec: Sequential Recommendation with Bidirectional Encoder Representations from Transformer",
        "authors": "Sun, F.; Liu, J.; Wu, J.; Pei, C.; Lin, X.; Ou, W.; Jiang, P",
        "year": "2019"
    }
    print("[*] Testing matcher...")
    res = matcher.match_citation(test_cit)
    import json
    print(json.dumps(res, indent=2))
