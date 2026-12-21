"""Tests for backend/rules/age_gender_los.py."""
from backend.rules import age_gender_los as rule


def test_passes_valid_los():
    claim = {
        "admission_date": "2026-12-01",
        "discharge_date": "2026-12-04",
        "encounter_type": "INPATIENT",
    }
    findings = rule.evaluate(claim)
    assert findings == []


def test_flags_negative_los():
    claim = {
        "admission_date": "2026-12-05",
        "discharge_date": "2026-12-01",
        "encounter_type": "INPATIENT",
    }
    findings = rule.evaluate(claim)
    ids = [f["rule_id"] for f in findings]
    assert "LOS-001a" in ids


def test_flags_zero_los_inpatient():
    claim = {
        "admission_date": "2026-12-01",
        "discharge_date": "2026-12-01",
        "encounter_type": "INPATIENT",
    }
    findings = rule.evaluate(claim)
    ids = [f["rule_id"] for f in findings]
    assert "LOS-001b" in ids


def test_no_zero_los_flag_for_outpatient():
    claim = {
        "admission_date": "2026-12-01",
        "discharge_date": "2026-12-01",
        "encounter_type": "OUTPATIENT",
    }
    findings = rule.evaluate(claim)
    ids = [f["rule_id"] for f in findings]
    assert "LOS-001b" not in ids


def test_flags_implausible_los():
    claim = {
        "admission_date": "2024-01-01",
        "discharge_date": "2026-12-01",
        "encounter_type": "INPATIENT",
    }
    findings = rule.evaluate(claim)
    ids = [f["rule_id"] for f in findings]
    assert "LOS-001c" in ids


def test_no_flags_missing_dates():
    # Missing dates should not raise exceptions.
    findings = rule.evaluate({"encounter_type": "INPATIENT"})
    assert findings == []


def test_all_findings_have_required_schema_fields():
    claim = {
        "admission_date": "2026-12-05",
        "discharge_date": "2026-12-01",
        "encounter_type": "INPATIENT",
    }
    findings = rule.evaluate(claim)
    required_keys = {"rule_id", "category", "severity", "source_type", "message", "source_ref", "evidence_quote"}
    for f in findings:
        missing = required_keys - f.keys()
        assert not missing, f"Finding {f.get('rule_id')} missing keys: {missing}"


def test_flags_negative_age():
    claim = {"age_years": -1}
    findings = rule.evaluate(claim)
    ids = [f["rule_id"] for f in findings]
    assert "AGE-001a" in ids


def test_flags_implausible_age_over_120():
    claim = {"age_years": 150}
    findings = rule.evaluate(claim)
    ids = [f["rule_id"] for f in findings]
    assert "AGE-001a" in ids


def test_flags_age_exactly_121():
    claim = {"age_years": 121}
    findings = rule.evaluate(claim)
    ids = [f["rule_id"] for f in findings]
    assert "AGE-001a" in ids


def test_passes_valid_age_zero():
    findings = rule.evaluate({"age_years": 0})
    ids = [f["rule_id"] for f in findings]
    assert "AGE-001a" not in ids


def test_passes_valid_age_120():
    findings = rule.evaluate({"age_years": 120})
    ids = [f["rule_id"] for f in findings]
    assert "AGE-001a" not in ids


def test_passes_no_age_field():
    findings = rule.evaluate({"encounter_type": "INPATIENT"})
    ids = [f["rule_id"] for f in findings]
    assert "AGE-001a" not in ids
