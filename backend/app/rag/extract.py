from pathlib import Path

import pymupdf as fitz

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md", ".csv"}
TEXT_PAGE_CHARS = 3000


def page_count(path: str | Path) -> int:
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        with fitz.open(path) as doc:
            return doc.page_count
    size = path.stat().st_size
    return max(1, -(-size // TEXT_PAGE_CHARS))


def extract_pages(path: str | Path, start: int = 0, end: int | None = None) -> list[str]:
    """Extract raw text for pages [start, end). Plain-text files are split into fixed-size pseudo pages."""
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        with fitz.open(path) as doc:
            end = doc.page_count if end is None else min(end, doc.page_count)
            return [doc.load_page(i).get_text("text") for i in range(start, end)]
    text = path.read_text(encoding="utf-8", errors="ignore")
    pages = [text[i : i + TEXT_PAGE_CHARS] for i in range(0, len(text), TEXT_PAGE_CHARS)] or [""]
    end = len(pages) if end is None else min(end, len(pages))
    return pages[start:end]
