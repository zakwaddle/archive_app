from __future__ import annotations

from pathlib import Path


LOW_TEXT_THRESHOLD = 200


def extract_pdf(path: Path) -> tuple[str, dict]:
    try:
        import fitz
    except ImportError as exc:
        raise RuntimeError("PDF extraction requires PyMuPDF. Install it with: pip install PyMuPDF") from exc

    try:
        document = fitz.open(path)
    except Exception as exc:
        raise RuntimeError(f"Could not open PDF: {exc}") from exc

    try:
        if document.needs_pass:
            raise RuntimeError("PDF is encrypted and requires a password")

        pages: list[str] = []
        extracted_char_count = 0

        for page_index in range(document.page_count):
            try:
                page = document.load_page(page_index)
                page_text = page.get_text("text").strip()
            except Exception as exc:
                raise RuntimeError(f"Could not extract text from page {page_index + 1}: {exc}") from exc

            extracted_char_count += len(page_text)
            pages.append(f"[Page {page_index + 1}]\n{page_text}".rstrip())

        warning = None
        if document.page_count > 0 and extracted_char_count == 0:
            warning = "PDF opened successfully but extracted no text; it may be image-only. OCR was not attempted."
        elif document.page_count > 0 and extracted_char_count < LOW_TEXT_THRESHOLD:
            warning = (
                f"PDF opened successfully but extracted only {extracted_char_count} characters; "
                "it may be scanned, image-heavy, or mostly non-text. OCR was not attempted."
            )

        metadata = {
            "page_count": document.page_count,
            "extraction_method": "pymupdf",
            "extracted_char_count": extracted_char_count,
        }
        if warning:
            metadata["warning"] = warning
            metadata["low_text"] = True
        else:
            metadata["low_text"] = False

        return "\n\n".join(pages), metadata
    finally:
        document.close()
