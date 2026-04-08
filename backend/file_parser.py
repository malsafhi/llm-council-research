"""Parse uploaded research article files to plain text."""

import re
from pathlib import Path


class UnsupportedFileTypeError(Exception):
    pass


def parse_file(file_path: str, content_type: str) -> str:
    """
    Convert an uploaded file to plain text.

    Args:
        file_path: Absolute path to the uploaded file on disk.
        content_type: MIME type string (e.g. 'application/pdf').

    Returns:
        Extracted plain text string.

    Raises:
        UnsupportedFileTypeError: If the file type is not supported.
    """
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".txt" or content_type == "text/plain":
        return _parse_txt(file_path)
    elif suffix == ".pdf" or content_type == "application/pdf":
        return _parse_pdf(file_path)
    elif suffix in (".docx",) or content_type in (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ):
        return _parse_docx(file_path)
    else:
        raise UnsupportedFileTypeError(
            f"Unsupported file type: {suffix} ({content_type}). "
            "Supported: .txt, .pdf, .docx"
        )


def _parse_txt(file_path: str) -> str:
    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    return _clean_text(text)


def _parse_pdf(file_path: str) -> str:
    import fitz  # pymupdf

    doc = fitz.open(file_path)
    pages = [page.get_text() for page in doc]
    doc.close()
    return _clean_text("\n".join(pages))


def _parse_docx(file_path: str) -> str:
    from docx import Document

    doc = Document(file_path)
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    return _clean_text("\n".join(paragraphs))


def _clean_text(text: str) -> str:
    """Collapse excessive whitespace while preserving paragraph breaks."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    lines = [line.rstrip() for line in text.split("\n")]
    return "\n".join(lines).strip()
