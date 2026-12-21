"""Tests for CSV claim upload, PDF resume upload, and their error paths in POST /audit."""
import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.main import app, _parse_csv_claim, _extract_pdf_text

client = TestClient(app, raise_server_exceptions=True)

DATA_DIR = Path(__file__).parent.parent / "backend" / "data"


@pytest.fixture(autouse=True)
def _isolate_from_live_langflow(monkeypatch):
    monkeypatch.setenv("LANGFLOW_CLINICAL_FLOW_ID", "")


# Unit tests for _parse_csv_claim helper

VALID_CSV = (
    "claim_id,primary_icd10,age_years,gender,encounter_type,"
    "admission_date,discharge_date,previous_discharge_date,"
    "secondary_icd10,procedures_icd9,attachments\r\n"
    "CLM-CSV-001,J18.9,45,F,INPATIENT,"
    "2026-12-01,2026-12-05,,"
    "E11.9;I10,87.44,resume_medis.pdf;hasil_thorax.pdf\r\n"
).encode("utf-8")


def test_parse_csv_claim_basic_fields():
    claim, _ = _parse_csv_claim(VALID_CSV)
    assert claim["claim_id"] == "CLM-CSV-001"
    assert claim["primary_icd10"] == "J18.9"
    assert claim["gender"] == "F"
    assert claim["encounter_type"] == "INPATIENT"


def test_parse_csv_claim_age_years_cast_to_int():
    claim, _ = _parse_csv_claim(VALID_CSV)
    assert claim["age_years"] == 45
    assert isinstance(claim["age_years"], int)


def test_parse_csv_claim_semicolon_list_fields():
    claim, _ = _parse_csv_claim(VALID_CSV)
    assert claim["secondary_icd10"] == ["E11.9", "I10"]
    assert claim["attachments"] == ["resume_medis.pdf", "hasil_thorax.pdf"]


def test_parse_csv_claim_single_procedure_no_semicolon():
    claim, _ = _parse_csv_claim(VALID_CSV)
    assert claim["procedures_icd9"] == ["87.44"]


def test_parse_csv_claim_comma_separated_list():
    csv_bytes = (
        "claim_id,primary_icd10,secondary_icd10\r\n"
        "CLM-CSV-002,A09,E11.9,I10\r\n"
    ).encode()
    claim, _ = _parse_csv_claim(csv_bytes)
    assert isinstance(claim["secondary_icd10"], list)


def test_parse_csv_claim_row_count_returned():
    """_parse_csv_claim must return (claim, row_count) where row_count matches actual data rows."""
    claim, count = _parse_csv_claim(VALID_CSV)
    assert count == 1


def test_parse_csv_claim_multi_row_count():
    multi = (
        "claim_id,primary_icd10\r\n"
        "CLM-01,A09\r\n"
        "CLM-02,J18.9\r\n"
    ).encode()
    claim, count = _parse_csv_claim(multi)
    assert count == 2
    assert claim["claim_id"] == "CLM-01"  # first row only


def test_parse_csv_claim_missing_header_raises():
    csv_bytes = b"CLM-001,J18.9,45\r\n"
    with pytest.raises(ValueError, match="baris data|claim_id|primary_icd10"):
        _parse_csv_claim(csv_bytes)


def test_parse_csv_claim_empty_data_raises():
    csv_bytes = b"claim_id,primary_icd10\r\n"
    with pytest.raises(ValueError, match="baris data"):
        _parse_csv_claim(csv_bytes)


def test_parse_csv_claim_bom_utf8():
    bom_csv = b"\xef\xbb\xbfclaim_id,primary_icd10\r\nCLM-BOM,A09\r\n"
    claim, _ = _parse_csv_claim(bom_csv)
    assert claim["claim_id"] == "CLM-BOM"
    assert claim["primary_icd10"] == "A09"


# Unit tests for _extract_pdf_text helper

def test_extract_pdf_text_reads_sample_fixture():
    """The shipped sample_resume.pdf must yield non-empty selectable text."""
    pdf_bytes = (DATA_DIR / "sample_resume.pdf").read_bytes()
    text = _extract_pdf_text(pdf_bytes)
    assert text is not None
    assert len(text.strip()) > 20
    assert "SINTETIS" in text.upper()


def test_extract_pdf_text_corrupted_returns_none():
    """Random bytes that are not a valid PDF must return None, not raise."""
    result = _extract_pdf_text(b"this is not a pdf at all %PDF-corrupted")
    assert result is None


def test_extract_pdf_text_empty_bytes_returns_none():
    result = _extract_pdf_text(b"")
    assert result is None


# End-to-end endpoint tests: CSV upload via multipart

def test_audit_csv_upload_returns_200():
    res = client.post(
        "/audit",
        files={"claim_file": ("sample_claim.csv", VALID_CSV, "text/csv")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["claim_id"] == "CLM-CSV-001"
    assert "overall_risk" in data
    assert "findings" in data


def test_audit_csv_upload_uses_sample_fixture():
    csv_bytes = (DATA_DIR / "sample_claim.csv").read_bytes()
    res = client.post(
        "/audit",
        files={"claim_file": ("sample_claim.csv", csv_bytes, "text/csv")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["claim_id"] == "CLM-CSV-001"
    assert data["pii_scrubbed_count"] > 0  # CSV contains PII fields


def test_audit_csv_upload_list_fields_parsed():
    """secondary_icd10 from CSV must be a list in the sanitized_claim_summary."""
    csv_bytes = (DATA_DIR / "sample_claim.csv").read_bytes()
    res = client.post(
        "/audit",
        files={"claim_file": ("sample_claim.csv", csv_bytes, "text/csv")},
    )
    summary = res.json()["sanitized_claim_summary"]
    assert isinstance(summary["secondary_icd10"], list)
    assert isinstance(summary["attachments"], list)


def test_audit_csv_empty_data_returns_400():
    empty_csv = b"claim_id,primary_icd10\r\n"  # header only
    res = client.post(
        "/audit",
        files={"claim_file": ("empty.csv", empty_csv, "text/csv")},
    )
    assert res.status_code == 400
    assert "baris data" in res.json()["detail"]


def test_audit_csv_missing_required_columns_returns_400():
    bad_csv = b"col1,col2\r\nval1,val2\r\n"
    res = client.post(
        "/audit",
        files={"claim_file": ("bad.csv", bad_csv, "text/csv")},
    )
    assert res.status_code == 400


# End-to-end endpoint tests: PDF resume upload via multipart

def _minimal_json_claim() -> dict:
    with open(DATA_DIR / "case_01_clean.json", encoding="utf-8") as f:
        return json.load(f)


def test_audit_pdf_resume_upload_returns_200():
    pdf_bytes = (DATA_DIR / "sample_resume.pdf").read_bytes()
    claim_json = json.dumps(_minimal_json_claim())
    res = client.post(
        "/audit",
        data={"claim_json": claim_json},
        files={"resume_file": ("sample_resume.pdf", pdf_bytes, "application/pdf")},
    )
    assert res.status_code == 200
    data = res.json()
    assert "findings" in data
    # The extracted PDF text should appear (possibly truncated) in masked_text_preview.
    # It may be None if the claim has no PII but the text path was taken.
    assert "overall_risk" in data


def test_audit_pdf_text_extraction_works():
    """Extracted PDF text must be reflected in masked_text_preview (non-empty)."""
    pdf_bytes = (DATA_DIR / "sample_resume.pdf").read_bytes()
    claim_json = json.dumps(_minimal_json_claim())
    res = client.post(
        "/audit",
        data={"claim_json": claim_json},
        files={"resume_file": ("sample_resume.pdf", pdf_bytes, "application/pdf")},
    )
    data = res.json()
    # masked_text_preview should have content since sample_resume.pdf has selectable text.
    assert data.get("masked_text_preview") is not None
    assert len(data["masked_text_preview"]) > 10


def test_audit_corrupted_pdf_returns_400():
    """Corrupted PDF bytes must produce a 400 with Bahasa Indonesia error message."""
    corrupted = b"%PDF-1.4 this is not a real pdf and has no text pages"
    claim_json = json.dumps(_minimal_json_claim())
    res = client.post(
        "/audit",
        data={"claim_json": claim_json},
        files={"resume_file": ("bad.pdf", corrupted, "application/pdf")},
    )
    assert res.status_code == 400
    detail = res.json()["detail"]
    assert "PDF" in detail


def test_audit_image_only_pdf_returns_400():
    """An image-only PDF (valid structure but no text) must also return 400."""
    # Build a minimal valid PDF with no content stream (no text layer).
    pdf_no_text = (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Pages /Kids [2 0 R] /Count 1 >>\nendobj\n"
        b"2 0 obj\n<< /Type /Page /Parent 1 0 R /MediaBox [0 0 595 842] >>\nendobj\n"
        b"3 0 obj\n<< /Type /Catalog /Pages 1 0 R >>\nendobj\n"
        b"xref\n0 4\n"
        b"0000000000 65535 f \n"
        b"0000000009 00000 n \n"
        b"0000000068 00000 n \n"
        b"0000000148 00000 n \n"
        b"trailer\n<< /Size 4 /Root 3 0 R >>\nstartxref\n198\n%%EOF\n"
    )
    claim_json = json.dumps(_minimal_json_claim())
    res = client.post(
        "/audit",
        data={"claim_json": claim_json},
        files={"resume_file": ("image_only.pdf", pdf_no_text, "application/pdf")},
    )
    assert res.status_code == 400
    assert "PDF" in res.json()["detail"]
