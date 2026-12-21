import re

_sentence_split = re.compile(r"(?<=[.!?])\s+|\n+")


def chunk_pages(pages: list[str], page_offset: int, size: int, overlap: int) -> list[dict]:
    """Sentence-aware chunking. Each chunk records the 1-based page it starts on."""
    overlap = max(0, min(overlap, size // 2))
    chunks: list[dict] = []
    buf = ""
    buf_page = page_offset + 1
    for i, page in enumerate(pages):
        page_no = page_offset + i + 1
        for sentence in _sentence_split.split(page):
            sentence = sentence.strip()
            if not sentence:
                continue
            while len(sentence) > size:
                if buf:
                    chunks.append({"text": buf, "page": buf_page})
                    buf = ""
                chunks.append({"text": sentence[:size], "page": page_no})
                sentence = sentence[size - overlap :]
            if not buf:
                buf_page = page_no
            if len(buf) + len(sentence) + 1 > size:
                chunks.append({"text": buf, "page": buf_page})
                tail = buf[-overlap:] if overlap else ""
                tail = tail[tail.find(" ") + 1 :] if " " in tail else tail
                buf = f"{tail} {sentence}".strip()
                buf_page = page_no
            else:
                buf = f"{buf} {sentence}".strip()
    if buf:
        chunks.append({"text": buf, "page": buf_page})
    return chunks
