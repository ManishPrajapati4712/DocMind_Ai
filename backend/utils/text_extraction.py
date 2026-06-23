"""
Text extraction from PDF, DOCX, and TXT files.
"""
import os
import re
from pathlib import Path


def extract_text(file_path: str, file_type: str) -> str:
    """Extract plain text from a document file."""
    file_type = file_type.upper()
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    if file_type == "PDF":
        return _extract_pdf(path)
    elif file_type == "DOCX":
        return _extract_docx(path)
    elif file_type == "TXT":
        return _extract_txt(path)
    else:
        raise ValueError(f"Unsupported file type: {file_type}")


def _extract_pdf(path: Path) -> str:
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        pages = []
        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            if text:
                pages.append(f"[Page {i + 1}]\n{text}")
        return "\n\n".join(pages)
    except Exception as e:
        raise RuntimeError(f"Failed to extract PDF text: {e}") from e


def _extract_docx(path: Path) -> str:
    try:
        from docx import Document
        doc = Document(str(path))
        paragraphs = []
        for i, para in enumerate(doc.paragraphs):
            if para.text.strip():
                paragraphs.append(f"[Paragraph {i + 1}]\n{para.text.strip()}")
        return "\n\n".join(paragraphs)
    except Exception as e:
        raise RuntimeError(f"Failed to extract DOCX text: {e}") from e


def _extract_txt(path: Path) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
        # Number paragraphs
        paragraphs = [p.strip() for p in content.split("\n\n") if p.strip()]
        return "\n\n".join(
            f"[Paragraph {i + 1}]\n{p}" for i, p in enumerate(paragraphs)
        )
    except Exception as e:
        raise RuntimeError(f"Failed to extract TXT: {e}") from e


def clean_text(text: str) -> str:
    """Remove excessive whitespace and control characters."""
    text = re.sub(r'\x00', '', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r' {3,}', '  ', text)
    return text.strip()
