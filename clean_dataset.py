"""
Legal Dataset Cleaner
---------------------
Extracts text from Legal_data_set.pdf, cleans it, and saves it as:
  - data/legal_dataset_clean.txt   (plain cleaned text, for RAG pipeline)
  - data/legal_dataset_chunks.csv  (chunked rows: chunk_id, text)
  - data/legal_dataset_qa.csv      (Q&A pairs extracted from the text, if detectable)

Usage:
    python clean_dataset.py
"""

import re
import csv
import os
import sys

PDF_PATH = os.path.join("data", "Legal_data_set.pdf")
OUT_TXT   = os.path.join("data", "legal_dataset_clean.txt")
OUT_CHUNKS = os.path.join("data", "legal_dataset_chunks.csv")
OUT_QA     = os.path.join("data", "legal_dataset_qa.csv")

CHUNK_SIZE    = 500   # characters per chunk (roughly matches helper.py)
CHUNK_OVERLAP = 50


# ── 1. Extract raw text from PDF ─────────────────────────────────────────────
def extract_text_from_pdf(pdf_path: str) -> str:
    try:
        import pdfplumber
        pages = []
        with pdfplumber.open(pdf_path) as pdf:
            total = len(pdf.pages)
            for i, page in enumerate(pdf.pages, 1):
                txt = page.extract_text()
                if txt:
                    pages.append(txt)
                if i % 10 == 0 or i == total:
                    print(f"  [pdfplumber] Extracted {i}/{total} pages…", end="\r")
        print()
        return "\n".join(pages)
    except ImportError:
        pass

    try:
        from pypdf import PdfReader
    except ImportError:
        from PyPDF2 import PdfReader

    reader = PdfReader(pdf_path)
    total = len(reader.pages)
    pages = []
    for i, page in enumerate(reader.pages, 1):
        txt = page.extract_text()
        if txt:
            pages.append(txt)
        if i % 10 == 0 or i == total:
            print(f"  [PyPDF] Extracted {i}/{total} pages…", end="\r")
    print()
    return "\n".join(pages)


# ── 2. Clean the raw text ─────────────────────────────────────────────────────
def clean_text(raw: str) -> str:
    # Remove null bytes / non-printable control chars (keep newlines/tabs)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", raw)

    # Remove common PDF artefacts: page numbers like "Page 1 of 50", "- 1 -"
    text = re.sub(r"(?im)^\s*[-–]\s*\d+\s*[-–]\s*$", "", text)
    text = re.sub(r"(?im)^\s*page\s+\d+\s*(of\s+\d+)?\s*$", "", text,
                  flags=re.IGNORECASE)

    # Collapse excessive whitespace while preserving paragraph breaks
    # Replace 3+ blank lines with double newline (paragraph break)
    text = re.sub(r"\n{3,}", "\n\n", text)

    # Fix hyphenated line-breaks (word wrap artifacts): "sen-\ntence" → "sentence"
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)

    # Join lines that are soft-wrapped (line doesn't end with sentence-ending punctuation)
    lines = text.split("\n")
    joined = []
    buf = ""
    for line in lines:
        stripped = line.strip()
        if not stripped:
            if buf:
                joined.append(buf.strip())
                buf = ""
            joined.append("")  # preserve blank line = paragraph break
            continue
        if buf and not re.search(r"[.!?:;]\s*$", buf):
            buf += " " + stripped
        else:
            if buf:
                joined.append(buf.strip())
            buf = stripped
    if buf:
        joined.append(buf.strip())

    text = "\n".join(joined)

    # Remove repeated header/footer lines (same line appearing > 5 times)
    line_counts: dict = {}
    for ln in text.split("\n"):
        s = ln.strip()
        if s:
            line_counts[s] = line_counts.get(s, 0) + 1
    boilerplate = {ln for ln, cnt in line_counts.items() if cnt > 5 and len(ln) < 120}
    cleaned_lines = []
    for ln in text.split("\n"):
        if ln.strip() not in boilerplate:
            cleaned_lines.append(ln)
    text = "\n".join(cleaned_lines)

    # Final strip of leading/trailing whitespace
    text = text.strip()
    return text


# ── 3. Chunk the text ─────────────────────────────────────────────────────────
def chunk_text(text: str, size: int = CHUNK_SIZE,
               overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Split on paragraph boundaries first, then hard-split if too long."""
    paragraphs = [p.strip() for p in re.split(r"\n\n+", text) if p.strip()]
    chunks = []
    current = ""
    for para in paragraphs:
        if len(current) + len(para) + 2 <= size:
            current = (current + "\n\n" + para).strip() if current else para
        else:
            if current:
                chunks.append(current)
            # If the paragraph itself is too long, hard-split it
            if len(para) > size:
                start = 0
                while start < len(para):
                    end = start + size
                    chunks.append(para[start:end].strip())
                    start += size - overlap
            else:
                current = para
    if current:
        chunks.append(current)
    return chunks


# ── 4. Extract Q&A pairs (simple heuristic) ───────────────────────────────────
QA_PATTERNS = [
    # "Q: ... A: ..."
    re.compile(r"Q\s*[:\-]\s*(.+?)\s+A\s*[:\-]\s*(.+?)(?=Q\s*[:\-]|\Z)",
               re.DOTALL | re.IGNORECASE),
    # Numbered questions ending with "?"
    re.compile(r"(\d+[\.\)]\s*.+?\?)\s*\n+\s*(.+?)(?=\d+[\.\)]|\Z)", re.DOTALL),
]


def extract_qa_pairs(text: str) -> list[tuple[str, str]]:
    pairs = []
    for pattern in QA_PATTERNS:
        for m in pattern.finditer(text):
            q = m.group(1).strip().replace("\n", " ")
            a = m.group(2).strip().replace("\n", " ")
            # Basic quality filter
            if 10 < len(q) < 500 and 10 < len(a) < 2000:
                pairs.append((q, a))
    return pairs


# ── 5. Main ───────────────────────────────────────────────────────────────────
def main():
    if not os.path.exists(PDF_PATH):
        print(f"ERROR: PDF not found at '{PDF_PATH}'.")
        sys.exit(1)

    print(f"\n{'='*60}")
    print(" Legal Dataset Cleaner")
    print(f"{'='*60}")

    # Step 1: Extract
    print("\n[1/4] Extracting text from PDF…")
    raw_text = extract_text_from_pdf(PDF_PATH)
    print(f"      Raw characters extracted : {len(raw_text):,}")

    if len(raw_text) < 100:
        print("ERROR: Very little text extracted. The PDF may be scanned/image-based.")
        print("       Consider using an OCR tool like pytesseract or Adobe Acrobat.")
        sys.exit(1)

    # Step 2: Clean
    print("\n[2/4] Cleaning text…")
    clean = clean_text(raw_text)
    print(f"      Clean characters          : {len(clean):,}")
    reduction = 100 * (1 - len(clean) / len(raw_text))
    print(f"      Noise removed             : {reduction:.1f}%")

    # Step 3: Save cleaned text
    print(f"\n[3/4] Saving outputs…")
    with open(OUT_TXT, "w", encoding="utf-8") as f:
        f.write(clean)
    print(f"      ✓ Plain text  → {OUT_TXT}")

    # Step 4: Chunk → CSV
    chunks = chunk_text(clean)
    print(f"      Total chunks generated    : {len(chunks):,}")
    with open(OUT_CHUNKS, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["chunk_id", "text"])
        for i, chunk in enumerate(chunks, 1):
            writer.writerow([i, chunk])
    print(f"      ✓ Chunks CSV  → {OUT_CHUNKS}")

    # Step 5: Q&A extraction
    print("\n[4/4] Extracting Q&A pairs…")
    qa_pairs = extract_qa_pairs(clean)
    print(f"      Q&A pairs found           : {len(qa_pairs):,}")
    with open(OUT_QA, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["question", "answer"])
        for q, a in qa_pairs:
            writer.writerow([q, a])
    print(f"      ✓ Q&A CSV     → {OUT_QA}")

    print(f"\n{'='*60}")
    print(" Done! Summary")
    print(f"{'='*60}")
    print(f"  Raw chars    : {len(raw_text):,}")
    print(f"  Clean chars  : {len(clean):,}")
    print(f"  Total chunks : {len(chunks):,}")
    print(f"  Q&A pairs    : {len(qa_pairs):,}")
    print(f"\n  Files saved in: data/")
    print(f"    legal_dataset_clean.txt   – use with the RAG pipeline")
    print(f"    legal_dataset_chunks.csv  – pre-chunked rows for inspection")
    print(f"    legal_dataset_qa.csv      – extracted Q&A pairs")
    print()


if __name__ == "__main__":
    main()
