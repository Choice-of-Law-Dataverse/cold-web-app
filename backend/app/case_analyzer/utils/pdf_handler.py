"""PDF text extraction using pymupdf4llm."""

import logging
import tempfile
from pathlib import Path

import pymupdf
import pymupdf4llm

logger = logging.getLogger(__name__)


def is_pdf(content: bytes) -> bool:
    """Tell whether PyMuPDF, which extracts the text later, can open the content as a PDF."""
    try:
        with pymupdf.open(stream=content, filetype="pdf") as document:
            return bool(document.is_pdf)
    except pymupdf.FileDataError:
        return False


def extract_text_from_pdf(pdf_bytes: bytes, pages: list[int] | None = None) -> str:
    """
    Extract text from PDF bytes using pymupdf4llm.

    Args:
        pdf_bytes: PDF file content as bytes
        pages: Optional list of 0-based page indices to extract; None extracts all pages

    Returns:
        Extracted text as markdown string

    Raises:
        ValueError: If PDF extraction fails
    """
    try:
        # pymupdf4llm.to_markdown() requires a file path, so write to temp file
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp_file:
            tmp_file.write(pdf_bytes)
            tmp_path = Path(tmp_file.name)

        try:
            markdown_text = pymupdf4llm.to_markdown(str(tmp_path), pages=pages)

            if isinstance(markdown_text, str):
                return markdown_text
            return "\n".join(str(item) for item in markdown_text)
        finally:
            # Clean up temp file
            tmp_path.unlink(missing_ok=True)

    except Exception as e:
        error_msg = f"Failed to extract text from PDF: {e!s}"
        logger.exception(error_msg)
        raise ValueError(error_msg) from e
