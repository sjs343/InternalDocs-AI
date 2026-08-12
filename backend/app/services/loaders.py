import io

from docx import Document as DocxDocument
from openpyxl import load_workbook
from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".txt", ".md"}


def extension_of(filename: str) -> str:
    return "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def load_document(filename: str, raw_bytes: bytes) -> list[tuple[str | None, str]]:
    """Returns a list of (location, text) blocks, format-dependent.

    Splitting into blocks *before* chunking is what lets PDF chunks carry a
    page number and XLSX chunks carry a sheet name — chunking each block
    independently means every chunk has exactly one unambiguous location.
    """
    ext = extension_of(filename)
    if ext == ".pdf":
        return _load_pdf(raw_bytes)
    if ext == ".docx":
        return _load_docx(raw_bytes)
    if ext == ".xlsx":
        return _load_xlsx(raw_bytes)
    if ext in (".txt", ".md"):
        return _load_text(raw_bytes)
    raise ValueError(f"Unsupported file type: '{ext}'")


def _load_pdf(raw_bytes: bytes) -> list[tuple[str | None, str]]:
    reader = PdfReader(io.BytesIO(raw_bytes))
    blocks: list[tuple[str | None, str]] = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            blocks.append((f"p.{page_number}", text))
    return blocks


def _load_docx(raw_bytes: bytes) -> list[tuple[str | None, str]]:
    # python-docx has no reliable concept of a rendered "page" (page breaks
    # depend on the viewer/printer), so we treat the whole document as one
    # block and let chunking split it further.
    doc = DocxDocument(io.BytesIO(raw_bytes))
    text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    return [(None, text)] if text.strip() else []


def _load_xlsx(raw_bytes: bytes) -> list[tuple[str | None, str]]:
    workbook = load_workbook(io.BytesIO(raw_bytes), data_only=True)
    blocks: list[tuple[str | None, str]] = []
    for sheet in workbook.worksheets:
        row_lines = []
        for row in sheet.iter_rows(values_only=True):
            cells = [str(cell) for cell in row if cell is not None]
            if cells:
                row_lines.append(" | ".join(cells))
        sheet_text = "\n".join(row_lines)
        if sheet_text.strip():
            blocks.append((sheet.title, sheet_text))
    return blocks


def _load_text(raw_bytes: bytes) -> list[tuple[str | None, str]]:
    text = raw_bytes.decode("utf-8", errors="ignore").strip()
    return [(None, text)] if text else []
