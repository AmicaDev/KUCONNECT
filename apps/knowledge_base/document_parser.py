import re
from typing import List, Tuple


def chunk_document_text(text: str, chunk_size: int = 600, overlap: int = 100) -> List[str]:
    """Splits plain text or markdown into coherent semantic chunks with overlap."""
    clean = re.sub(r"\r\n|\r", "\n", text).strip()
    if not clean:
        return []

    paragraphs = clean.split("\n\n")
    chunks = []
    current_chunk = []
    current_len = 0

    for p in paragraphs:
        p = p.strip()
        if not p:
            continue
        p_len = len(p)
        if current_len + p_len > chunk_size and current_chunk:
            chunks.append("\n\n".join(current_chunk))
            # keep last paragraph for overlap if reasonable
            current_chunk = [current_chunk[-1], p] if len(current_chunk[-1]) < overlap else [p]
            current_len = sum(len(x) for x in current_chunk)
        else:
            current_chunk.append(p)
            current_len += p_len

    if current_chunk:
        chunks.append("\n\n".join(current_chunk))
    return chunks


def extract_candidate_faqs(text: str) -> List[Tuple[str, str]]:
    """Heuristically extracts candidate FAQ questions and answers from structured documents or policies."""
    candidates = []
    lines = text.split("\n")
    current_q = None
    current_a_lines = []

    for line in lines:
        line_str = line.strip()
        # Look for questions ending with '?' or starting with Q: or Section headers
        if re.match(r"^(Q\d*[:.]|\d+[\.)]|FAQ:|\*\*Q:|\#+)?\s*([A-Z].*\?)$", line_str, re.IGNORECASE):
            if current_q and current_a_lines:
                ans = "\n".join(current_a_lines).strip()
                if len(ans) > 20:
                    candidates.append((current_q, ans))
            clean_q = re.sub(r"^(Q\d*[:.]|\d+[\.)]|FAQ:|\*\*Q:|\#+)\s*", "", line_str).strip("* ")
            current_q = clean_q
            current_a_lines = []
        elif current_q:
            if line_str:
                current_a_lines.append(line_str)
            elif current_a_lines:
                # empty line after some answer lines
                pass

    if current_q and current_a_lines:
        ans = "\n".join(current_a_lines).strip()
        if len(ans) > 20:
            candidates.append((current_q, ans))

    return candidates
