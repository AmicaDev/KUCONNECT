"""Document parsing, table-aware PDF extraction, chunking, and persistence."""
import csv
import io
import logging
import re
from typing import List, Tuple

from .text import normalize_text

logger = logging.getLogger("ku.knowledge")


def chunk_document_text(text: str, chunk_size: int = 600, overlap: int = 100) -> List[str]:
    """Splits plain text or markdown into coherent semantic chunks with overlap."""
    clean = re.sub(r"\r\n|\r", "\n", text or "").strip()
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
    lines = (text or "").split("\n")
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

    if current_q and current_a_lines:
        ans = "\n".join(current_a_lines).strip()
        if len(ans) > 20:
            candidates.append((current_q, ans))

    return candidates


def is_binary_pdf_garbage(text: str) -> bool:
    """Detect raw PDF bytes previously decoded as UTF-8 instead of parsed."""
    if not text:
        return False
    head = text[:800]
    markers = ("%PDF-", "/FlateDecode", "/Filter", "endobj", "endstream")
    hits = sum(1 for m in markers if m in head)
    return "%PDF-" in head or hits >= 2


def _clean_cell(val) -> str:
    return re.sub(r"\s+", " ", str(val or "")).strip()


def _split_cell_lines(val) -> list[str]:
    raw = re.sub(r"\r\n|\r", "\n", str(val or ""))
    return [re.sub(r"\s+", " ", ln).strip() for ln in raw.split("\n") if re.sub(r"\s+", " ", ln).strip()]


_GRID_DAY_RE = re.compile(
    r"^(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)\b",
    re.I,
)
_GRID_TIME_RE = re.compile(
    r"\b\d{1,2}[:.]\d{2}\s*(?:am|pm)?\s*(?:-|–|—|to)\s*\d{1,2}[:.]\d{2}\s*(?:am|pm)?\b",
    re.I,
)
_SECTION_CONTEXT_RE = re.compile(
    r"\b(?:year\s*[1-8]|sem(?:ester)?\s*(?:i{1,3}|[1-3])|diploma|certificate|bcs|bit|bba|evening|weekend|day\s+program)\b",
    re.I,
)
_CELL_LECTURER_RE = re.compile(
    r"^(?:lecturer|instructor|teacher|facilitator|taught\s+by)\s*[:\-]\s*(.+)$|"
    r"^(?:(?:mr|mrs|ms|dr|prof|eng|rev)\.?\s+[A-Z].*)$",
    re.I,
)
_CELL_VENUE_RE = re.compile(
    r"^(?:venue|room|hall|lab|location|block)\s*[:\-]\s*(.+)$|"
    r"\b(?:lab\s*\d+|room\s*[A-Z0-9-]+|hall\s*[A-Z0-9-]+|ict\s*block|lecture\s*theatre|[A-Z]-\d{2,4}|auditorium)\b",
    re.I,
)


def _normalize_section_label(raw: str) -> str:
    txt = re.sub(r"\s+", " ", (raw or "").strip().lstrip("# ").rstrip(":"))
    txt = re.sub(r"\s*[—–\-]+\s*", " ", txt)
    return re.sub(r"\s+", " ", txt).strip()


def _normalize_grid_day(val: str) -> str:
    m = _GRID_DAY_RE.match((val or "").strip())
    if not m:
        return (val or "").strip()
    tok = m.group(0).lower()
    mapping = {
        "mon": "Monday", "monday": "Monday",
        "tue": "Tuesday", "tues": "Tuesday", "tuesday": "Tuesday",
        "wed": "Wednesday", "wednesday": "Wednesday",
        "thu": "Thursday", "thur": "Thursday", "thurs": "Thursday", "thursday": "Thursday",
        "fri": "Friday", "friday": "Friday",
        "sat": "Saturday", "saturday": "Saturday",
        "sun": "Sunday", "sunday": "Sunday",
    }
    return mapping.get(tok, tok.capitalize())


def _parse_timetable_cell(raw_cell) -> tuple[str, str, str]:
    """Extract (course_label, venue, lecturer) from a single multi-line or delimited timetable cell."""
    lines = _split_cell_lines(raw_cell)
    if not lines:
        return "", "", ""
    # Split inline separators if all packed on a single line (e.g., "BIT 1106 ... | Lab 3 | Ms. G. Nansubuga")
    expanded_lines: list[str] = []
    for ln in lines:
        if "|" in ln or ";" in ln:
            sep = "|" if "|" in ln else ";"
            expanded_lines.extend(seg.strip() for seg in ln.split(sep) if seg.strip())
        else:
            expanded_lines.append(ln)

    course_parts: list[str] = []
    venue = ""
    lecturer = ""

    for ln in expanded_lines:
        low = ln.lower()
        if low in ("-", "—", "n/a", "free", "break", "lunch", "lunch break"):
            if len(expanded_lines) == 1:
                return "", "", ""
            continue
        lec_m = _CELL_LECTURER_RE.match(ln)
        if lec_m and not lecturer:
            lecturer = (lec_m.group(1) or ln).strip()
            continue
        if not venue and _CELL_VENUE_RE.search(ln):
            vm = re.match(r"^(?:venue|room|hall|lab|location)\s*[:\-]\s*(.+)$", ln, re.I)
            venue = vm.group(1).strip() if vm else ln
            continue
        course_parts.append(ln)

    course_label = " ".join(course_parts).strip()
    if not course_label and expanded_lines:
        course_label = expanded_lines[0]
    return course_label, venue, lecturer


def _format_grid_timetable_sentence(
    *, section_label: str, day_str: str, time_str: str, course_label: str, venue: str, lecturer: str
) -> str:
    sec_part = f" ({section_label})" if section_label else ""
    parts = [f"Schedule Entry{sec_part}: On {day_str} from {time_str}, {course_label}"]
    if venue and lecturer:
        parts.append(f"takes place at Venue: {venue}, taught by Lecturer: {lecturer}.")
    elif venue:
        parts.append(f"takes place at Venue: {venue}.")
    elif lecturer:
        parts.append(f"is taught by Lecturer: {lecturer}.")
    else:
        parts[-1] = parts[-1].rstrip(".") + "."
    return " ".join(parts)


def _format_table_rows(table: list, *, section_context: str = "") -> str:
    """Format an extracted PDF/DOCX/CSV table into structured sentences (2D grids) or header-bound rows."""
    if not table:
        return ""
    raw_rows = [
        [str(c or "") for c in row]
        for row in table
        if row and any(_clean_cell(c) for c in row)
    ]
    if not raw_rows:
        return ""

    cleaned_rows = [[_clean_cell(c) for c in row] for row in raw_rows]
    header = cleaned_rows[0]

    # Check if Row 0 has time slots and Col 0 has days (standard 2D timetable grid)
    time_cols = sum(1 for c in header[1:] if _GRID_TIME_RE.search(c))
    day_rows = sum(1 for r in cleaned_rows[1:] if r and _GRID_DAY_RE.match(r[0]))
    # Or transposed: Row 0 has days and Col 0 has time slots
    day_cols = sum(1 for c in header[1:] if _GRID_DAY_RE.match(c))
    time_rows = sum(1 for r in cleaned_rows[1:] if r and _GRID_TIME_RE.search(r[0]))

    active_section = _normalize_section_label(section_context) if _SECTION_CONTEXT_RE.search(section_context or "") else ""

    if time_cols >= 2 and day_rows >= 2:
        sentences: list[str] = []
        time_headers = header
        for raw_row, clean_row in zip(raw_rows[1:], cleaned_rows[1:]):
            non_empty = [c for c in clean_row if c]
            if not non_empty:
                continue
            # Detect inline section banner rows inside merged tables (e.g., "Year 2 — Semester I")
            unique_non_empty = list(dict.fromkeys(non_empty))
            if len(unique_non_empty) == 1 and _SECTION_CONTEXT_RE.search(unique_non_empty[0]) and not _GRID_DAY_RE.match(unique_non_empty[0]):
                active_section = _normalize_section_label(unique_non_empty[0])
                continue
            # Detect repeated header rows inside multi-year timetable tables
            if sum(1 for c in clean_row[1:] if _GRID_TIME_RE.search(c)) >= 2:
                time_headers = clean_row
                continue

            day_label = _normalize_grid_day(clean_row[0]) if clean_row and _GRID_DAY_RE.match(clean_row[0]) else ""
            if not day_label:
                continue
            for col_idx in range(1, min(len(raw_row), len(time_headers))):
                slot_header = time_headers[col_idx] if col_idx < len(time_headers) else ""
                if not slot_header or not _GRID_TIME_RE.search(slot_header):
                    continue
                course_label, venue, lecturer = _parse_timetable_cell(raw_row[col_idx])
                if not course_label:
                    continue
                sentences.append(
                    _format_grid_timetable_sentence(
                        section_label=active_section,
                        day_str=day_label,
                        time_str=slot_header,
                        course_label=course_label,
                        venue=venue,
                        lecturer=lecturer,
                    )
                )
        if sentences:
            return "\n".join(sentences)

    if day_cols >= 2 and time_rows >= 2:
        sentences = []
        day_headers = [_normalize_grid_day(h) if _GRID_DAY_RE.match(h) else h for h in header]
        for raw_row, clean_row in zip(raw_rows[1:], cleaned_rows[1:]):
            non_empty = [c for c in clean_row if c]
            unique_non_empty = list(dict.fromkeys(non_empty))
            if len(unique_non_empty) == 1 and _SECTION_CONTEXT_RE.search(unique_non_empty[0]) and not _GRID_TIME_RE.search(unique_non_empty[0]):
                active_section = _normalize_section_label(unique_non_empty[0])
                continue
            slot_label = clean_row[0] if clean_row and _GRID_TIME_RE.search(clean_row[0]) else ""
            if not slot_label:
                continue
            for col_idx in range(1, min(len(raw_row), len(day_headers))):
                day_label = day_headers[col_idx] if col_idx < len(day_headers) else ""
                if not day_label or not _GRID_DAY_RE.match(day_label):
                    continue
                course_label, venue, lecturer = _parse_timetable_cell(raw_row[col_idx])
                if not course_label:
                    continue
                sentences.append(
                    _format_grid_timetable_sentence(
                        section_label=active_section,
                        day_str=day_label,
                        time_str=slot_label,
                        course_label=course_label,
                        venue=venue,
                        lecturer=lecturer,
                    )
                )
        if sentences:
            return "\n".join(sentences)

    # Regular row-based table (e.g., Course Unit Summaries, Fee Structures, Exam Timetables)
    has_header = len(cleaned_rows) > 1 and any(h for h in header) and len(header) >= 2
    lines = []
    if has_header:
        last_group_val = ""
        first_hdr_low = (header[0] or "").lower()
        forward_fill_first = first_hdr_low in (
            "academic level", "level", "year", "day", "weekday", "programme", "program", "campus", "faculty"
        )
        for row in cleaned_rows[1:]:
            row_copy = list(row)
            if forward_fill_first and len(row_copy) >= 2:
                if row_copy[0]:
                    last_group_val = row_copy[0]
                elif last_group_val and any(c for c in row_copy[1:]):
                    row_copy[0] = last_group_val

            row_parts = []
            for idx, cell in enumerate(row_copy):
                if not cell:
                    continue
                col_name = header[idx] if idx < len(header) and header[idx] else f"Col {idx + 1}"
                row_parts.append(f"{col_name}: {cell}")
            if row_parts:
                lines.append(" | ".join(row_parts))
    else:
        for row in cleaned_rows:
            non_empty = [c for c in row if c]
            if non_empty:
                lines.append(" | ".join(non_empty))
    return "\n".join(lines)


_PAGE_NOISE_RE = re.compile(
    r"^\s*(?:page\s*\d+(?:\s*(?:of|/)\s*\d+)?|[-–—]\s*\d+\s*[-–—]|\d+\s*/\s*\d+|\[page\s*\d+\]|\[table\s*\d+\])\s*$",
    re.I,
)


def _strip_page_noise_lines(text: str) -> str:
    kept = [ln for ln in (text or "").splitlines() if not _PAGE_NOISE_RE.match(ln)]
    return "\n".join(kept).strip()


def _strip_running_headers_footers(pages: list[dict]) -> list[dict]:
    """Remove standalone page numbers and repeating multi-page header/footer lines."""
    if not pages:
        return pages

    cleaned = []
    for p in pages:
        txt = _strip_page_noise_lines(re.sub(r"\r\n|\r", "\n", p.get("text") or ""))
        cleaned.append({"page_number": p.get("page_number", 1), "text": txt})

    if len(cleaned) < 2:
        return cleaned

    def _norm_edge(line: str) -> str:
        return re.sub(r"\d+", "#", line.strip().lower())

    top_counts: dict[str, int] = {}
    bot_counts: dict[str, int] = {}
    for p in cleaned:
        lines = [ln.strip() for ln in p["text"].splitlines() if ln.strip()]
        if not lines:
            continue
        first, last = lines[0], lines[-1]
        if len(first) < 120 and "|" not in first:
            k = _norm_edge(first)
            top_counts[k] = top_counts.get(k, 0) + 1
        if len(lines) > 1 and len(last) < 120 and "|" not in last:
            k = _norm_edge(last)
            bot_counts[k] = bot_counts.get(k, 0) + 1

    min_repeat = max(2, len(cleaned) // 2)
    repeating_tops = {k for k, cnt in top_counts.items() if cnt >= min_repeat}
    repeating_bots = {k for k, cnt in bot_counts.items() if cnt >= min_repeat}

    final_pages = []
    for p in cleaned:
        lines = [ln for ln in p["text"].splitlines()]
        # Trim leading blank lines, check top repeating header
        while lines and not lines[0].strip():
            lines.pop(0)
        if lines and len(lines[0].strip()) < 120 and "|" not in lines[0] and _norm_edge(lines[0]) in repeating_tops:
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        if lines and len(lines[-1].strip()) < 120 and "|" not in lines[-1] and _norm_edge(lines[-1]) in repeating_bots:
            lines.pop()
        final_pages.append({"page_number": p["page_number"], "text": "\n".join(lines).strip()})
    return final_pages


def _extract_section_above_table(page, bbox, fallback_section: str = "") -> str:
    """Read the last heading/section line immediately above a pdfplumber table bbox."""
    if not bbox or len(bbox) < 2:
        return fallback_section
    top_y = max(0.0, float(bbox[1]))
    if top_y <= 5.0:
        return fallback_section
    try:
        above_text = (page.within_bbox((0, 0, page.width, top_y)).extract_text(x_tolerance=2, y_tolerance=3) or "").strip()
    except Exception:  # noqa: BLE001
        return fallback_section
    for ln in reversed(above_text.splitlines()):
        clean_ln = ln.strip()
        if clean_ln and _SECTION_CONTEXT_RE.search(clean_ln) and len(clean_ln) <= 95:
            return clean_ln
    return fallback_section


def _extract_pdf_pages(raw_bytes: bytes) -> tuple[list[dict], str]:
    """Extract per-page prose + structured tables from a PDF byte payload using pdfplumber with pypdf fallback."""
    pages: list[dict] = []
    bio = io.BytesIO(raw_bytes)
    plumber_exc = None

    try:
        import pdfplumber

        with pdfplumber.open(bio) as pdf:
            last_section = ""
            for idx, page in enumerate(pdf.pages, start=1):
                parts = []
                try:
                    found_tables = page.find_tables() or []
                except Exception:  # noqa: BLE001
                    found_tables = []

                table_blocks = []
                table_cell_tokens: set[str] = set()
                if found_tables:
                    for tbl_obj in found_tables:
                        try:
                            tbl = tbl_obj.extract() or []
                        except Exception:  # noqa: BLE001
                            tbl = []
                        sec = _extract_section_above_table(page, getattr(tbl_obj, "bbox", None), last_section)
                        if sec:
                            last_section = sec
                        formatted = _format_table_rows(tbl, section_context=sec)
                        if formatted:
                            table_blocks.append(formatted)
                            for row in tbl:
                                row_cells = [_clean_cell(c) for c in (row or []) if _clean_cell(c)]
                                if len(row_cells) >= 2:
                                    table_cell_tokens.add(" ".join(row_cells).lower())
                                for cell in row_cells:
                                    for sub_ln in _split_cell_lines(cell):
                                        if len(sub_ln) >= 4:
                                            table_cell_tokens.add(sub_ln.lower())
                else:
                    try:
                        tables = page.extract_tables() or []
                    except Exception:  # noqa: BLE001
                        tables = []
                    for tbl in tables:
                        formatted = _format_table_rows(tbl, section_context=last_section)
                        if formatted:
                            table_blocks.append(formatted)
                            for row in tbl:
                                row_cells = [_clean_cell(c) for c in (row or []) if _clean_cell(c)]
                                if len(row_cells) >= 2:
                                    table_cell_tokens.add(" ".join(row_cells).lower())

                try:
                    prose = (page.extract_text(x_tolerance=2, y_tolerance=3) or "").strip()
                except Exception:  # noqa: BLE001
                    prose = ""
                if prose:
                    # Capture section heading if present on this page for following pages
                    for ln in prose.splitlines():
                        cln = ln.strip()
                        if cln and _SECTION_CONTEXT_RE.search(cln) and len(cln) <= 95:
                            last_section = cln
                    if table_cell_tokens:
                        filtered_lines = [
                            ln for ln in prose.splitlines()
                            if re.sub(r"\s+", " ", ln).strip().lower() not in table_cell_tokens
                        ]
                        prose = "\n".join(filtered_lines).strip()
                    if prose:
                        parts.append(prose)

                parts.extend(table_blocks)
                combined = "\n\n".join(parts).strip()
                pages.append({"page_number": idx, "text": combined})
    except Exception as exc:  # noqa: BLE001
        plumber_exc = exc
        pages = []

    # Fallback via pypdf if pdfplumber failed completely or yielded empty pages
    has_text = any(len(re.findall(r"[A-Za-z0-9]", p["text"])) >= 10 for p in pages)
    if not pages or not has_text:
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(raw_bytes))
            fallback_pages = []
            for idx, pg in enumerate(reader.pages, start=1):
                txt = (pg.extract_text() or "").strip()
                fallback_pages.append({"page_number": idx, "text": txt})
            if any(len(re.findall(r"[A-Za-z0-9]", p["text"])) >= 10 for p in fallback_pages):
                pages = fallback_pages
            elif not pages:
                pages = fallback_pages
        except Exception as exc:  # noqa: BLE001
            if not pages:
                detail = str(plumber_exc or exc)[:240]
                return [], f"Unable to parse PDF file: {detail}"

    if not pages:
        return [], "PDF contains 0 readable pages."

    pages = _strip_running_headers_footers(pages)
    total_alnum = sum(len(re.findall(r"[A-Za-z0-9]", p["text"])) for p in pages)
    if total_alnum < 10:
        return [], (
            "No extractable text found in PDF. It may be a scanned image-only PDF without an OCR text layer."
        )

    return pages, ""


def _extract_docx_pages(raw_bytes: bytes) -> tuple[list[dict], str]:
    """Extract ordered paragraphs and structured tables (2D grids + row tables) from a .docx payload."""
    try:
        import docx
        from docx.oxml.table import CT_Tbl
        from docx.oxml.text.paragraph import CT_P
        from docx.table import Table
        from docx.text.paragraph import Paragraph
    except Exception as exc:  # noqa: BLE001
        return [], f"DOCX parser unavailable: {str(exc)[:200]}"

    try:
        doc = docx.Document(io.BytesIO(raw_bytes))
    except Exception as exc:  # noqa: BLE001
        return [], f"Could not parse DOCX file: {str(exc)[:200]}"

    blocks: list[str] = []
    active_section = ""
    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            para = Paragraph(child, doc)
            txt = (para.text or "").strip()
            if not txt:
                continue
            if _SECTION_CONTEXT_RE.search(txt) and len(txt) <= 100:
                active_section = txt
            blocks.append(txt)
        elif isinstance(child, CT_Tbl):
            tbl = Table(child, doc)
            rows = [[cell.text or "" for cell in row.cells] for row in tbl.rows]
            formatted = _format_table_rows(rows, section_context=active_section)
            if formatted:
                blocks.append(formatted)

    combined = _strip_page_noise_lines("\n\n".join(blocks))
    if len(re.findall(r"[A-Za-z0-9]", combined)) < 5:
        return [], "Uploaded DOCX document contains no readable content."
    return [{"page_number": 1, "text": combined}], ""


def extract_pages_from_stream(file_stream, filename: str = "", content_type: str = "") -> tuple[list[dict], str]:
    """Extract cleaned page dicts [{page_number, text}] from any uploaded file stream (local or S3)."""
    try:
        if hasattr(file_stream, "seek"):
            file_stream.seek(0)
        raw_bytes = file_stream.read()
    except Exception as exc:  # noqa: BLE001
        return [], f"Could not read uploaded file stream: {str(exc)[:200]}"

    if not raw_bytes:
        return [], "Uploaded file is empty (0 bytes)."

    fname_low = (filename or "").lower()
    ctype_low = (content_type or "").lower()
    is_pdf = fname_low.endswith(".pdf") or "pdf" in ctype_low or raw_bytes.lstrip()[:5] == b"%PDF-"
    if is_pdf:
        return _extract_pdf_pages(raw_bytes)

    if fname_low.endswith(".docx") or "wordprocessingml" in ctype_low:
        return _extract_docx_pages(raw_bytes)

    if fname_low.endswith(".csv") or "csv" in ctype_low:
        try:
            decoded = raw_bytes.decode("utf-8", errors="replace")
            rows = list(csv.reader(io.StringIO(decoded)))
            formatted = _format_table_rows(rows)
            if len(re.findall(r"[A-Za-z0-9]", formatted)) < 5:
                return [], "CSV file contained no readable rows."
            return [{"page_number": 1, "text": formatted}], ""
        except Exception as exc:  # noqa: BLE001
            return [], f"Could not parse CSV file: {str(exc)[:200]}"

    # Plain text / Markdown
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        text = raw_bytes.decode("latin-1", errors="ignore")
    text = re.sub(r"\r\n|\r", "\n", text).strip()
    if is_binary_pdf_garbage(text):
        return _extract_pdf_pages(raw_bytes)
    text = _strip_page_noise_lines(text)
    if len(re.findall(r"[A-Za-z0-9]", text)) < 5:
        return [], "Uploaded text file contains no readable content."
    return [{"page_number": 1, "text": text}], ""


def _is_section_heading(line: str) -> bool:
    """Detect section headings inside PDF prose so unrelated neighboring topics split cleanly."""
    s = (line or "").strip()
    if not s or "|" in s or len(s) > 100:
        return False
    if re.match(r"^#{1,6}\s+\S+", s):
        return True
    if re.match(r"^(?:section|chapter|part|unit|topic|module|article)\s+\d+(?:\.\d+)*[:.\-–\s]+\S+", s, re.I):
        return True
    if re.match(r"^\d+(?:\.\d+){0,2}[.)]\s+[A-Z0-9][^\n]{2,80}$", s) and not (len(s) > 55 and s.endswith(".")):
        return True
    letters = re.findall(r"[A-Za-z]", s)
    if 4 <= len(s) <= 75 and len(letters) >= 2 and s == s.upper() and not s.endswith((".", ",", ";")):
        return True
    return False


def chunk_pages(pages: list[dict], chunk_size: int = 450, overlap: int = 80) -> list[dict]:
    """Split per-page text along section headings (~400-500 chars with ~80-char overlap within sections)."""
    chunks: list[dict] = []
    chunk_idx = 0

    for page in pages:
        page_num = int(page.get("page_number") or 1)
        raw = _strip_page_noise_lines(re.sub(r"\r\n|\r", "\n", page.get("text") or ""))
        if not raw:
            continue
        lines = [ln.rstrip() for ln in raw.split("\n")]
        first_non_empty = next((ln.strip().lstrip("# ").strip() for ln in lines if ln.strip()), "")
        current_heading = first_non_empty[:240]

        current_lines: list[str] = []
        current_len = 0

        def _flush_chunk(body_lines: list[str], heading_text: str):
            nonlocal chunk_idx
            body = "\n".join(body_lines).strip()
            if not body:
                return
            chunks.append(
                {
                    "chunk_index": chunk_idx,
                    "page_number": page_num,
                    "heading": heading_text[:240],
                    "content": body,
                    "normalized_content": normalize_text(body),
                    "token_estimate": max(1, len(body) // 4),
                }
            )
            chunk_idx += 1

        for ln in lines:
            stripped = ln.strip()
            if _is_section_heading(stripped):
                if current_lines:
                    _flush_chunk(current_lines, current_heading)
                    current_lines = []
                    current_len = 0
                current_heading = stripped.lstrip("# ").strip()[:240]
                current_lines = [ln]
                current_len = len(ln) + 1
                continue

            add_len = len(ln) + 1
            if current_lines and current_len + add_len > chunk_size:
                _flush_chunk(current_lines, current_heading)

                overlap_lines: list[str] = []
                overlap_len = 0
                for prev_ln in reversed(current_lines):
                    if overlap_len + len(prev_ln) + 1 > overlap:
                        break
                    overlap_lines.insert(0, prev_ln)
                    overlap_len += len(prev_ln) + 1
                current_lines = overlap_lines + ([ln] if stripped or overlap_lines else [])
                current_len = sum(len(x) + 1 for x in current_lines)
            else:
                current_lines.append(ln)
                current_len += add_len

        if current_lines:
            _flush_chunk(current_lines, current_heading)

    return chunks


def digest_uploaded_document(doc, *, manual_text: str = "", raw_bytes: bytes | None = None, filename: str = ""):
    """Parse uploaded bytes, file stream (local or S3), or manual text and persist focused DocumentChunks."""
    from .models import DocumentChunk, UploadedDocument

    pages: list[dict] = []
    err_reason = ""

    clean_manual = _strip_page_noise_lines((manual_text or "").strip())
    if raw_bytes:
        pages, err_reason = extract_pages_from_stream(
            io.BytesIO(raw_bytes),
            filename=filename or getattr(getattr(doc, "file", None), "name", "") or doc.title,
            content_type=doc.content_type or "",
        )
    elif clean_manual and not is_binary_pdf_garbage(clean_manual):
        pages = [{"page_number": 1, "text": clean_manual}]
    elif doc.file:
        try:
            with doc.file.open("rb") as fh:
                pages, err_reason = extract_pages_from_stream(
                    fh,
                    filename=getattr(doc.file, "name", "") or doc.title,
                    content_type=doc.content_type or "",
                )
        except Exception as exc:  # noqa: BLE001
            err_reason = f"Could not open stored document file: {str(exc)[:220]}"
    elif doc.extracted_text and not is_binary_pdf_garbage(doc.extracted_text):
        cleaned_existing = _strip_page_noise_lines(doc.extracted_text.strip())
        if cleaned_existing:
            pages = [{"page_number": 1, "text": cleaned_existing}]
        else:
            err_reason = "Stored document contains no readable content."
    elif doc.extracted_text and is_binary_pdf_garbage(doc.extracted_text):
        err_reason = "Stored document contains raw binary PDF bytes and no file stream to re-parse. Please re-upload the PDF."
    else:
        err_reason = "No document file or text content available to digest."

    chunks_data = chunk_pages(pages, chunk_size=450, overlap=80) if pages else []

    doc.chunks.all().delete()
    if chunks_data:
        DocumentChunk.objects.bulk_create(
            [
                DocumentChunk(
                    document=doc,
                    chunk_index=c["chunk_index"],
                    page_number=c["page_number"],
                    heading=c["heading"],
                    content=c["content"],
                    normalized_content=c["normalized_content"],
                    token_estimate=c["token_estimate"],
                )
                for c in chunks_data
            ]
        )
        doc.extracted_text = "\n\n".join(
            p["text"] for p in pages if (p.get("text") or "").strip()
        ).strip()
        doc.page_count = len(pages)
        doc.chunk_count = len(chunks_data)
        doc.status = UploadedDocument.DocStatus.READY
        doc.error_message = ""
    else:
        if not err_reason:
            err_reason = "No extractable text found in document."
        if is_binary_pdf_garbage(doc.extracted_text):
            doc.extracted_text = ""
        doc.page_count = len(pages)
        doc.chunk_count = 0
        doc.status = UploadedDocument.DocStatus.FAILED
        doc.error_message = err_reason

    doc.save(
        update_fields=[
            "extracted_text",
            "page_count",
            "chunk_count",
            "status",
            "error_message",
            "updated_at",
        ]
    )
    return doc


def create_and_digest_uploaded_document(*, file_obj=None, manual_text: str = "", **doc_kwargs):
    """Persist an UploadedDocument (tolerating read-only filesystems) and digest it immediately."""
    from .models import UploadedDocument

    raw_bytes = None
    file_name = ""
    if file_obj is not None:
        file_name = getattr(file_obj, "name", "") or ""
        try:
            if hasattr(file_obj, "seek"):
                file_obj.seek(0)
            raw_bytes = file_obj.read()
            if hasattr(file_obj, "seek"):
                file_obj.seek(0)
        except Exception:  # noqa: BLE001
            raw_bytes = None

    create_fields = dict(doc_kwargs)
    create_fields.setdefault("extracted_text", "")
    create_fields.setdefault("chunk_count", 0)
    create_fields.setdefault("status", UploadedDocument.DocStatus.PENDING)
    create_fields.setdefault(
        "file_size_bytes",
        len(raw_bytes) if raw_bytes is not None else (getattr(file_obj, "size", 0) if file_obj else len((manual_text or "").encode("utf-8"))),
    )
    create_fields.setdefault(
        "content_type",
        (getattr(file_obj, "content_type", "") or "application/pdf") if file_obj else "text/plain",
    )

    try:
        doc = UploadedDocument.objects.create(file=file_obj, **create_fields)
    except OSError:
        logger.warning("File storage unavailable (read-only filesystem); digesting %s directly into DB chunks", file_name or create_fields.get("title"))
        doc = UploadedDocument.objects.create(file=None, **create_fields)

    return digest_uploaded_document(doc, manual_text=manual_text, raw_bytes=raw_bytes, filename=file_name)
