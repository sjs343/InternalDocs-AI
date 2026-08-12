import io

import pytest
from docx import Document as DocxDocument
from openpyxl import Workbook
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas

from app.services.loaders import extension_of, load_document


def _make_pdf_bytes(pages_text: list[str]) -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=LETTER)
    for text in pages_text:
        pdf.drawString(72, 700, text)
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def test_extension_of_is_case_insensitive():
    assert extension_of("Report.PDF") == ".pdf"


def test_extension_of_no_dot_returns_empty_string():
    assert extension_of("noextension") == ""


def test_load_pdf_returns_one_labeled_block_per_page():
    pdf_bytes = _make_pdf_bytes(
        ["Annual leave policy: 20 days per year.", "Sick leave policy: 10 days per year."]
    )
    blocks = load_document("policy.pdf", pdf_bytes)

    assert [location for location, _ in blocks] == ["p.1", "p.2"]
    assert "annual leave" in blocks[0][1].lower()
    assert "sick leave" in blocks[1][1].lower()


def test_load_docx_returns_a_single_unlabeled_block(tmp_path):
    doc = DocxDocument()
    doc.add_paragraph("Restart the payments service if it returns 500 errors.")
    path = tmp_path / "runbook.docx"
    doc.save(path)

    blocks = load_document("runbook.docx", path.read_bytes())

    assert len(blocks) == 1
    location, text = blocks[0]
    assert location is None
    assert "restart the payments service" in text.lower()


def test_load_xlsx_labels_blocks_with_sheet_name(tmp_path):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Holidays"
    sheet.append(["Holiday", "Date"])
    sheet.append(["New Year's Day", "2026-01-01"])
    path = tmp_path / "calendar.xlsx"
    workbook.save(path)

    blocks = load_document("calendar.xlsx", path.read_bytes())

    assert len(blocks) == 1
    location, text = blocks[0]
    assert location == "Holidays"
    assert "New Year's Day" in text


def test_load_txt_returns_a_single_unlabeled_block():
    blocks = load_document("notes.txt", b"Remember to rotate the API keys quarterly.")
    assert blocks == [(None, "Remember to rotate the API keys quarterly.")]


def test_unsupported_extension_raises_value_error():
    with pytest.raises(ValueError):
        load_document("archive.zip", b"whatever")
