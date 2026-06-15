
import requests
import difflib
import time
import re
import threading
import unicodedata
import xml.etree.ElementTree as ET
from urllib.parse import quote

class PaperMatcher:
    _arxiv_lock = threading.Lock()
    _last_arxiv_request = 0.0

    def __init__(self):
        self.dblp_url = "https://dblp.org/search/publ/api"
        self.scholar_url = "https://api.semanticscholar.org/graph/v1/paper/search"
        self.crossref_url = "https://api.crossref.org/works"
        self.arxiv_url = "https://export.arxiv.org/api/query"
        self.arxiv_delay_seconds = 3.1
        self.headers = {
            "User-Agent": "CitationChecker/1.0 (mailto:alepetruz@example.com)"
        }
        self.stopwords = {
            "a", "an", "and", "are", "as", "at", "based", "by", "for", "from",
            "in", "into", "of", "on", "or", "the", "to", "towards", "using",
            "via", "with"
        }

    def _clean_text(self, text):
        """Removes punctuation and extra spaces for better matching."""
        if not text:
            return ""
        text = unicodedata.normalize("NFKD", str(text))
        text = "".join(ch for ch in text if not unicodedata.combining(ch))
        text = text.lower()
        # Remove hyphenation at end of lines
        text = re.sub(r"(\w)-\s+(\w)", r"\1\2", text)
        # Remove non-alphanumeric chars except space
        text = re.sub(r"[^a-z0-9\s]", " ", text)
        return " ".join(text.split())

    def calculate_similarity(self, s1, s2):
        """Calculates text similarity ratio between two strings."""
        return difflib.SequenceMatcher(None, self._clean_text(s1), self._clean_text(s2)).ratio()

    def _normalize_name_text(self, text):
        text = unicodedata.normalize("NFKD", str(text or ""))
        text = "".join(ch for ch in text if not unicodedata.combining(ch))
        text = text.lower()
        text = text.replace("’", "'")
        text = re.sub(r"[^a-z\s,;&'\-]", " ", text)
        return " ".join(text.split())

    def _surname_from_author_piece(self, piece):
        piece = self._normalize_name_text(piece)
        if not piece:
            return ""
        piece = re.sub(r"\bet\s+al\b\.?", "", piece).strip(" ,;")
        if not piece:
            return ""
        if "," in piece:
            surname = piece.split(",", 1)[0]
        else:
            tokens = [t for t in re.split(r"\s+", piece) if t and len(t) > 1]
            surname = tokens[-1] if tokens else ""
        surname = surname.strip(" ,;'-")
        if surname in {"and", "et", "al"} or len(surname) < 2:
            return ""
        return surname

    def extract_author_surnames(self, authors):
        """Returns normalized surnames from a string or API author list."""
        if not authors:
            return []
        if isinstance(authors, list):
            pieces = authors
        else:
            authors_text = str(authors)
            surname_initial = re.findall(
                r"\b([A-Z][A-Za-zÀ-ÖØ-öø-ÿ'’\-]+)\s*,\s*[A-Z]\.?(?![a-zÀ-ÖØ-öø-ÿ])(?:\s*[A-Z]\.?(?![a-zÀ-ÖØ-öø-ÿ]))*",
                authors_text
            )
            if surname_initial and (";" in authors_text or len(surname_initial) > 1):
                pieces = surname_initial
            else:
                pieces = re.split(r"\s*;\s*|\s+&\s+|\s+\band\b\s+|\s*,\s*(?=(?:and\s+)?[A-ZÀ-ÖØ-Þ])", authors_text)

        surnames = []
        seen = set()
        for piece in pieces:
            surname = self._surname_from_author_piece(piece)
            if surname and surname not in seen:
                seen.add(surname)
                surnames.append(surname)
        return surnames

    def author_overlap_score(self, extracted_authors, matched_authors):
        extracted = self.extract_author_surnames(extracted_authors)
        matched = self.extract_author_surnames(matched_authors)
        if not extracted or not matched:
            return None
        overlap = set(extracted) & set(matched)
        if not overlap:
            return 0.0
        return len(overlap) / min(len(extracted), len(matched))

    def verify_authors(self, extracted_authors, matched_authors):
        extracted = self.extract_author_surnames(extracted_authors)
        matched = self.extract_author_surnames(matched_authors)
        if not extracted or not matched:
            return "N/A"

        overlap = set(extracted) & set(matched)
        if not overlap:
            return "Mismatch/Unclear"

        overlap_ratio = len(overlap) / min(len(extracted), len(matched))
        first_author_matches = extracted[0] in set(matched)
        if first_author_matches or overlap_ratio >= 0.5 or len(overlap) >= 2:
            return "Correct"
        return "Partial"

    def _respect_arxiv_rate_limit(self):
        """Spaces arXiv API calls across threads."""
        with self._arxiv_lock:
            elapsed = time.monotonic() - self._last_arxiv_request
            if elapsed < self.arxiv_delay_seconds:
                time.sleep(self.arxiv_delay_seconds - elapsed)
            self.__class__._last_arxiv_request = time.monotonic()

    def search_api(self, api_name, url, params):
        """Helper to make API requests with status logging."""
        try:
            if "arxiv" in url:
                self._respect_arxiv_rate_limit()
            # print(f"[*] Requesting {api_name}...")
            response = requests.get(url, params=params, headers=self.headers, timeout=12)
            if response.status_code == 200:
                # ArXiv returns metadata in XML, handle separately if needed
                if "arxiv" in url:
                    return response.content
                try:
                    return response.json()
                except ValueError:
                    return None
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

    def _crossref_item_to_result(self, item):
        title_list = item.get("title", [""])
        title_val = title_list[0] if title_list else ""
        auths = []
        for a in item.get("author", []):
            name = f"{a.get('given', '')} {a.get('family', '')}".strip()
            if name:
                auths.append(name)

        year = ""
        for date_key in ("published-print", "published-online", "issued", "created"):
            date_parts = item.get(date_key, {}).get("date-parts", [])
            if date_parts and date_parts[0]:
                year = str(date_parts[0][0])
                break

        return {
            "title": title_val,
            "authors": auths,
            "year": year,
            "doi": item.get("DOI"),
            "source": "CrossRef"
        }

    def search_crossref_by_doi(self, doi):
        """Retrieves a CrossRef work by DOI."""
        if not doi:
            return []
        data = self.search_api("CrossRef-DOI", f"{self.crossref_url}/{quote(doi, safe='')}", {})
        item = data.get("message") if isinstance(data, dict) else None
        if not isinstance(item, dict):
            return []
        return [self._crossref_item_to_result(item)]

    def search_crossref(self, title):
        """Searches CrossRef as a robust backup/alternative."""
        params = {"query.title": title, "rows": 5}
        data = self.search_api("CrossRef", self.crossref_url, params)
        if not data or not isinstance(data, dict): return []
        
        items = data.get("message", {}).get("items", [])
        return [self._crossref_item_to_result(item) for item in items]

    def _normalize_arxiv_id(self, arxiv_id):
        if not arxiv_id:
            return ""
        arxiv_id = arxiv_id.strip()
        arxiv_id = re.sub(r"(?i)^arxiv:\s*", "", arxiv_id)
        arxiv_id = re.sub(r"(?i)^https?://arxiv\.org/(?:abs|pdf)/", "", arxiv_id)
        arxiv_id = re.sub(r"(?i)\.pdf$", "", arxiv_id)
        return arxiv_id.rstrip(".,;:)])")

    def _build_arxiv_title_query(self, title, broad=False):
        clean_title = self._clean_text(title)
        words = [
            w for w in clean_title.split()
            if len(w) > 2 and w not in self.stopwords and not w.isdigit()
        ]
        if not words:
            return ""

        words = words[:6] if broad else words[:8]
        field = "all" if broad else "ti"
        return " AND ".join(f"{field}:{word}" for word in words)

    def search_arxiv(self, title, arxiv_id=""):
        """Searches arXiv using their XML API."""
        arxiv_id = self._normalize_arxiv_id(arxiv_id)
        if arxiv_id:
            params = {"id_list": arxiv_id, "max_results": 1}
            content = self.search_api("arXiv-ID", self.arxiv_url, params)
            if content:
                results = self._parse_arxiv_xml(content)
                if results:
                    return results

        # Title-based fallback
        query = self._build_arxiv_title_query(title)
        if not query:
            return []

        params = {
            "search_query": query,
            "max_results": 10,
            "sortBy": "relevance",
            "sortOrder": "descending",
        }
        content = self.search_api("arXiv-Title", self.arxiv_url, params)
        if content and isinstance(content, (bytes, str)):
            results = self._parse_arxiv_xml(content)
            if results:
                return results

        broad_query = self._build_arxiv_title_query(title, broad=True)
        if not broad_query or broad_query == query:
            return []
        params["search_query"] = broad_query
        content = self.search_api("arXiv-Title-Broad", self.arxiv_url, params)
        if not content or not isinstance(content, (bytes, str)):
            return []
        return self._parse_arxiv_xml(content)

    def _parse_arxiv_xml(self, content):
        """Helper to parse arXiv Atom XML results."""
        try:
            root = ET.fromstring(content)
            ns = {
                'atom': 'http://www.w3.org/2005/Atom',
                'arxiv': 'http://arxiv.org/schemas/atom'
            }
            results = []
            for entry in root.findall('atom:entry', ns):
                title_node = entry.find('atom:title', ns)
                published_node = entry.find('atom:published', ns)
                id_node = entry.find('atom:id', ns)
                doi_node = entry.find('arxiv:doi', ns)
                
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
                    "arxiv_id": self._normalize_arxiv_id(id_node.text.strip()) if id_node is not None else "",
                    "doi": doi_node.text.strip() if doi_node is not None and doi_node.text else "",
                    "source": "arXiv"
                })
            return results
        except Exception:
            return []

    def _empty_match(self, reason, scores=None):
        return {
            "status": "no_match",
            "reason": reason,
            "best_scores": scores or {
                "dblp": 0,
                "scholar": 0,
                "semantic_scholar": 0,
                "crossref": 0,
                "arxiv": 0,
            },
            "author_verification": "N/A",
            "match_data": None,
            "all_matches": []
        }

    def _year_matches(self, parsed_year, result_year):
        if not parsed_year or not result_year:
            return None
        return str(parsed_year)[:4] == str(result_year)[:4]

    def _find_best(self, parsed_cit, results, identifier_match=False):
        title = parsed_cit.get("title", "")
        has_title = bool(title and title != "Unknown Title")
        parsed_year = parsed_cit.get("year", "")
        extracted_authors = parsed_cit.get("authors", "")
        best = None
        best_title_score = 0.0
        best_rank_score = -1.0

        for res in results:
            result_title = res.get("title") or ""
            if identifier_match and not has_title:
                title_score = 1.0
            elif has_title:
                title_score = self.calculate_similarity(title, result_title)
            else:
                title_score = 0.0
            author_score = self.author_overlap_score(extracted_authors, res.get("authors", []))
            year_match = self._year_matches(parsed_year, res.get("year"))

            rank_score = title_score
            if author_score is not None:
                rank_score += 0.10 * author_score
                if author_score == 0 and title_score < 0.95:
                    rank_score -= 0.10
            if year_match is True:
                rank_score += 0.03
            elif year_match is False and title_score < 0.95:
                rank_score -= 0.03
            if identifier_match:
                rank_score += 0.20

            if rank_score > best_rank_score:
                best_rank_score = rank_score
                best_title_score = title_score
                best = res

        return best, best_title_score

    def match_citation(self, parsed_cit):
        """Matches a parsed citation against multiple APIs."""
        title = parsed_cit.get("title") or ""
        has_title = bool(title and title != "Unknown Title")
        doi = parsed_cit.get("doi", "")
        arxiv_id = parsed_cit.get("arxiv", "")

        if not has_title and not doi and not arxiv_id:
            return self._empty_match("No title or identifier extracted")

        dblp_results = []
        scholar_results = []
        crossref_results = []
        arxiv_results = []

        crossref_identifier_match = False
        arxiv_identifier_match = False

        if doi:
            crossref_results.extend(self.search_crossref_by_doi(doi))
            crossref_identifier_match = bool(crossref_results)

        if arxiv_id:
            arxiv_results.extend(self.search_arxiv(title, arxiv_id=arxiv_id))
            arxiv_identifier_match = bool(arxiv_results)

        if has_title:
            dblp_results = self.search_dblp(title)
            scholar_results = self.search_semantic_scholar(title)
            if not crossref_identifier_match:
                crossref_results.extend(self.search_crossref(title))

        best_dblp, dblp_score = self._find_best(parsed_cit, dblp_results)
        best_scholar, scholar_score = self._find_best(parsed_cit, scholar_results)
        best_crossref, crossref_score = self._find_best(
            parsed_cit,
            crossref_results,
            identifier_match=crossref_identifier_match
        )

        # Avoid unnecessary arXiv API calls. Use it for explicit IDs, then as a fallback
        # when the other title searches do not produce a strong candidate.
        threshold = 0.8
        best_non_arxiv_score = max(dblp_score, scholar_score, crossref_score)
        if has_title and not arxiv_results and best_non_arxiv_score < threshold:
            arxiv_results = self.search_arxiv(title)

        best_arxiv, arxiv_score = self._find_best(
            parsed_cit,
            arxiv_results,
            identifier_match=arxiv_identifier_match
        )

        match_dblp = best_dblp if dblp_score >= threshold else None
        match_scholar = best_scholar if scholar_score >= threshold else None
        match_crossref = best_crossref if crossref_score >= threshold or crossref_identifier_match else None
        match_arxiv = best_arxiv if arxiv_score >= threshold or arxiv_identifier_match else None

        has_dblp = match_dblp is not None
        has_scholar = (match_scholar is not None or match_crossref is not None or match_arxiv is not None)

        status = "no_match"
        if has_dblp and has_scholar:
            status = "match_both"
        elif has_dblp:
            status = "match_dblp_only"
        elif has_scholar:
            status = "match_scholar_only"

        matches = []
        for match, score in (
            (match_dblp, dblp_score),
            (match_scholar, scholar_score),
            (match_crossref, crossref_score),
            (match_arxiv, arxiv_score),
        ):
            if match:
                enriched = dict(match)
                enriched["title_similarity"] = round(score, 2)
                enriched["author_check"] = self.verify_authors(parsed_cit.get("authors", ""), match.get("authors", []))
                matches.append(enriched)

        match_data = None
        if matches:
            match_data = max(
                matches,
                key=lambda m: (
                    m.get("title_similarity", 0),
                    1 if m.get("author_check") == "Correct" else 0,
                    1 if m.get("source") in {"CrossRef", "arXiv"} and (doi or arxiv_id) else 0
                )
            )

        author_check = match_data.get("author_check", "N/A") if match_data else "N/A"
        scores = {
            "dblp": round(dblp_score, 2),
            "scholar": round(max(scholar_score, crossref_score, arxiv_score), 2),
            "semantic_scholar": round(scholar_score, 2),
            "crossref": round(crossref_score, 2),
            "arxiv": round(arxiv_score, 2),
        }

        return {
            "status": status,
            "best_scores": scores,
            "author_verification": author_check,
            "match_data": match_data,
            "all_matches": matches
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
