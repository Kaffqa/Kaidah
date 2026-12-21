"""Tests for backend/rules/required_attachments.py."""
from backend.rules import required_attachments as rule


def test_passes_all_required_attachments_present():
    # J18.9 requires hasil_thorax.pdf.
    claim = {
        "primary_icd10": "J18.9",
        "secondary_icd10": [],
        "procedures_icd9": [],
        "attachments": ["resume_medis.pdf", "hasil_thorax.pdf"],
    }
    findings = rule.evaluate(claim)
    assert findings == []


def test_flags_missing_icd10_attachment():
    claim = {
        "primary_icd10": "J18.9",
        "secondary_icd10": [],
        "procedures_icd9": [],
        "attachments": ["resume_medis.pdf"],
    }
    findings = rule.evaluate(claim)
    ids = [f["rule_id"] for f in findings]
    assert "ATTACH-001a" in ids


def test_flags_missing_procedure_attachment():
    # 93.39 requires protokol_rehab.pdf.
    claim = {
        "primary_icd10": "A09",
        "secondary_icd10": [],
        "procedures_icd9": ["93.39"],
        "attachments": ["resume_medis.pdf"],
    }
    findings = rule.evaluate(claim)
    ids = [f["rule_id"] for f in findings]
    assert "ATTACH-001b" in ids


def test_passes_procedure_with_required_attachment():
    claim = {
        "primary_icd10": "A09",
        "secondary_icd10": [],
        "procedures_icd9": ["93.39"],
        "attachments": ["resume_medis.pdf", "protokol_rehab.pdf"],
    }
    findings = rule.evaluate(claim)
    assert findings == []


def test_no_required_attachments_code_passes():
    # A09 has no required attachments.
    claim = {
        "primary_icd10": "A09",
        "secondary_icd10": ["I10"],
        "procedures_icd9": [],
        "attachments": [],
    }
    findings = rule.evaluate(claim)
    assert findings == []


def test_all_findings_have_required_schema_fields():
    claim = {
        "primary_icd10": "J18.9",
        "secondary_icd10": [],
        "procedures_icd9": ["93.39"],
        "attachments": [],
    }
    findings = rule.evaluate(claim)
    required_keys = {"rule_id", "category", "severity", "source_type", "message", "source_ref", "evidence_quote"}
    for f in findings:
        missing = required_keys - f.keys()
        assert not missing, f"Finding {f.get('rule_id')} missing keys: {missing}"
