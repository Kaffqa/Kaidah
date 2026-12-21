"""Tests for backend/rules/icd_validity.py."""
import pytest
from backend.rules import icd_validity as rule


VALID_CLAIM = {
    "claim_id": "CLM-001",
    "primary_icd10": "J18.9",
    "secondary_icd10": ["E11.9", "I10"],
    "procedures_icd9": ["87.44"],
    "gender": "F",
}


def test_passes_valid_codes_no_findings():
    findings = rule.evaluate(VALID_CLAIM)
    assert findings == [], f"Unexpected findings: {findings}"


def test_flags_unknown_icd10_code():
    claim = {**VALID_CLAIM, "primary_icd10": "Z99.999"}
    findings = rule.evaluate(claim)
    ids = [f["rule_id"] for f in findings]
    assert "ICD-VAL-001a" in ids


def test_flags_unknown_procedure_code():
    claim = {**VALID_CLAIM, "procedures_icd9": ["99.999"]}
    findings = rule.evaluate(claim)
    ids = [f["rule_id"] for f in findings]
    assert "ICD-VAL-001b" in ids


def test_flags_mutual_exclusion_j189_j069():
    claim = {**VALID_CLAIM, "primary_icd10": "J18.9", "secondary_icd10": ["J06.9"]}
    findings = rule.evaluate(claim)
    ids = [f["rule_id"] for f in findings]
    assert "ICD-EXC-002" in ids


def test_flags_gender_mismatch_obstetric_male():
    # O80 is female-only; gender M should trigger ICD-GEN-003.
    claim = {
        "claim_id": "CLM-002",
        "primary_icd10": "O80",
        "secondary_icd10": [],
        "procedures_icd9": [],
        "gender": "M",
    }
    findings = rule.evaluate(claim)
    ids = [f["rule_id"] for f in findings]
    assert "ICD-GEN-003" in ids


def test_no_gender_mismatch_obstetric_female():
    claim = {
        "claim_id": "CLM-003",
        "primary_icd10": "O80",
        "secondary_icd10": [],
        "procedures_icd9": ["74.1"],
        "gender": "F",
    }
    findings = rule.evaluate(claim)
    ids = [f["rule_id"] for f in findings]
    assert "ICD-GEN-003" not in ids


def test_all_findings_have_required_schema_fields():
    claim = {
        "claim_id": "CLM-BAD",
        "primary_icd10": "O80",
        "secondary_icd10": ["J06.9"],
        "procedures_icd9": ["99.000"],
        "gender": "M",
    }
    findings = rule.evaluate(claim)
    required_keys = {"rule_id", "category", "severity", "source_type", "message", "source_ref", "evidence_quote"}
    for f in findings:
        missing = required_keys - f.keys()
        assert not missing, f"Finding {f.get('rule_id')} missing keys: {missing}"
