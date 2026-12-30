"""Open a PDF and return its text lines and tables, page by page. Nothing else.

Uses pdfplumber. Bad files raise PdfReadError with a message an officer can understand.
"""

import io
from dataclasses import dataclass, field

import pdfplumber


class PdfReadError(Exception):
    """The file could not be read as a digital PDF."""


@dataclass
class Page:
    number: int                                   # 1-based page number
    lines: list[str]                              # text lines, top to bottom
    tables: list[list[list[str | None]]] = field(default_factory=list)  # rows of cells


def read_pdf(data: bytes, name: str = "file") -> list[Page]:
    if not data:
        raise PdfReadError(f"{name} is empty.")
    if not data.startswith(b"%PDF"):
        raise PdfReadError(f"{name} is not a PDF file.")
    try:
        pages = []
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for i, page in enumerate(pdf.pages, start=1):
                text = page.extract_text() or ""
                lines = [line.strip() for line in text.splitlines() if line.strip()]
                pages.append(Page(number=i, lines=lines, tables=page.extract_tables()))
    except Exception as exc:  # damaged, encrypted or otherwise unreadable
        raise PdfReadError(f"{name} could not be opened as a PDF ({type(exc).__name__}).") from exc
    if not any(p.lines for p in pages):
        raise PdfReadError(f"{name} has no readable text. It may be a scanned image; "
                           "this version reads digital PDFs only.")
    return pages
