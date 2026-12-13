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


def _format_table_rows(table: list) -> str:
    """Format an extracted PDF/CSV table into header-bound, readable rows so fees/timetables stay intact."""
    if not table:
        return ""
    cleaned_rows = [[_clean_cell(c) for c in row] for row in table if row and any(_clean_cell(c) for c in row)]
    if not cleaned_rows:
        return ""

    header = cleaned_rows[0]
    has_header = len(cleaned_rows) > 1 and any(h for h in header) and len(header) >= 2
    lines = []
    if has_header:
        lines.append(" | ".join(h or f"Col {idx + 1}" for idx, h in enumerate(header)))
        for row in cleaned_rows[1:]:
            row_parts = []
            for idx, cell in enumerate(row):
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


def _extract_pdf_pages(raw_bytes: bytes) -> tuple[list[dict], str]:
    """Extract per-page prose + tables from a PDF byte payload using pdfplumber with pypdf fallback."""
    pages: list[dict] = []
    bio = io.BytesIO(raw_bytes)
    plumber_exc = None

    try:
        import pdfplumber

        with pdfplumber.open(bio) as pdf:
            for idx, page in enumerate(pdf.pages, start=1):
                parts = []
                try:
                    prose = (page.extract_text(x_tolerance=2, y_tolerance=3) or "").strip()
                except Exception:  # noqa: BLE001
                    prose = ""
                if prose:
                    parts.append(prose)

                try:
                    tables = page.extract_tables() or []
                except Exception:  # noqa: BLE001
                    tables = []
                for t_idx, tbl in enumerate(tables, start=1):
                    formatted = _format_table_rows(tbl)
                    if formatted:
                        parts.append(f"[Table {t_idx}]\n{formatted}")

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

    total_alnum = sum(len(re.findall(r"[A-Za-z0-9]", p["text"])) for p in pages)
    if total_alnum < 10:
        return [], (
            "No extractable text found in PDF. It may be a scanned image-only PDF without an OCR text layer."
        )

    return pages, ""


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
    if len(re.findall(r"[A-Za-z0-9]", text)) < 5:
        return [], "Uploaded text file contains no readable content."
    return [{"page_number": 1, "text": text}], ""


def chunk_pages(pages: list[dict], chunk_size: int = 850, overlap: int = 140) -> list[dict]:
    """Split per-page text into line-respecting chunks carrying page_number and heading metadata."""
    chunks: list[dict] = []
    chunk_idx = 0

    for page in pages:
        page_num = int(page.get("page_number") or 1)
        raw = re.sub(r"\r\n|\r", "\n", page.get("text") or "").strip()
        if not raw:
            continue
        lines = [ln.rstrip() for ln in raw.split("\n")]
        first_non_empty = next((ln.strip() for ln in lines if ln.strip()), "")
        heading = first_non_empty[:240]

        current_lines: list[str] = []
        current_len = 0

        for ln in lines:
            stripped = ln.strip()
            add_len = len(ln) + 1
            if current_lines and current_len + add_len > chunk_size:
                body = "\n".join(current_lines).strip()
                if body:
                    chunks.append(
                        {
                            "chunk_index": chunk_idx,
                            "page_number": page_num,
                            "heading": heading,
                            "content": body,
                            "normalized_content": normalize_text(body),
                            "token_estimate": max(1, len(body) // 4),
                        }
                    )
                    chunk_idx += 1

                # Keep trailing lines within overlap budget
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

        tail = "\n".join(current_lines).strip()
        if tail:
            chunks.append(
                {
                    "chunk_index": chunk_idx,
                    "page_number": page_num,
                    "heading": heading,
                    "content": tail,
                    "normalized_content": normalize_text(tail),
                    "token_estimate": max(1, len(tail) // 4),
                }
            )
            chunk_idx += 1

    return chunks


def digest_uploaded_document(doc, *, manual_text: str = ""):
    """Parse file stream (local or Supabase S3) or manual text and persist indexed DocumentChunks."""
    from .models import DocumentChunk, UploadedDocument

    pages: list[dict] = []
    err_reason = ""

    clean_manual = (manual_text or "").strip()
    if clean_manual and not is_binary_pdf_garbage(clean_manual):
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
        pages = [{"page_number": 1, "text": doc.extracted_text.strip()}]
    elif doc.extracted_text and is_binary_pdf_garbage(doc.extracted_text):
        err_reason = "Stored document contains raw binary PDF bytes and no file stream to re-parse. Please re-upload the PDF."
    else:
        err_reason = "No document file or text content available to digest."

    chunks_data = chunk_pages(pages) if pages else []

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
            f"[Page {p['page_number']}]\n{p['text']}" for p in pages if (p.get("text") or "").strip()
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
