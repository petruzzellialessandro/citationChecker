
import re

def parse_test(content):
    # Split by period
    raw_segments = [s.strip() for s in content.split(".") if s.strip()]
    
    segments = []
    current = ""
    for s in raw_segments:
        if current:
            current += ". " + s
        else:
            current = s
        
        # If the segment is long or doesn't look like an initial, it might be the end of a block
        # Initials are usually 1-2 chars
        if len(s) > 2:
            segments.append(current)
            current = ""
    if current:
        segments.append(current)
    
    print(f"Segments: {segments}")
    
if __name__ == "__main__":
    cit = "1. Sarwar, B.; Karypis, G.; Konstan, J.; Riedl, J. Item-based collaborative filtering recommendation algorithms. In Proceedings of the 10th International Conference on World Wide Web, Hong Kong, China, 1–5 May 2001; pp. 285–295."
    parse_test(cit)
